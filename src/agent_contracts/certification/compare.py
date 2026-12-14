"""Comparison-level outputs C1-C7 for one comparison.

Everything here is computed over the SELECTED attempts of a single comparison.
C3 and C5 change only the outcome of cells the baseline scoring table already
counts, so an unscored run never moves them. Decisions (ties, strict reversals,
ranks, the C4 sign) are made on ``Fraction``; floats appear only in reported
float fields.
"""

from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import TYPE_CHECKING, Literal

from agent_contracts.certification.canonical import canonical
from agent_contracts.certification.checks import Label, RunCertificate, Verdict, certify_run
from agent_contracts.certification.model import (
    NOTHING_TO_CERTIFY,
    SCALAR_DIMENSIONS,
    Bound,
    Coverage,
    IngestionResult,
    RecordKey,
    RunRecord,
    StopStatus,
    _freeze,
)
from agent_contracts.certification.population import (
    CertificationConfig,
    CertificationReport,
    Population,
    _solved,
    certify_runs,
    rank,
    task_scores,
)
from agent_contracts.certification.replay import graph_issues

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

MISSING = "<missing>"
_AGENT = "agent"
_PHASES = ("agent", "setup", "verifier")
_TOOL = "tool:"
_C1_KEYS = (
    "certified",
    "unverifiable",
    "violated",
    Label.STOPPED_LATE.value,
    Label.NO_STOP.value,
    Label.UNKNOWN.value,
)
_UNKNOWN_LIMIT = "limit unknown"


@dataclass(frozen=True, kw_only=True)
class StopRate:
    n_selected: int
    n_observed: int
    n_not_reported: int
    n_agent_stopped: int
    rate: float | None
    accuracy_on_stopped: float | None


@dataclass(frozen=True, kw_only=True)
class PairBound:
    higher: str
    lower: str
    gap: float
    bound_gap: float
    reversal: Literal["none", "tie", "strict"]
    unknown_stop_share: float


@dataclass(frozen=True, kw_only=True)
class Concentration:
    reference: str
    other: str
    shared_tasks: int
    stopped_tasks: int
    net_on_stopped: Fraction
    net_total: Fraction
    ratio: Fraction | None
    lead_pp_stopped: float | None
    lead_pp_total: float | None
    note: str | None


@dataclass(frozen=True, kw_only=True)
class Rescore:
    scores: Mapping[str, float]
    ranks: Mapping[str, int]
    n_rescored: Mapping[str, int]
    n_unknown_standard: Mapping[str, int]
    n_missing_measurement: Mapping[str, int]
    ties: tuple[tuple[str, str], ...]
    reversals: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        for name in (
            "scores",
            "ranks",
            "n_rescored",
            "n_unknown_standard",
            "n_missing_measurement",
        ):
            object.__setattr__(self, name, _freeze(getattr(self, name)))
        object.__setattr__(self, "ties", tuple(self.ties))
        object.__setattr__(self, "reversals", tuple(self.reversals))


@dataclass(frozen=True, kw_only=True)
class Provenance:
    """``paired_mismatch_share`` is per TASK: a shared task counts as mismatched when the
    two arms' values differ on any paired repeat; the denominator is the paired shared tasks."""

    marginal: Mapping[str, Mapping[str, int]]
    paired_mismatch_share: Mapping[tuple[str, str], float | None]

    def __post_init__(self) -> None:
        object.__setattr__(self, "marginal", _freeze(self.marginal))
        object.__setattr__(self, "paired_mismatch_share", _freeze(self.paired_mismatch_share))


@dataclass(frozen=True, kw_only=True)
class SpendStat:
    n_recorded: int
    median: float | None
    n_floor: int
    n_eligible: int
    n_used: int
    median_utilisation: float | None


@dataclass(frozen=True, kw_only=True)
class LateStopSummary:
    count: int
    n_floor: int
    median_excess: float | None  # over exact excesses only
    max_excess: float | None


@dataclass(frozen=True, kw_only=True)
class ComparisonReport:
    comparison: str
    arms: tuple[str, ...]
    config: CertificationConfig
    population: Mapping[str, Population]
    c1: Mapping[str, Mapping[str, int]]
    c2: Mapping[str, StopRate]
    stops_by_phase: Mapping[str, Mapping[str, int]]
    c3: tuple[PairBound, ...]
    c4: tuple[Concentration, ...] | None
    c5: Mapping[str, Rescore]
    c6: Mapping[str, Provenance]
    c7: Mapping[str, Mapping[str, SpendStat]]
    late_stops: Mapping[str, Mapping[str, LateStopSummary]]
    certification: CertificationReport
    notes: tuple[str, ...] = field(default=())

    def __post_init__(self) -> None:
        for name in ("population", "c1", "c2", "stops_by_phase", "c5", "c6", "c7", "late_stops"):
            object.__setattr__(self, name, _freeze(getattr(self, name)))
        object.__setattr__(self, "arms", tuple(self.arms))
        object.__setattr__(self, "c3", tuple(self.c3))
        if self.c4 is not None:
            object.__setattr__(self, "c4", tuple(self.c4))
        object.__setattr__(self, "notes", tuple(self.notes))

    def to_markdown(self) -> str:
        from agent_contracts.certification.render import to_markdown

        return to_markdown(self)

    def to_json(self) -> str:
        from agent_contracts.certification.render import to_json

        return to_json(self)


# ---------------------------------------------------------------- helpers


def _agent_stopped(record: RunRecord) -> bool:
    return any(s.phase == _AGENT for s in record.stops)


def _arm_scores(per_task: Mapping[str, Fraction]) -> Fraction | None:
    if not per_task:
        return None
    return sum(per_task.values(), Fraction(0)) / len(per_task)


def _scores(
    records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]
) -> dict[str, Fraction]:
    out: dict[str, Fraction] = {}
    for arm, per_task in task_scores(records, config, arms).items():
        score = _arm_scores(per_task)
        if score is not None:
            out[arm] = score
    return out


def _with_score(
    records: Sequence[RunRecord], changed: Mapping[RecordKey, float]
) -> list[RunRecord]:
    return [replace(r, score=changed[r.key]) if r.key in changed else r for r in records]


def _as_float(value: int | float | Fraction) -> float:
    """``float(value)`` for a reported figure, never raising.

    A value beyond float range is the int truncated toward zero (see
    ``replay._display``); the annotation stays ``float`` because every in-range
    value is one.
    """
    try:
        return float(value)
    except OverflowError:
        return int(value)


def _median(values: Sequence[int | float]) -> float | None:
    """The median, reported as a float (or a truncated int beyond float range).

    Counts can be arbitrarily large ints, and ``statistics.median`` divides an
    even count's middle pair through float, which overflows. Such a median is
    taken exactly in rationals and converted only for display. In range, an
    int pair's ``(a + b) / 2`` is already correctly rounded, so the figures are
    unchanged.
    """
    if not values:
        return None
    try:
        return _as_float(statistics.median(values))
    except OverflowError:
        ordered = sorted(Fraction(v) for v in values)
        mid = len(ordered) // 2
        if len(ordered) % 2:
            return _as_float(ordered[mid])
        return _as_float((ordered[mid - 1] + ordered[mid]) / 2)


# ---------------------------------------------------------------- outputs


def _c1(certs: Sequence[RunCertificate], arms: Sequence[str]) -> dict[str, dict[str, int]]:
    out = {a: dict.fromkeys(_C1_KEYS, 0) for a in arms}
    for c in certs:
        row = out[c.record.arm]
        row[c.verdict.value] += 1
        if c.verdict is Verdict.VIOLATED and c.label is not None:
            row[c.label.value] += 1
    return out


def _c2(
    records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]
) -> tuple[dict[str, StopRate], dict[str, dict[str, int]]]:
    rates: dict[str, StopRate] = {}
    phases: dict[str, dict[str, int]] = {}
    for arm in arms:
        mine = [r for r in records if r.arm == arm]
        observed = [r for r in mine if r.stop_status is StopStatus.OBSERVED]
        stopped = [r for r in observed if _agent_stopped(r)]
        scored = [r for r in stopped if r.score is not None]
        rates[arm] = StopRate(
            n_selected=len(mine),
            n_observed=len(observed),
            n_not_reported=len(mine) - len(observed),
            n_agent_stopped=len(stopped),
            rate=len(stopped) / len(observed) if observed else None,
            accuracy_on_stopped=(
                sum(_solved(r, config) for r in scored) / len(scored) if scored else None
            ),
        )
        phases[arm] = {p: sum(any(s.phase == p for s in r.stops) for r in mine) for p in _PHASES}
    return rates, phases


def _c3(
    records: Sequence[RunRecord],
    config: CertificationConfig,
    arms: Sequence[str],
    base: Mapping[str, Fraction],
) -> tuple[PairBound, ...]:
    flipped: dict[str, Fraction] = {}
    for arm in arms:
        if arm not in base:
            continue
        changed = {
            r.key: 1.0
            for r in records
            if r.arm == arm
            and r.score is not None
            and not _solved(r, config)
            and _agent_stopped(r)
            and r.stop_status is StopStatus.OBSERVED
        }
        flipped[arm] = _scores(_with_score(records, changed), config, arms).get(arm, base[arm])
    out: list[PairBound] = []
    present = [a for a in arms if a in base]
    for i, a in enumerate(present):
        for b in present[i + 1 :]:
            # a baseline tie has no higher arm: report both directions, never an arm-name order
            directions = (
                [(a, b), (b, a)]
                if base[a] == base[b]
                else [(a, b) if base[a] > base[b] else (b, a)]
            )
            for higher, lower in directions:
                bound = base[higher] - flipped[lower]
                mine = [r for r in records if r.arm == lower]
                unknown = sum(r.stop_status is StopStatus.NOT_REPORTED for r in mine)
                out.append(
                    PairBound(
                        higher=higher,
                        lower=lower,
                        gap=float(base[higher] - base[lower]),
                        bound_gap=float(bound),
                        reversal="none" if bound > 0 else "tie" if bound == 0 else "strict",
                        unknown_stop_share=unknown / len(mine) if mine else 0.0,
                    )
                )
    return tuple(out)


def _cell_tasks(records: Sequence[RunRecord], config: CertificationConfig, arm: str) -> set[str]:
    """Tasks where the arm has at least one cell: scored, unscored or manifest-absent."""
    tasks = {r.task_id for r in records if r.arm == arm}
    if config.manifest is not None:
        tasks |= {t for a, t, _ in config.manifest if a == arm}
    return tasks


def _c4(
    records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str], reference: str
) -> tuple[Concentration, ...]:
    out: list[Concentration] = []
    for other in arms:
        if other == reference:
            continue
        per = task_scores(records, config, [reference, other])
        counted = _cell_tasks(records, config, reference) & _cell_tasks(records, config, other)
        shared = sorted(counted & set(per[reference]) & set(per[other]))
        stopped_by_task = {r.task_id for r in records if r.arm == other and _agent_stopped(r)}
        stopped = [t for t in shared if t in stopped_by_task]
        net_total = sum((per[reference][t] - per[other][t] for t in shared), Fraction(0))
        net_stopped = sum((per[reference][t] - per[other][t] for t in stopped), Fraction(0))
        ratio: Fraction | None = None
        note: str | None = None
        if not shared:
            note = "no shared tasks: the lead is undefined"
        elif net_total <= 0:
            note = "total lead is not positive: the ratio is undefined"
        else:
            ratio = net_stopped / net_total
            if ratio > 1:
                note = (
                    "stopped-task lead is >100% of the total lead: "
                    "the lead on the other tasks is negative"
                )
            elif ratio < 0:
                note = (
                    "the ratio is negative: the reference trails on the comparator's "
                    "stopped tasks and leads elsewhere"
                )
        out.append(
            Concentration(
                reference=reference,
                other=other,
                shared_tasks=len(shared),
                stopped_tasks=len(stopped),
                net_on_stopped=net_stopped,
                net_total=net_total,
                ratio=ratio,
                lead_pp_stopped=float(100 * net_stopped / len(stopped)) if stopped else None,
                lead_pp_total=float(100 * net_total / len(shared)) if shared else None,
                note=note,
            )
        )
    return tuple(out)


def _standard_status(cert: RunCertificate, config: CertificationConfig) -> str:
    """ "violated" | "unknown" | "missing" | "ok" against the standard grant."""
    std = cert.record.standard_grant
    if std is None:
        return "unknown"
    # Graph issues depend on the grant (applicability, root in-flow): drop the
    # applied grant's and let certify_run derive the standard grant's own.
    applied = set(graph_issues(cert.record))
    again = certify_run(
        replace(cert.record, grant=std),
        time_tolerance_s=config.time_tolerance_s,
        issues=[i for i in cert.issues if i not in applied],
    )
    if again.verdict is Verdict.VIOLATED:
        return "violated"
    reasons = set(again.unverifiable.values()) - {NOTHING_TO_CERTIFY}
    if _UNKNOWN_LIMIT in reasons:
        return "unknown"
    return "missing" if reasons else "ok"


def _rescore(
    records: Sequence[RunRecord],
    config: CertificationConfig,
    arms: Sequence[str],
    base: Mapping[str, Fraction],
    failed: set[RecordKey],
    counts: Mapping[str, Mapping[str, int]],
) -> Rescore:
    changed = {
        r.key: 0.0
        for r in records
        if r.key in failed and r.score is not None and _solved(r, config)
    }
    scores = _scores(_with_score(records, changed), config, arms)
    n_rescored = Counter(r.arm for r in records if r.key in changed)
    ties: list[tuple[str, str]] = []
    reversals: list[tuple[str, str]] = []
    present = sorted(base)
    for a in present:
        for b in present:
            if base[a] > base[b] and a in scores and b in scores:
                if scores[a] == scores[b]:
                    ties.append((a, b))
                elif scores[a] < scores[b]:
                    reversals.append((a, b))
    return Rescore(
        scores={a: float(s) for a, s in scores.items()},
        ranks=rank(scores),
        n_rescored={a: n_rescored.get(a, 0) for a in arms},
        n_unknown_standard={a: counts["unknown"].get(a, 0) for a in arms},
        n_missing_measurement={a: counts["missing"].get(a, 0) for a in arms},
        ties=tuple(ties),
        reversals=tuple(reversals),
    )


def _c5(
    records: Sequence[RunRecord],
    certs: Sequence[RunCertificate],
    config: CertificationConfig,
    arms: Sequence[str],
    base: Mapping[str, Fraction],
) -> dict[str, Rescore]:
    empty: dict[str, Counter[str]] = {"unknown": Counter(), "missing": Counter()}
    original = _rescore(records, config, arms, base, set(), empty)
    applied = _rescore(
        records,
        config,
        arms,
        base,
        {c.record.key for c in certs if c.verdict is Verdict.VIOLATED},
        empty,
    )
    failed: set[RecordKey] = set()
    counts: dict[str, Counter[str]] = {"unknown": Counter(), "missing": Counter()}
    for c in certs:
        if c.record.score is None:  # the frozen population: unscored cells are not re-scored
            continue
        status = _standard_status(c, config)
        if status == "violated":
            failed.add(c.record.key)
        elif status in counts:
            counts[status][c.record.arm] += 1
    standard = _rescore(records, config, arms, base, failed, counts)
    return {"original": original, "applied": applied, "standard": standard}


def _c6(
    records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]
) -> dict[str, Provenance]:
    out: dict[str, Provenance] = {}
    for fld in config.provenance_fields:
        marginal = {
            a: dict(Counter(r.provenance.get(fld, MISSING) for r in records if r.arm == a))
            for a in arms
        }
        cells: dict[str, dict[tuple[str, str], str]] = {a: {} for a in arms}
        for r in records:
            if fld in r.provenance:
                cells[r.arm][(r.task_id, r.repeat)] = r.provenance[fld]
        pairs: dict[tuple[str, str], float | None] = {}
        for i, a in enumerate(arms):
            for b in arms[i + 1 :]:
                both = set(cells[a]) & set(cells[b])
                tasks = {t for t, _ in both}
                differ = {t for t, rp in both if cells[a][(t, rp)] != cells[b][(t, rp)]}
                pairs[(a, b)] = len(differ) / len(tasks) if tasks else None
        out[fld] = Provenance(marginal=marginal, paired_mismatch_share=pairs)
    return out


def _value(record: RunRecord, dim: str) -> tuple[float | int | None, bool]:
    """(recorded value or None, is_floor)."""
    cons = record.consumption
    floor = dim in cons.lower_bound
    if dim.startswith(_TOOL):
        tool = dim[len(_TOOL) :]
        if tool in cons.per_tool:
            return cons.per_tool[tool], floor
        if cons.per_tool_coverage is Coverage.EXHAUSTIVE:
            return 0, False
        return None, False
    value = cons.elapsed_s if dim == "time_s" else getattr(cons, dim)
    return value, floor


def _c7(records: Sequence[RunRecord], arms: Sequence[str]) -> dict[str, dict[str, SpendStat]]:
    tools = sorted(
        {f"{_TOOL}{t}" for r in records for t in r.consumption.per_tool}
        | {k for r in records for k in r.grant.limits if k.startswith(_TOOL)}
    )
    out: dict[str, dict[str, SpendStat]] = {}
    for arm in arms:
        mine = [r for r in records if r.arm == arm]
        per_dim: dict[str, SpendStat] = {}
        for dim in (*SCALAR_DIMENSIONS, *tools):
            exact: list[int | float] = []
            n_floor = n_eligible = 0
            utilisation: list[float] = []
            for r in mine:
                value, floor = _value(r, dim)
                lim = r.grant.limits.get(dim)
                eligible = (
                    lim is not None
                    and lim.bound is Bound.FINITE
                    and lim.value is not None
                    and lim.value > 0
                )
                n_eligible += eligible
                if value is None:
                    continue
                if floor:
                    n_floor += 1
                    continue
                exact.append(value)  # the median converts for display
                if eligible:
                    assert lim is not None and lim.value is not None
                    try:
                        share = float(value) / float(lim.value)
                    except OverflowError:  # beyond float range: divide exactly
                        share = _as_float(Fraction(value) / Fraction(lim.value))
                    utilisation.append(share)
            per_dim[dim] = SpendStat(
                n_recorded=len(exact),
                median=_median(exact),
                n_floor=n_floor,
                n_eligible=n_eligible,
                n_used=len(utilisation),
                median_utilisation=_median(utilisation),
            )
        out[arm] = per_dim
    return out


def _config_key(record: RunRecord) -> str:
    d = record.grant.derivation
    try:
        inputs = json.dumps(canonical(d.inputs), sort_keys=True, separators=(",", ":"))
    except TypeError:  # an input canonical() cannot render: fall back to repr, key-sorted
        inputs = ",".join(f"{k}={d.inputs[k]!r}" for k in sorted(d.inputs))
    return f"{d.adapter}|{d.harness_version}|{inputs}"


def _late_stops(certs: Sequence[RunCertificate]) -> dict[str, dict[str, LateStopSummary]]:
    groups: dict[str, dict[str, list[tuple[float, bool]]]] = defaultdict(lambda: defaultdict(list))
    for c in certs:
        for f in c.findings:
            if f.label is Label.STOPPED_LATE and f.excess is not None:
                groups[_config_key(c.record)][f.excess.dimension].append(
                    (_as_float(f.excess.excess), f.excess.floor)
                )
    out: dict[str, dict[str, LateStopSummary]] = {}
    for key, dims in sorted(groups.items()):
        out[key] = {}
        for dim, items in sorted(dims.items()):
            exact = [v for v, floor in items if not floor]
            out[key][dim] = LateStopSummary(
                count=len(items),
                n_floor=sum(floor for _, floor in items),
                median_excess=_median(exact),
                max_excess=max(exact) if exact else None,
            )
    return out


# ---------------------------------------------------------------- entry point


def compare_arms(data: IngestionResult, config: CertificationConfig) -> ComparisonReport:
    """Certify one comparison and compute C1-C7 and the late-stop summaries."""
    comparisons = sorted({r.comparison for r in data.records})
    arms_present = sorted(
        {r.arm for r in data.records} | {a for a, _, _ in (config.manifest or ())}
    )
    if len(comparisons) > 1:
        raise ValueError(
            f"compare_arms takes one comparison, got {comparisons}; arms present: {arms_present}"
        )
    if len(arms_present) < 2:
        raise ValueError(f"a comparison needs at least two arms; arms present: {arms_present}")
    if config.reference is not None and config.reference not in arms_present:
        raise ValueError(
            f"reference {config.reference!r} is not an arm; arms present: {arms_present}"
        )

    certification = certify_runs(data, config)
    comparison = comparisons[0] if comparisons else ""
    pop = certification.population[comparison]
    arms = tuple(sorted(pop))
    records = [r for r in data.records if r.key in certification.selected]
    certs = [c for c in certification.certificates if c.record.key in certification.selected]

    base = _scores(records, config, arms)
    notes: list[str] = []
    if not base:
        notes.append("no eligible tasks: the scoring table leaves no task for any arm")

    for arm in arms:
        if base and arm not in base:
            notes.append(f"arm {arm!r} has no counted task: omitted from C3 and C5")
    c3 = _c3(records, config, arms, base)
    seen: set[frozenset[str]] = set()
    for pb in c3:
        pair = frozenset((pb.higher, pb.lower))
        if pb.gap == 0.0 and pair not in seen:
            seen.add(pair)
            a, b = sorted(pair)
            notes.append(f"baseline tie between {a!r} and {b!r}: C3 reports both directions")
    rates, phases = _c2(records, config, arms)
    return ComparisonReport(
        comparison=comparison,
        arms=arms,
        config=config,
        population=pop,
        c1=_c1(certs, arms),
        c2=rates,
        stops_by_phase=phases,
        c3=c3,
        c4=(_c4(records, config, arms, config.reference) if config.reference is not None else None),
        c5=_c5(records, certs, config, arms, base),
        c6=_c6(records, config, arms),
        c7=_c7(records, arms),
        late_stops=_late_stops(certs),
        certification=certification,
        notes=tuple(notes),
    )

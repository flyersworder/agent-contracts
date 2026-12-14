"""Per-run checks: replayed excesses, time, stop labels, issues and the verdict.

Report wording states what the record shows ("exceeded the grant as derived"),
never a cause. ``certify_run`` never raises on a bad record; it lowers the
verdict to ``unverifiable`` instead. It raises ``IngestionError`` only for an
issue that names a node the record does not have: such an issue is mis-scoped,
and skipping a check nothing reads would leave the corrupt value judged.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Literal

from agent_contracts.certification.model import (
    NOTHING_DIMENSION,
    NOTHING_TO_CERTIFY,
    Bound,
    Grant,
    IngestionError,
    IngestionIssue,
    Limit,
    RunRecord,
    Stop,
    StopStatus,
    _freeze,
)
from agent_contracts.certification.replay import (
    Check,
    Excess,
    _display,
    _exact_le,
    _exact_sub,
    graph_issues,
    node_dimensions,
    nodes_of,
    replay,
    structural_issues,
)
from agent_contracts.core.contract import _require_binary64

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

_ROOT = "root"
_TIME = "time_s"
_TOOL = "tool:"


class Verdict(StrEnum):
    CERTIFIED = "certified"
    VIOLATED = "violated"
    UNVERIFIABLE = "unverifiable"


class Label(StrEnum):
    STOPPED_LATE = "stopped late"
    NO_STOP = "no stop recorded"
    UNKNOWN = "stop status unknown"


_SEVERITY = {Label.NO_STOP: 3, Label.UNKNOWN: 2, Label.STOPPED_LATE: 1}


@dataclass(frozen=True, kw_only=True)
class Finding:
    check: str  # "R1" | "R2" | "R5" | "R6" | "R7" | "derived"
    severity: Literal["violation", "unverifiable", "info"]
    evidence: str
    node: str | None = None
    dimension: str | None = None
    phase: str | None = None
    label: Label | None = None
    excess: Excess | None = None
    source_event: str | None = None  # raw stop event, kept beside the readable evidence
    r7_fired: bool = False
    derivation_inputs: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "derivation_inputs", _freeze(self.derivation_inputs))


@dataclass(frozen=True, kw_only=True)
class RunCertificate:
    record: RunRecord
    verdict: Verdict
    label: Label | None
    findings: tuple[Finding, ...]
    excesses: tuple[Excess, ...]
    checked: frozenset[Check]
    unverifiable: Mapping[Check, str]
    issues: tuple[IngestionIssue, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "findings", tuple(self.findings))
        object.__setattr__(self, "excesses", tuple(self.excesses))
        object.__setattr__(self, "checked", frozenset(self.checked))
        object.__setattr__(self, "unverifiable", _freeze(self.unverifiable))
        object.__setattr__(self, "issues", tuple(self.issues))


def fmt(value: object) -> str:
    """The one number formatter: integral values print without a decimal point."""
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return format(value, ".10g")
    return str(value)


def describe_stop(stop: Stop) -> str:
    if stop.dimension == _TIME:
        return f"{stop.phase} timeout"
    if stop.dimension == "tokens":
        return f"{stop.phase} token stop"
    if stop.dimension == "tool_invocations":
        return f"{stop.phase} tool-call stop"
    return f"{stop.phase} stop"


def matching_stop(record: RunRecord, excess: Excess) -> Stop | None:
    """A recorded stop with the excess's dimension, phase and node."""
    for stop in record.stops:
        if (
            stop.dimension != "unknown"
            and stop.dimension == excess.dimension
            and stop.phase == excess.phase
            and stop.node == excess.node
        ):
            return stop
    return None


def label(record: RunRecord, excess: Excess) -> Label:
    if matching_stop(record, excess) is not None:
        return Label.STOPPED_LATE
    if record.stop_status is StopStatus.OBSERVED:
        return Label.NO_STOP
    return Label.UNKNOWN


def run_label(labels: Iterable[Label]) -> Label | None:
    """No stop recorded > stop status unknown > stopped late."""
    best: Label | None = None
    for lab in labels:
        if best is None or _SEVERITY[lab] > _SEVERITY[best]:
            best = lab
    return best


def _limit_text(limit: Limit | None) -> str:
    if limit is None:
        return "absent"
    if limit.bound is Bound.FINITE:
        return fmt(limit.value)
    return limit.bound.value


def _effective(dim: str, limit: Limit | None) -> Limit | None:
    """An omitted per-tool key means unconstrained, so it equals UNBOUNDED."""
    if limit is None and dim.startswith(_TOOL):
        return Limit(bound=Bound.UNBOUNDED)
    return limit


def _r7(record: RunRecord) -> Finding | None:
    std = record.standard_grant
    if std is None:
        return None
    applied: Grant = record.grant
    dims = [
        d
        for d in sorted(set(applied.limits) | set(std.limits))
        if _effective(d, applied.limits.get(d)) != _effective(d, std.limits.get(d))
    ]
    if not dims:
        return None
    inputs_a = applied.derivation.inputs
    inputs_s = std.derivation.inputs
    keys = [k for k in sorted(set(inputs_a) | set(inputs_s)) if inputs_a.get(k) != inputs_s.get(k)]
    lim = ", ".join(
        f"{d} {_limit_text(applied.limits.get(d))} vs {_limit_text(std.limits.get(d))}"
        for d in dims
    )
    inp = ", ".join(f"{k} {fmt(inputs_a.get(k))} vs {fmt(inputs_s.get(k))}" for k in keys)
    evidence = (
        f"applied grant differs from the standard grant on {', '.join(dims)}: {lim}; "
        f"derivation inputs differ on {', '.join(keys) if keys else 'none'}"
    )
    if keys:
        evidence += f": {inp}"
    return Finding(check="R7", severity="info", evidence=evidence, r7_fired=True)


def _excess_finding(
    record: RunRecord, excess: Excess, *, r7_fired: bool, standard_known: bool
) -> Finding:
    is_time = excess.dimension == _TIME
    unit = " s" if is_time else ""
    lab = label(record, excess)
    stop = matching_stop(record, excess)
    by = "by at least " if excess.floor else "by "
    at = f" at node {excess.node}" if record.graph is not None else ""
    if excess.scope == "run":
        # A bound on the whole run's spend, not the root's own recorded value.
        text = (
            f"run total {excess.dimension} exceeds the root grant as derived by "
            f"{record.grant.derivation.adapter} {by}{fmt(excess.excess)}{unit}"
        )
    else:
        text = (
            f"recorded {excess.dimension}{at} exceeds the grant as derived by "
            f"{record.grant.derivation.adapter} {by}{fmt(excess.excess)}{unit}"
        )
    if is_time:
        text += (
            f" ({fmt(excess.beyond_tolerance)}{unit} beyond the "
            f"{fmt(excess.tolerance)}{unit} tolerance)"
        )
    inputs: Mapping[str, object] = {}
    if lab is Label.STOPPED_LATE:
        assert stop is not None
        text += f"; matching {describe_stop(stop)} recorded"
        if is_time:
            text += (
                f"; measured {excess.phase} duration exceeded the grant {by}{fmt(excess.excess)} s"
            )
    elif lab is Label.NO_STOP:
        if r7_fired:
            standing = "non-standard (R7)"
        elif standard_known:
            standing = "standard"
        else:
            standing = "of unknown standing (no standard grant)"
        text += f"; no stop recorded; grant is {standing}"
        inputs = record.grant.derivation.inputs
    else:
        text += "; the source does not report stops"
    return Finding(
        check="R2" if is_time else "R1",
        severity="violation",
        evidence=text,
        node=excess.node,
        dimension=excess.dimension,
        phase=excess.phase,
        label=lab,
        excess=excess,
        source_event=stop.source_event if stop is not None else None,
        r7_fired=r7_fired,
        derivation_inputs=inputs,
    )


def _time_check(
    record: RunRecord,
    tolerance: float,
    skipped: bool,
    excesses: list[Excess],
    checked: set[Check],
    unverifiable: dict[Check, str],
) -> None:
    key = (_ROOT, _TIME)
    lim = record.grant.limits.get(_TIME)
    if lim is None:
        return
    if lim.bound is Bound.UNKNOWN:
        unverifiable[key] = "limit unknown"
        return
    if lim.bound is not Bound.FINITE:
        return
    assert lim.value is not None
    cons = record.consumption
    elapsed = cons.elapsed_s
    ev = cons.derived.get(_TIME)
    incomplete = ev is not None and not ev.complete()
    is_floor = _TIME in cons.lower_bound
    if elapsed is None or incomplete or (skipped and not is_floor):
        if skipped:
            unverifiable[key] = "ingestion issue"
        elif incomplete:
            unverifiable[key] = "derived without complete evidence"
        else:
            unverifiable[key] = "not recorded"
        return
    # The verdict uses the spec's predicate on the sum, not on the difference:
    # the two round differently at the boundary. ``_exact_le`` keeps two floats
    # on the float path and compares exactly whenever an int takes part, so the
    # tolerance never rounds an int grant (a zero tolerance is never added).
    # Decide first: the excess is computed only when there is one, and its
    # display never raises (``_display`` truncates what a float cannot hold).
    if not _exact_le(elapsed, lim.value, tolerance):
        raw_exact = _exact_sub(elapsed, lim.value)
        raw = _display(raw_exact, elapsed, lim.value)
        beyond = _display(_exact_sub(raw_exact, tolerance), elapsed, lim.value, tolerance)
        excesses.append(
            Excess(
                node=_ROOT,
                dimension=_TIME,
                phase=record.grant.phase.get(_TIME, "agent"),
                limit=lim.value,
                used=elapsed,
                out_flow=0,
                excess=raw,
                tolerance=tolerance,
                beyond_tolerance=beyond,
                floor=is_floor,
            )
        )
        checked.add(key)
    elif is_floor:
        unverifiable[key] = "ingestion issue" if skipped else "lower bound within the limit"
    else:
        checked.add(key)


def certify_run(
    record: RunRecord,
    *,
    time_tolerance_s: float = 0.0,
    issues: Sequence[IngestionIssue] = (),
) -> RunCertificate:
    _require_binary64(time_tolerance_s, "time_tolerance_s")
    if (
        isinstance(time_tolerance_s, bool)
        or not isinstance(time_tolerance_s, (int, float))
        or not math.isfinite(time_tolerance_s)
        or time_tolerance_s < 0
    ):
        raise ValueError(f"time_tolerance_s must be finite and >= 0, got {time_tolerance_s!r}")
    tolerance = float(time_tolerance_s)

    given = [i for i in issues if i.key == record.key]
    nodes = nodes_of(record)
    for iss in given:
        if iss.node is not None and iss.node not in nodes:
            raise IngestionError(
                f"issue from {iss.source!r} names node {iss.node!r}, which record "
                f"{record.run_id!r} does not have (nodes: {list(nodes)})"
            )
    # The graph's own consistency issues, so a direct call and certify_runs agree.
    mine = tuple(given + [i for i in graph_issues(record) if i not in given])
    every = {node: node_dimensions(record, node) for node in nodes}

    def targets(iss: IngestionIssue) -> list[tuple[str, str]]:
        """(node, dimension) pairs an issue targets; its node None = every node."""
        out: list[tuple[str, str]] = []
        for node in nodes if iss.node is None else (iss.node,):
            out += [(node, dim) for dim in iss.dimensions or every.get(node, every[_ROOT])]
        return out

    skip: set[tuple[str | None, str]] = set()
    for iss in mine:
        for _node, dim in targets(iss):
            skip.add((iss.node, dim))
    # The run-boundary check uses no edge and no node cap, and an absent node
    # entry is missing (not contradictory) telemetry: a STRUCTURAL issue does
    # not flag the spend evidence it reads.
    structural = structural_issues(record)
    spend_skip = {
        (iss.node, dim) for iss in mine if iss not in structural for _node, dim in targets(iss)
    }

    rep = replay(record, skip=frozenset(skip), boundary_skip=frozenset(spend_skip))
    excesses = list(rep.excesses)
    checked = set(rep.checked)
    unverifiable: dict[Check, str] = dict(rep.unverifiable)

    # Time is per run: a time issue at ANY node marks the one run clock corrupt.
    time_skipped = any(dim == _TIME for _node, dim in skip)
    _time_check(record, tolerance, time_skipped, excesses, checked, unverifiable)

    r7 = _r7(record)
    findings: list[Finding] = []
    for ex in excesses:
        findings.append(
            _excess_finding(
                record,
                ex,
                r7_fired=r7 is not None,
                standard_known=record.standard_grant is not None,
            )
        )
    graph = record.graph is not None
    for (node, dim), reason in sorted(unverifiable.items()):
        at = f" at node {node}" if graph else ""
        findings.append(
            Finding(
                check="R5",
                severity="unverifiable",
                evidence=f"{dim}{at} cannot be certified: {reason}",
                node=node,
                dimension=dim,
            )
        )
    for iss in mine:
        dim_only = next(iter(iss.dimensions)) if len(iss.dimensions) == 1 else None
        at = f" at node {iss.node}" if graph and iss.node is not None else ""
        findings.append(
            Finding(
                check="R5",
                severity="unverifiable",
                evidence=f"ingestion issue{at} ({iss.source}): {iss.message}",
                node=iss.node,
                dimension=dim_only,
            )
        )
    cons = record.consumption
    if (
        cons.requested_tool_calls is not None
        and cons.tool_invocations is not None
        and cons.requested_tool_calls > cons.tool_invocations
    ):
        cap = record.grant.limits.get("tool_invocations")
        findings.append(
            Finding(
                check="R6",
                severity="info",
                evidence=(
                    f"{fmt(cons.requested_tool_calls)} tool calls requested, "
                    f"{'at least ' if 'tool_invocations' in cons.lower_bound else ''}"
                    f"{fmt(cons.tool_invocations)} executed (cap {_limit_text(cap)})"
                ),
                dimension="tool_invocations",
            )
        )
    if r7 is not None:
        findings.append(r7)
    for dim, ev in sorted(cons.derived.items()):
        if ev.complete():
            findings.append(
                Finding(
                    check="derived",
                    severity="info",
                    evidence=(
                        f"{dim} is derived, not measured: method {ev.method}; "
                        f"calibration {ev.calibration}; population {ev.population}; "
                        f"evidence {ev.evidence}"
                    ),
                    dimension=dim,
                )
            )

    excess_keys = {(e.node, e.dimension) for e in excesses}
    for iss in mine:
        for target in targets(iss):
            if target not in excess_keys and target not in unverifiable:
                unverifiable[target] = "ingestion issue"

    violated = bool(excesses)
    if not violated and not checked:
        unverifiable[(_ROOT, NOTHING_DIMENSION)] = NOTHING_TO_CERTIFY
        findings.append(
            Finding(
                check="R5",
                severity="unverifiable",
                evidence=f"{NOTHING_TO_CERTIFY}: no dimension was checked",
            )
        )
    if violated:
        verdict = Verdict.VIOLATED
    elif unverifiable or mine:
        verdict = Verdict.UNVERIFIABLE
    else:
        verdict = Verdict.CERTIFIED

    return RunCertificate(
        record=record,
        verdict=verdict,
        label=run_label(f.label for f in findings if f.label is not None),
        findings=tuple(findings),
        excesses=tuple(excesses),
        checked=frozenset(checked),
        unverifiable=unverifiable,
        issues=mine,
    )

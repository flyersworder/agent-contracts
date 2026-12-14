"""Configuration, attempt selection, the comparison population and ``certify_runs``.

Scores are converted with ``Fraction(str(score))`` (the decimal as written, so
0.1 is 1/10 and "solved" is ``score >= solved_threshold`` evaluated exactly).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from typing import TYPE_CHECKING, Literal

from agent_contracts.certification.canonical import inputs_digest
from agent_contracts.certification.checks import RunCertificate, certify_run
from agent_contracts.certification.model import (
    IngestionError,
    IngestionIssue,
    IngestionResult,
    RecordKey,
    RunRecord,
    _freeze,
)
from agent_contracts.core.contract import _require_binary64

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_ATTEMPTS = ("last", "first")
_ABSENT = "absent"  # state of a manifest cell with no record
_MISSING = ("complete_case", "as_failure", "exclude")


def _finite_number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


@dataclass(frozen=True, kw_only=True)
class CertificationConfig:
    time_tolerance_s: float = 0.0
    solved_threshold: float = 1.0
    attempt: Literal["last", "first"]
    missing: Literal["complete_case", "as_failure", "exclude"]
    reference: str | None = None
    provenance_fields: tuple[str, ...] = ()
    manifest: frozenset[tuple[str, str, str]] | None = None

    def __post_init__(self) -> None:
        if self.attempt not in _ATTEMPTS:
            raise ValueError(f"attempt must be one of {_ATTEMPTS}, got {self.attempt!r}")
        if self.missing not in _MISSING:
            raise ValueError(f"missing must be one of {_MISSING}, got {self.missing!r}")
        if not 0 <= _finite_number(self.solved_threshold, "solved_threshold") <= 1:
            raise ValueError(f"solved_threshold must be in [0, 1], got {self.solved_threshold!r}")
        _require_binary64(self.time_tolerance_s, "time_tolerance_s")
        if _finite_number(self.time_tolerance_s, "time_tolerance_s") < 0:
            raise ValueError(f"time_tolerance_s must be >= 0, got {self.time_tolerance_s!r}")
        object.__setattr__(self, "provenance_fields", tuple(self.provenance_fields))
        if self.manifest is not None:
            cells = frozenset(self.manifest)
            for cell in cells:
                if len(cell) != 3 or not all(isinstance(p, str) for p in cell):
                    raise ValueError(f"manifest cells are (arm, task_id, repeat) strings: {cell!r}")
            object.__setattr__(self, "manifest", cells)


@dataclass(frozen=True, kw_only=True)
class Population:
    raw: int
    selected: int
    discarded_attempts: int
    expected: int | None
    absent: int | None
    scored: int
    unscored: int
    unexpected: int = 0  # selected cells outside the manifest (still scored)


@dataclass(frozen=True, kw_only=True)
class CertificationReport:
    certificates: tuple[RunCertificate, ...]  # every attempt, selected or not
    selected: frozenset[RecordKey]
    unattributable: tuple[IngestionIssue, ...]
    coverage_complete: bool  # False iff any unattributable issue
    source_counts: Mapping[str, int]
    adapters: Mapping[str, str]
    config: CertificationConfig
    effective_time_tolerance_s: float
    digest: str
    population: Mapping[str, Mapping[str, Population]]  # comparison -> arm
    notes: tuple[str, ...] = field(default=())
    recommended_time_tolerance_s: float = 0.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_counts", _freeze(self.source_counts))
        object.__setattr__(self, "adapters", _freeze(self.adapters))
        object.__setattr__(self, "population", _freeze(self.population))

    def to_markdown(self) -> str:
        from agent_contracts.certification.render import to_markdown

        return to_markdown(self)

    def to_json(self) -> str:
        from agent_contracts.certification.render import to_json

        return to_json(self)


def select_attempts(
    records: Sequence[RunRecord], policy: Literal["last", "first"]
) -> tuple[list[RunRecord], int]:
    """One attempt per (comparison, arm, task, repeat); returns (selected, discarded)."""
    if policy not in _ATTEMPTS:
        raise ValueError(f"attempt policy must be one of {_ATTEMPTS}, got {policy!r}")
    pick = max if policy == "last" else min
    best: dict[tuple[str, str, str, str], int] = {}
    for r in records:
        cell = r.key[:4]
        best[cell] = pick(best[cell], r.attempt) if cell in best else r.attempt
    selected = [r for r in records if r.attempt == best[r.key[:4]]]
    return selected, len(records) - len(selected)


def _single_comparison(records: Sequence[RunRecord]) -> None:
    found = sorted({r.comparison for r in records})
    if len(found) > 1:
        raise ValueError(f"records span several comparisons: {found}")


def _solved(record: RunRecord, config: CertificationConfig) -> bool:
    assert record.score is not None
    return Fraction(str(record.score)) >= Fraction(str(config.solved_threshold))


def task_scores(
    records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]
) -> dict[str, dict[str, Fraction]]:
    """arm -> task -> score, after the scoring table.

    ``records`` are the selected attempts. Cells are ``(task, repeat)``; manifest
    cells with no record are absent.
    """
    _single_comparison(records)
    wanted = set(arms)
    cells: dict[str, dict[tuple[str, str], bool | str | None]] = {a: {} for a in arms}
    for r in records:
        if r.arm in wanted:
            if (r.task_id, r.repeat) in cells[r.arm]:
                raise ValueError(
                    f"repeated cell ({r.arm!r}, {r.task_id!r}, {r.repeat!r}): pass selected attempts"
                )
            cells[r.arm][(r.task_id, r.repeat)] = None if r.score is None else _solved(r, config)
    if config.manifest is not None:
        for arm, task, repeat in config.manifest:
            if arm in wanted:
                cells[arm].setdefault((task, repeat), _ABSENT)
    tasks = {t for arm in arms for (t, _) in cells[arm]}

    counted: dict[str, dict[str, list[int]]] = {a: defaultdict(list) for a in arms}
    scored_any: dict[str, set[str]] = {a: set() for a in arms}
    for arm in arms:
        for (task, _rep), state in cells[arm].items():
            if state is None or state == _ABSENT:
                if config.missing == "as_failure":
                    counted[arm][task].append(0)
            else:
                counted[arm][task].append(int(state is True))
                scored_any[arm].add(task)

    if config.missing == "complete_case":
        tasks = {t for t in tasks if all(t in scored_any[a] for a in arms)}

    out: dict[str, dict[str, Fraction]] = {a: {} for a in arms}
    for arm in arms:
        for task in tasks:
            vals = counted[arm].get(task, [])
            if vals:
                out[arm][task] = Fraction(sum(vals), len(vals))
            elif config.missing == "as_failure":
                out[arm][task] = Fraction(0)
    return out


def rank(scores: Mapping[str, Fraction]) -> dict[str, int]:
    """Rank 1 = highest score; ties share the minimum rank."""
    return {k: 1 + sum(1 for v in scores.values() if v > s) for k, s in scores.items()}


def population(
    records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]
) -> dict[str, Population]:
    """Per-arm counts. ``records`` are all attempts; selection follows ``config.attempt``."""
    _single_comparison(records)
    selected, _ = select_attempts(records, config.attempt)
    out: dict[str, Population] = {}
    for arm in arms:
        raw = sum(1 for r in records if r.arm == arm)
        mine = [r for r in selected if r.arm == arm]
        scored = sum(1 for r in mine if r.score is not None)
        expected: int | None = None
        absent: int | None = None
        unexpected = 0
        if config.manifest is not None:
            unexpected = sum(1 for r in mine if (arm, r.task_id, r.repeat) not in config.manifest)
            want = {(t, rep) for a, t, rep in config.manifest if a == arm}
            expected = len(want)
            absent = len(want - {(r.task_id, r.repeat) for r in mine})
        out[arm] = Population(
            raw=raw,
            selected=len(mine),
            discarded_attempts=raw - len(mine),
            expected=expected,
            absent=absent,
            scored=scored,
            unscored=len(mine) - scored,
            unexpected=unexpected,
        )
    return out


def certify_runs(data: IngestionResult, config: CertificationConfig) -> CertificationReport:
    keys = [r.key for r in data.records]
    if len(set(keys)) != len(keys):
        dup = sorted({k for k in keys if keys.count(k) > 1})[0]
        raise IngestionError(f"duplicate run identity {tuple(dup)!r}")
    known = set(keys)
    by_key: dict[RecordKey, list[IngestionIssue]] = defaultdict(list)
    unattributable: list[IngestionIssue] = []
    for issue in data.issues:
        if issue.key is None:
            unattributable.append(issue)
        elif issue.key not in known:
            raise IngestionError(
                f"issue from {issue.source!r} names no record: {tuple(issue.key)!r}"
            )
        else:
            by_key[issue.key].append(issue)

    comparisons = sorted({r.comparison for r in data.records})
    if config.manifest is not None and len(comparisons) > 1:
        raise ValueError(
            f"a manifest names no comparison but records span {comparisons}: certify one at a time"
        )
    tolerance = config.time_tolerance_s
    certificates = tuple(
        certify_run(r, time_tolerance_s=tolerance, issues=by_key.get(r.key, ()))
        for r in data.records
    )
    selected, _ = select_attempts(data.records, config.attempt)

    pops: dict[str, dict[str, Population]] = {}
    for cmp in comparisons or [""]:
        mine = [r for r in data.records if r.comparison == cmp]
        arms = sorted({r.arm for r in mine} | {a for a, _, _ in (config.manifest or ())})
        pops[cmp] = population(mine, config, arms)
    notes = list(data.notes)
    if tolerance != data.recommended_time_tolerance_s:
        notes.append(
            f"time_tolerance_s is {tolerance}, not the adapter's recommended "
            f"{data.recommended_time_tolerance_s}"
        )
    if config.manifest is None:
        notes.append("no manifest: absent cells cannot be counted and coverage is not established")
    for cmp, by_arm in pops.items():
        n = sum(p.unexpected for p in by_arm.values())
        if n:
            notes.append(f"comparison {cmp!r}: {n} selected cell(s) are outside the manifest")

    return CertificationReport(
        certificates=certificates,
        selected=frozenset(r.key for r in selected),
        unattributable=tuple(unattributable),
        coverage_complete=not unattributable,
        source_counts=data.source_counts,
        adapters=data.adapters,
        config=config,
        effective_time_tolerance_s=tolerance,
        # Every issue the certification used: the inputs (unattributable ones
        # included) plus the graph issues derived from the records, exactly as
        # the JSON report carries them, so a report rebuilt from its JSON
        # recomputes the same digest.
        digest=inputs_digest(
            data.records, [i for c in certificates for i in c.issues] + unattributable
        ),
        population=pops,
        notes=tuple(notes),
        recommended_time_tolerance_s=data.recommended_time_tolerance_s,
    )

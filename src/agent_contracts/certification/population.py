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

from agent_contracts.certification.canonical import records_digest
from agent_contracts.certification.checks import RunCertificate, certify_run
from agent_contracts.certification.model import (
    IngestionError,
    IngestionIssue,
    IngestionResult,
    RecordKey,
    RunRecord,
    _freeze,
)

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
    population: Mapping[str, Population]  # per arm
    notes: tuple[str, ...] = field(default=())

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_counts", _freeze(self.source_counts))
        object.__setattr__(self, "adapters", _freeze(self.adapters))
        object.__setattr__(self, "population", _freeze(self.population))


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
    wanted = set(arms)
    cells: dict[str, dict[tuple[str, str], bool | str | None]] = {a: {} for a in arms}
    for r in records:
        if r.arm in wanted:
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
    selected, _ = select_attempts(records, config.attempt)
    out: dict[str, Population] = {}
    for arm in arms:
        raw = sum(1 for r in records if r.arm == arm)
        mine = [r for r in selected if r.arm == arm]
        scored = sum(1 for r in mine if r.score is not None)
        expected: int | None = None
        absent: int | None = None
        if config.manifest is not None:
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

    tolerance = config.time_tolerance_s
    certificates = tuple(
        certify_run(r, time_tolerance_s=tolerance, issues=by_key.get(r.key, ()))
        for r in data.records
    )
    selected, _ = select_attempts(data.records, config.attempt)

    arms = sorted({r.arm for r in data.records} | {a for a, _, _ in (config.manifest or ())})
    notes = list(data.notes)
    if tolerance != data.recommended_time_tolerance_s:
        notes.append(
            f"time_tolerance_s is {tolerance}, not the adapter's recommended "
            f"{data.recommended_time_tolerance_s}"
        )
    if config.manifest is None:
        notes.append("no manifest: absent cells cannot be counted and coverage is not established")
    if len({r.comparison for r in data.records}) > 1:
        notes.append("records span several comparisons: per-arm populations pool by arm name")

    return CertificationReport(
        certificates=certificates,
        selected=frozenset(r.key for r in selected),
        unattributable=tuple(unattributable),
        coverage_complete=not unattributable,
        source_counts=data.source_counts,
        adapters=data.adapters,
        config=config,
        effective_time_tolerance_s=tolerance,
        digest=records_digest(data.records),
        population=population(data.records, config, arms),
        notes=tuple(notes),
    )

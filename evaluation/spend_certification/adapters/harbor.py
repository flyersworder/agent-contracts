"""Harbor (Terminal-Bench 2.0) adapter for spend certification.

Reads trial directories ``<data_dir>/<submission>/<job>/<trial>/result.json``
(and the optional sibling ``config.json``) and returns an ``IngestionResult``.

The applied time grant follows Harbor's own formula in ``Trial.__init__``
(``HARBOR_SOURCE``: ``harbor-framework/harbor``, ``src/harbor/trial/trial.py``
lines 110-117 at commit ``741a57db87a46a5258a175ae916433e727f9dcf4``). The trials
are not known to record the Harbor version; a top-level ``harbor_version`` string
is read if present (that field name is UNCONFIRMED against real trials), else the
derivation says ``unrecorded`` and the result carries a note naming the source
commit::

    min(override or base, max or inf) * (agent_timeout_multiplier
                                         if agent_timeout_multiplier is not None
                                         else timeout_multiplier)

Harbor uses Python ``or``, so a 0 override or a 0 cap falls back to the base or
to no cap. The archived pilot reader (``tbench_report.py``) tests ``is not None``
instead; the two differ only on zeros.

Security: ``result.json`` and ``config.json`` embed an ``agent.env`` mapping that
holds credentials. This module reads WHITELISTED fields only, by name. It never
iterates a config mapping, and never copies one into a record, an issue, a
derivation or a note. The metadata it does copy is held to controlled
vocabularies (module constants beside ``TESTED_REVISIONS``): ``exception_type``
to ``EXCEPTION_TYPES`` (the classes in the real Terminal-Bench 2.0 trials plus
common Python builtins), ``harbor_version`` to ``KNOWN_HARBOR_VERSIONS`` (empty:
no real trial records one, so only the adapter's own ``unrecorded`` sentinel
appears verbatim) and the timeouts file's ``commit`` to ``TESTED_REVISIONS``
(in the untested-revision error and note too). A value outside its vocabulary is
recorded as ``unlisted:<first 12 hex digits of its SHA-256>`` with one note per
field, so distinct values stay distinct and none is reproduced. The legacy
timeout predicate keeps a boolean (``provenance["legacy_timed_out"]``),
computed from the raw string before mapping. Identity fields (the submission
directory as arm, the task name, the trial path as run id) are copied
verbatim, because identity must round-trip.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from agent_contracts.certification import (
    Bound,
    CertificationConfig,
    Consumption,
    Derivation,
    Grant,
    IngestionError,
    IngestionIssue,
    IngestionResult,
    Limit,
    RecordKey,
    RunRecord,
    Stop,
    StopStatus,
    as_count,
)
from agent_contracts.core.contract import BINARY64_EXACT_INT_BOUND
from evaluation.spend_certification.adapters._fields import FieldCheck

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

# 2: times without a timezone accepted, copied ones not
# 3: a trial without its configuration has an unknown grant, not the default one
HARBOR_ADAPTER = ("harbor", "3")
TIME_TOLERANCE_S = 60.0
HARBOR_SOURCE = (
    "harbor-framework/harbor",
    "741a57db87a46a5258a175ae916433e727f9dcf4",
    "src/harbor/trial/trial.py:110-117",
)
# terminal-bench 2.0 commit the pilot ran against (from its timeouts file).
TESTED_REVISIONS: frozenset[str] = frozenset({"69671fbaac6d67a7ef0dfec016cc38a64ef7a77c"})

# Controlled vocabularies for the metadata the adapter copies (see the module
# docstring). A value outside one is recorded as ``unlisted:<sha256[:12]>``.
# Exception classes: those in the real Terminal-Bench 2.0 trials, plus common
# Python builtins.
EXCEPTION_TYPES: frozenset[str] = frozenset(
    {
        # Harbor's own, seen in the real trials
        "AgentSetupTimeoutError",
        "AgentTimeoutError",
        "EnvironmentStartTimeoutError",
        "NonZeroAgentExitCodeError",
        "RewardFileNotFoundError",
        "VerifierTimeoutError",
        # Python builtins seen in the real trials
        "AttributeError",
        "KeyError",
        "NameError",
        "OSError",
        "RuntimeError",
        # other Python builtins (and two stdlib errors)
        "TimeoutError",
        "ValueError",
        "TypeError",
        "IndexError",
        "FileNotFoundError",
        "PermissionError",
        "ConnectionError",
        "MemoryError",
        "RecursionError",
        "NotImplementedError",
        "AssertionError",
        "ImportError",
        "ModuleNotFoundError",
        "UnicodeDecodeError",
        "JSONDecodeError",
        "CalledProcessError",
    }
)
# Harbor versions known to be real. No real trial records one, so it is empty:
# every recorded value is unlisted, and only the adapter's own "unrecorded"
# sentinel (written when a trial records none) appears verbatim.
KNOWN_HARBOR_VERSIONS: frozenset[str] = frozenset()

_FORMULA = (
    "min(override_timeout_sec or base, max_timeout_sec or inf) * "
    "(agent_timeout_multiplier if agent_timeout_multiplier is not None "
    "else timeout_multiplier)"
)
_STANDARD_FORMULA = (
    "standard grant = the task's base agent timeout (multiplier 1, no override, no cap)"
)
_UNBOUNDED = ("tokens", "cost_usd", "tool_invocations", "iterations")
_STOP_PHASE = {
    "AgentTimeoutError": "agent",
    "VerifierTimeoutError": "verifier",
    "AgentSetupTimeoutError": "setup",
    "EnvironmentStartTimeoutError": "setup",
}


def config(**fields: Any) -> CertificationConfig:
    return CertificationConfig(time_tolerance_s=TIME_TOLERANCE_S, **fields)


def harbor_timeout(base: float, cfg: Mapping[str, Any]) -> float:
    """Harbor's applied agent timeout; ``cfg`` is a flat mapping of the four inputs."""
    override = cfg.get("override_timeout_sec")
    cap = cfg.get("max_timeout_sec")
    limit = min(override or base, cap or math.inf)
    agent_mult = cfg.get("agent_timeout_multiplier")
    mult = agent_mult if agent_mult is not None else cfg.get("timeout_multiplier", 1.0)
    return limit * mult  # type: ignore[no-any-return]


def _task_key(name: str) -> str:
    return name.removeprefix("terminal-bench/").replace(".", "-")


def _number(value: Any, name: str, *, allow_none: bool = True) -> float | None:
    if value is None and allow_none:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise IngestionError(f"{name}: not a finite number")
    if value < 0:  # before finiteness, so a negative of any size reads "negative"
        raise IngestionError(f"{name}: negative")
    try:
        finite = math.isfinite(value)
    except OverflowError:  # an int beyond float range
        finite = False
    if not finite:
        raise IngestionError(f"{name}: not a finite number")
    return value


def _out_of_range(value: Any) -> bool:
    """An int a binary64 float cannot hold exactly: ``float()`` would round it."""
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and abs(value) > BINARY64_EXACT_INT_BOUND
    )


_NOT_BINARY64 = "is an int beyond 2**53, not exactly representable as a binary64 float"
_APPLIED_NOT_BINARY64 = (
    "applied timeout grant (base x multiplier) is not exactly representable as a "
    "finite binary64 float"
)


def _applied_in_range(base: Any, inputs: Mapping[str, Any]) -> bool:
    """Whether the applied grant from in-range inputs is itself a finite binary64 value."""
    try:
        applied = harbor_timeout(base, inputs)
    except OverflowError:
        return False
    if isinstance(applied, int) and not isinstance(applied, bool):
        return abs(applied) <= BINARY64_EXACT_INT_BOUND
    return math.isfinite(applied)


def _cost(value: Any) -> tuple[float | None, str | None]:
    """(reported cost, problem); non-positive means not recorded, as in the pilot.

    An int beyond 2**53 is never rounded: the cost is not recorded and the
    problem becomes an issue on ``cost_usd``.
    """
    if value is None:
        return None, None
    if _out_of_range(value):
        return None, f"cost_usd {_NOT_BINARY64}"
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise IngestionError("cost_usd: not a finite number")
    return (float(value) if value > 0 else None), None


def _timeouts_by_key(timeouts: Mapping[str, Any]) -> tuple[str, dict[str, float]]:
    commit = timeouts.get("commit")
    if not isinstance(commit, str) or not commit:
        raise IngestionError("timeouts file records no benchmark 'commit'")
    tasks = timeouts.get("tasks")
    if not isinstance(tasks, dict):
        raise IngestionError("timeouts file has no 'tasks' mapping")
    out: dict[str, float] = {}
    for name in tasks:
        key = _task_key(name)
        if key in out:
            raise IngestionError(f"two task names normalise to {key!r}")
        entry = tasks[name]
        base = entry.get("agent_timeout_sec") if isinstance(entry, dict) else None
        if isinstance(base, bool) or not isinstance(base, (int, float)) or not base > 0:
            raise IngestionError(f"task {name!r}: no positive agent_timeout_sec")
        out[key] = base
    return commit, out


_TIME_OF_DAY = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


def _parse_ts(value: Any) -> datetime | None:
    # A bare date would parse as midnight and give a made-up duration.
    if not isinstance(value, str) or not _TIME_OF_DAY.match(value):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _zoned(ts: datetime) -> bool:
    return ts.tzinfo is not None


# One zone per clock-change rule: the United States changes at 02:00 local time,
# Europe at 01:00 UTC, which falls at a different local time in each of its zones.
_CLOCK_CHANGE_ZONES = tuple(
    ZoneInfo(z) for z in ("America/New_York", "Europe/London", "Europe/Berlin", "Europe/Athens")
)
_CLOCK_MARGIN = timedelta(hours=2)


def _near_clock_change(start: datetime, end: datetime) -> bool:
    """Whether local times this close to a US or EU clock change may be an hour out."""
    a, b = start - _CLOCK_MARGIN, end + _CLOCK_MARGIN
    return any(
        a.replace(tzinfo=z).utcoffset() != b.replace(tzinfo=z).utcoffset()
        for z in _CLOCK_CHANGE_ZONES
    )


def _outside_trial(span: Any, trial: Mapping[str, Any]) -> bool:
    """Whether the agent phase starts before, or ends after, the trial it belongs to."""
    start, end = _parse_ts(span["started_at"]), _parse_ts(span["finished_at"])
    first, last = _parse_ts(trial.get("started_at")), _parse_ts(trial.get("finished_at"))
    if start is None or end is None or first is None or last is None:
        return False
    if len({_zoned(t) for t in (start, end, first, last)}) > 1:
        return False
    return start < first or end > last


def _span_key(span: Any) -> tuple[str, str] | None:
    if not isinstance(span, dict) or not span.get("started_at") or not span.get("finished_at"):
        return None
    return str(span["started_at"]), str(span["finished_at"])


def _elapsed(span: Any) -> tuple[float | None, str | None]:
    """(seconds, problem). Missing timing is not a problem; bad timing is.

    Only the duration matters, so two stamps without a timezone are fine: they
    come from one clock, unless that clock was changed in between. One with and
    one without cannot be subtracted.
    """
    if not isinstance(span, dict) or not span.get("started_at") or not span.get("finished_at"):
        return None, None
    start = _parse_ts(span["started_at"])
    end = _parse_ts(span["finished_at"])
    if start is None or end is None:
        return None, "agent_execution timestamps are unparseable"
    if _zoned(start) != _zoned(end):
        return None, "only one agent_execution timestamp has a timezone"
    seconds = (end - start).total_seconds()
    if seconds < 0:
        return None, "agent_execution finished before it started"
    if not _zoned(start) and _near_clock_change(start, end):
        return None, "agent_execution has no timezone and lies near a clock change"
    return seconds, None


def _pilot_seconds(span: Any) -> float | None:
    """Elapsed time exactly as ``tbench_report._seconds`` computes it (legacy only)."""
    if not isinstance(span, dict) or not span.get("started_at") or not span.get("finished_at"):
        return None
    try:
        start = datetime.fromisoformat(str(span["started_at"]).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(span["finished_at"]).replace("Z", "+00:00"))
        return (end - start).total_seconds()
    except (ValueError, TypeError):
        return None


def _whitelist(cfg: Any) -> dict[str, Any]:
    """The four timeout inputs, read by name from a Harbor config mapping."""
    cfg = cfg if isinstance(cfg, dict) else {}
    agent = cfg.get("agent")
    agent = agent if isinstance(agent, dict) else {}
    return {
        "timeout_multiplier": cfg.get("timeout_multiplier"),
        "agent_timeout_multiplier": cfg.get("agent_timeout_multiplier"),
        "override_timeout_sec": agent.get("override_timeout_sec"),
        "max_timeout_sec": agent.get("max_timeout_sec"),
    }


def _grant(base: float, inputs: dict[str, Any], commit: str, version: str) -> Grant:
    applied = harbor_timeout(base, inputs)
    if not applied > 0:
        raise IngestionError(f"non-positive applied timeout grant ({applied!r}) on a trial")
    return Grant(
        limits={
            **{d: Limit(bound=Bound.UNBOUNDED) for d in _UNBOUNDED},
            "time_s": Limit(bound=Bound.FINITE, value=applied),
        },
        phase={"time_s": "agent"},
        derivation=Derivation(
            adapter="harbor",
            formula=_FORMULA,
            inputs={**inputs, "base": base},
            harness_version=version,
            benchmark_revision=commit,
        ),
    )


def _unknown_time(inputs: dict[str, Any], base: Any, commit: str, version: str) -> Grant:
    """The grant when the timeout inputs are missing or out of range: time is unknown."""
    return Grant(
        limits={
            **{d: Limit(bound=Bound.UNBOUNDED) for d in _UNBOUNDED},
            "time_s": Limit(bound=Bound.UNKNOWN),
        },
        phase={"time_s": "agent"},
        derivation=Derivation(
            adapter="harbor",
            formula=_FORMULA,
            inputs={**inputs, "base": base},
            harness_version=version,
            benchmark_revision=commit,
        ),
    )


def _standard(base: float, commit: str, version: str) -> Grant:
    return Grant(
        limits={
            **{d: Limit(bound=Bound.UNBOUNDED) for d in _UNBOUNDED},
            "time_s": (
                Limit(bound=Bound.UNKNOWN)
                if _out_of_range(base)
                else Limit(bound=Bound.FINITE, value=base)
            ),
        },
        phase={"time_s": "agent"},
        derivation=Derivation(
            adapter="harbor",
            formula=_STANDARD_FORMULA,
            inputs={
                "timeout_multiplier": 1.0,
                "agent_timeout_multiplier": None,
                "override_timeout_sec": None,
                "max_timeout_sec": None,
                "base": base,
            },
            harness_version=version,
            benchmark_revision=commit,
        ),
    )


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def load(
    data_dir: Path,
    timeouts: Mapping[str, Any],
    *,
    model: str,
    allow_untested: bool = False,
    submissions: Collection[str] | None = None,
) -> IngestionResult:
    """Read every trial under ``data_dir``, or only those of the named ``submissions``."""
    raw_commit, bases = _timeouts_by_key(timeouts)
    check = FieldCheck()
    # Only a tested revision appears verbatim, in the error and note as anywhere.
    commit = check.listed(raw_commit, TESTED_REVISIONS, "benchmark commit")
    notes: list[str] = []
    if raw_commit not in TESTED_REVISIONS:
        if not allow_untested:
            raise IngestionError(
                f"benchmark revision {commit!r} is outside the tested set; pass allow_untested=True"
            )
        notes.append(f"benchmark revision {commit} is outside the tested revisions (allowed)")

    comparison = f"terminal-bench-2.0/{model}"
    raw: list[tuple[str, str, str, datetime, str, dict[str, Any]]] = []
    unattributable: list[IngestionIssue] = []
    skipped_job = 0
    unreadable = 0
    subs = sorted(p for p in data_dir.iterdir() if p.is_dir())
    if submissions is not None:
        absent = set(submissions) - {p.name for p in subs}
        if absent:
            raise IngestionError(f"{len(absent)} of the requested submissions are not in the data")
        subs = [p for p in subs if p.name in submissions]
    for sub in subs:
        for path in sorted(sub.glob("*/*/result.json")):
            rel = path.relative_to(data_dir).as_posix()
            try:
                r = _read_json(path)
            except (OSError, ValueError) as exc:
                unreadable += 1
                unattributable.append(
                    IngestionIssue(
                        source=f"harbor:{rel}",
                        message=f"unreadable result.json: {type(exc).__name__}",
                    )
                )
                continue
            if not isinstance(r, dict) or "task_name" not in r:
                skipped_job += 1
                continue
            raw.append((sub.name, rel, _task_key(str(r["task_name"])), _order_ts(r), str(path), r))

    ranks: dict[tuple[str, str], list[tuple[datetime, str]]] = defaultdict(list)
    bad_groups: set[tuple[str, str]] = set()
    for arm, rel, task, ts, _p, _r in raw:
        ranks[(arm, task)].append((ts, rel))
        if ts == _UNUSABLE_TS:
            bad_groups.add((arm, task))
    unranked = sum(len(ranks[g]) for g in bad_groups)
    for lst in ranks.values():
        lst.sort()

    # Two trials cannot share an agent phase, so a shared span is a copy in at
    # least one of them, and nothing says in which.
    spans = Counter(
        (arm, key)
        for arm, _rel, _task, _ts, _p, r in raw
        if (key := _span_key(r.get("agent_execution"))) is not None
    )

    records: list[RunRecord] = []
    issues: list[IngestionIssue] = list(unattributable)
    version_seen: set[str] = set()
    for arm, rel, task, ts, path_s, r in raw:
        if task not in bases:
            raise IngestionError(f"trial task {task!r} has no entry in the timeouts file")
        base = bases[task]
        repeat = str(1 + ranks[(arm, task)].index((ts, rel)))
        version = r.get("harbor_version")
        if isinstance(version, str) and version:
            version = check.listed(version, KNOWN_HARBOR_VERSIONS, "harbor_version")
        else:
            version = "unrecorded"
        version_seen.add(version)

        wl = _whitelist(r.get("config"))
        # A raw timeout input a binary64 float cannot hold is kept verbatim in
        # the derivation (legacy() reads it) but never converted: time is
        # unknown on this trial and an issue says why.
        # Only a non-negative value is "wide"; a negative one is fatal in _number.
        wide = [name for name, value in wl.items() if _out_of_range(value) and value >= 0]
        if _out_of_range(base):
            wide.append("agent_timeout_sec")
        inputs = {
            name: value if name in wide else _number(value, name) for name, value in wl.items()
        }
        # Harbor's default is 1 where a recorded configuration leaves the field
        # out; a trial with no configuration says nothing about its multiplier.
        configured = isinstance(r.get("config"), dict)
        if configured and inputs["timeout_multiplier"] is None:
            inputs["timeout_multiplier"] = 1.0
        applied_wide = configured and not wide and not _applied_in_range(base, inputs)
        if not configured or wide or applied_wide:
            grant = _unknown_time(inputs, base, commit, version)
        else:
            grant = _grant(base, inputs, commit, version)

        ar = r.get("agent_result")
        ar = ar if isinstance(ar, dict) else {}
        n_in = as_count(ar.get("n_input_tokens"), field="n_input_tokens")
        n_out = as_count(ar.get("n_output_tokens"), field="n_output_tokens")
        tokens = n_in + n_out if n_in is not None and n_out is not None and n_out > 0 else None
        cost, cost_problem = _cost(ar.get("cost_usd"))
        span = r.get("agent_execution")
        elapsed, problem = _elapsed(span)
        if elapsed is not None and spans[(arm, _span_key(span))] > 1:
            elapsed, problem = None, "agent_execution times are shared with another trial"
        elif elapsed is not None and _outside_trial(span, r):
            elapsed, problem = None, "agent_execution lies outside its own trial"

        exc = r.get("exception_info")
        exc_type = exc.get("exception_type") if isinstance(exc, dict) else None
        exc_type = exc_type if isinstance(exc_type, str) else None
        stops: tuple[Stop, ...] = ()
        if exc_type in _STOP_PHASE:
            stops = (Stop(dimension="time_s", phase=_STOP_PHASE[exc_type], source_event=exc_type),)

        vr = r.get("verifier_result")
        rewards = vr.get("rewards") if isinstance(vr, dict) else None
        reward = rewards.get("reward") if isinstance(rewards, dict) else None
        score = _number(reward, "reward")

        key = RecordKey(comparison, arm, task, repeat, 1)
        source = f"harbor:{rel}"
        record = RunRecord(
            run_id=rel.removesuffix("/result.json"),
            comparison=comparison,
            arm=arm,
            task_id=task,
            repeat=repeat,
            attempt=1,
            grant=grant,
            standard_grant=_standard(base, commit, version),
            consumption=Consumption(tokens=tokens, cost_usd=cost, elapsed_s=elapsed),
            score=None if score is None else float(score),
            stops=stops,
            # Harbor writes the field, null if nothing was raised; without it, no
            # stop is known, not even that there was none.
            stop_status=StopStatus.OBSERVED if "exception_info" in r else StopStatus.NOT_REPORTED,
            provenance=_provenance(exc_type, r.get("agent_execution"), check),
            source=source,
        )
        records.append(record)
        if not configured:
            issues.append(
                IngestionIssue(
                    source=source,
                    message="the trial records no configuration, so its limit is unknown",
                    key=key,
                    dimensions=frozenset({"time_s"}),
                )
            )
        if wide:
            issues.append(
                IngestionIssue(
                    source=source,
                    message=f"timeout input(s) {', '.join(sorted(wide))} {_NOT_BINARY64}",
                    key=key,
                    dimensions=frozenset({"time_s"}),
                )
            )
        if applied_wide:
            issues.append(
                IngestionIssue(
                    source=source,
                    message=_APPLIED_NOT_BINARY64,
                    key=key,
                    dimensions=frozenset({"time_s"}),
                )
            )
        if cost_problem:
            issues.append(
                IngestionIssue(
                    source=source,
                    message=cost_problem,
                    key=key,
                    dimensions=frozenset({"cost_usd"}),
                )
            )
        if problem:
            issues.append(
                IngestionIssue(
                    source=source, message=problem, key=key, dimensions=frozenset({"time_s"})
                )
            )
        sibling = Path(path_s).with_name("config.json")
        if sibling.exists():
            diff = _sibling_differs(sibling, wl)
            if diff:
                issues.append(
                    IngestionIssue(
                        source=source, message=diff, key=key, dimensions=frozenset({"time_s"})
                    )
                )

    notes += check.notes("trial")
    if "unrecorded" in version_seen:
        notes.append(
            "Harbor version is not recorded in the trials; the timeout formula was read from "
            f"{HARBOR_SOURCE[0]} {HARBOR_SOURCE[2]} at commit {HARBOR_SOURCE[1]}"
        )
    if unranked:
        notes.append(
            f"{unranked} trial(s) in groups with a trial lacking a usable started_at: "
            "missing or unparseable stamps rank first, naive stamps are taken as UTC, "
            "ties break by relative path"
        )
    return IngestionResult(
        records=tuple(records),
        issues=tuple(issues),
        source_counts={
            "trial_files": len(raw),
            "skipped_job_files": skipped_job,
            "unreadable_files": unreadable,
        },
        adapters={HARBOR_ADAPTER[0]: HARBOR_ADAPTER[1]},
        recommended_time_tolerance_s=TIME_TOLERANCE_S,
        notes=tuple(notes),
    )


def _provenance(exc_type: str | None, span: Any, check: FieldCheck) -> dict[str, str]:
    out: dict[str, str] = {}
    if exc_type:
        out["exception_type"] = check.listed(exc_type, EXCEPTION_TYPES, "exception_type")
        # The pilot's predicate, computed from the RAW string before mapping and
        # kept as a boolean, so legacy() never needs it (an unlisted one is not
        # recorded).
        out["legacy_timed_out"] = "true" if "Timeout" in exc_type else "false"
    legacy_s = _pilot_seconds(span)
    if legacy_s is not None:
        out["legacy_elapsed_s"] = repr(legacy_s)  # for legacy() only
        if not _zoned(datetime.fromisoformat(str(span["started_at"]).replace("Z", "+00:00"))):
            out["timestamps"] = NO_TIMEZONE
    return out


# Provenance of a trial whose agent span has no timezone, on either stamp.
NO_TIMEZONE = "no timezone"

_UNUSABLE_TS = datetime.min.replace(tzinfo=UTC)


def _order_ts(r: dict[str, Any]) -> datetime:
    """Sort key for repeat ranking.

    Missing or unparseable stamps rank first, naive stamps are taken as UTC, and
    ties break by relative path (the caller sorts ``(ts, relative_path)`` tuples).
    """
    ts = _parse_ts(r.get("started_at"))
    if ts is None:
        return _UNUSABLE_TS
    return ts if _zoned(ts) else ts.replace(tzinfo=UTC)


def _sibling_differs(path: Path, embedded: dict[str, Any]) -> str | None:
    try:
        other = _whitelist(_read_json(path))
    except (OSError, ValueError):
        return "sibling config.json is unreadable"
    names = [k for k in embedded if embedded[k] != other[k]]
    if not names:
        return None
    return "sibling config.json differs from the embedded config on: " + ", ".join(names)


def _beyond(sec: float, limit: Any) -> bool:
    """The pilot's ``sec > limit + TIME_TOLERANCE_S``; a limit beyond float range is never exceeded."""
    try:
        return bool(sec > limit + TIME_TOLERANCE_S)
    except OverflowError:
        return False


def legacy(data: IngestionResult) -> dict[str, dict[str, int]]:
    """The pilot's per-arm predicates, from the adapter's records.

    ``trials``, ``solved`` (reward >= 1.0), ``overran_unstopped`` (agent phase
    beyond the pilot's grant plus 60 s, no timeout exception) and
    ``beyond_standard`` (beyond the task's base timeout plus 60 s, no timeout).
    The pilot's grant uses ``is not None``, recomputed here from the derivation
    inputs, so zeros behave as in the pilot; elapsed time is the pilot's own
    (``provenance["legacy_elapsed_s"]``), so naive timestamps still count.

    Preconditions: the adapter is fatal where the pilot produced numbers, so
    ``load`` raises (and ``legacy`` is never reached) for a negative, boolean or
    string reward, a fractional or negative token count, a negative or boolean
    config number, and an ``agent_timeout_multiplier`` of 0 (non-positive grant).

    The reverse direction: the pilot raises (or fails) where ``legacy`` returns
    counts, namely mixed naive/aware stamps, malformed or non-string stamps, a
    non-dict ``agent_execution`` span, and a null ``timeout_multiplier`` (the
    adapter defaults it to 1.0). On such trials ``legacy`` treats the elapsed
    time as missing or computes it, where the pilot would not have run.
    """
    out: dict[str, dict[str, int]] = {}
    for rec in data.records:
        row = out.setdefault(
            rec.arm, {"trials": 0, "solved": 0, "overran_unstopped": 0, "beyond_standard": 0}
        )
        inp = rec.grant.derivation.inputs
        base = inp["base"]
        override, cap = inp["override_timeout_sec"], inp["max_timeout_sec"]
        mult = inp["agent_timeout_multiplier"]
        if mult is None:
            mult = inp["timeout_multiplier"]
        if mult is None:  # no configuration recorded; the pilot took the default
            mult = 1.0
        limit = override if override is not None else base
        if cap is not None:
            limit = min(limit, cap)
        try:
            grant = limit * mult
        except OverflowError:  # beyond float range: no recorded elapsed time exceeds it
            grant = math.inf
        timed_out = rec.provenance.get("legacy_timed_out") == "true"
        raw_s = rec.provenance.get("legacy_elapsed_s")
        sec = float(raw_s) if raw_s is not None else None
        row["trials"] += 1
        row["solved"] += int(rec.score is not None and rec.score >= 1.0)
        if sec is not None and not timed_out:
            row["overran_unstopped"] += int(_beyond(sec, grant))
            row["beyond_standard"] += int(_beyond(sec, base))
    return out

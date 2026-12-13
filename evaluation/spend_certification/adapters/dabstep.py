"""DABStep adapter for spend certification.

Reads the pilot's results JSONL (one line per run: ``task_id``, ``arm``,
``input_tokens``, ``output_tokens``, ``turns``, ``tool_calls``, ``trace_path``,
``verdict``, ``forced_answer``, ``token_cap``, ``request_limit``, ``provider_tag``,
``quantization``, ``reasoning_effort``) and the gzipped traces beside it
(``<results_dir>/../traces/<trace_path>``, as ``dabstep_pilot.load_run`` finds them),
and returns an ``IngestionResult``.

The applied grant is uniform per run: ``token_cap`` total tokens, ``request_limit``
iterations, ``MAX_TOOL_CALLS`` tool invocations (not recorded in the rows, taken from
the harness source as the pilot does), unbounded cost, and no time grant.

Executed tool calls are the ``tool-return`` parts of the trace. A results row's
``tool_calls`` lists every call the model REQUESTED, including calls the harness
refused at the cap, so it is recorded only as ``requested_tool_calls``.

Security: results lines and traces can carry arbitrary text (prompts, tool arguments,
answers). This module reads WHITELISTED fields by name, counts ``part_kind`` values,
and never copies a message, a tool argument or a results line into a record, an issue,
a derivation or a note.
"""

from __future__ import annotations

import gzip
import json
import re
import zlib
from collections import Counter, defaultdict
from typing import TYPE_CHECKING, Any

from agent_contracts.certification import (
    Bound,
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

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

DABSTEP_ADAPTER = ("dabstep", "1")

# The four-arm runs the pilot's headline table is built from; this is the tested
# population (same mapping as dabstep_pilot.RUNS).
RUNS: dict[str, str] = {
    "glm-5.3-flash": "glm-full.jsonl",
    "deepseek-v4-flash": "dsflash-full.jsonl",
    "gpt-5.6-sol": "sol-full.jsonl",
    "claude-sonnet-5": "sonnet5-full.jsonl",
}
ARMS = ("schema_only", "manual_prompt", "contract_hollow", "contract")
COMPARATORS = ARMS[:-1]
REFERENCE_ARM = ARMS[-1]
MAX_TOOL_CALLS = 40  # dce/agent.py's MAX_TOOL_CALLS; the rows record no tool-call limit
_COMPLETE_CASE_MODELS = frozenset({"deepseek-v4-flash"})  # the pilot complete-cased this one

_FORMULA = (
    "uniform per-run grant: tokens = token_cap, iterations = request_limit, "
    "tool_invocations = MAX_TOOL_CALLS, cost unbounded, no time grant"
)
_PROVENANCE_FIELDS = ("provider_tag", "quantization", "reasoning_effort")
_TOOL_RETURN = "tool-return"
_TOOL_CALL = "tool-call"


class _TraceError(Exception):
    """A trace that cannot give an executed count (never carries trace content)."""


def _read_trace(path: Path) -> tuple[int, bool]:
    """(tool-return count, floor). Raises ``_TraceError`` with a content-free reason."""
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            messages = json.load(fh)
    except FileNotFoundError as exc:
        raise _TraceError("trace file is missing") from exc
    except (OSError, EOFError, zlib.error) as exc:
        raise _TraceError(f"trace is unreadable ({type(exc).__name__})") from exc
    except ValueError as exc:  # JSONDecodeError and UnicodeDecodeError
        raise _TraceError(f"trace is not valid JSON ({type(exc).__name__})") from exc
    if not isinstance(messages, list):
        raise _TraceError("trace is not a list of messages")
    returns = 0
    last_requested = False
    last_answered = False
    for msg in messages:
        parts = msg.get("parts") if isinstance(msg, dict) else None
        if not isinstance(parts, list):
            raise _TraceError("trace has a message without a parts list")
        kinds: list[str] = []
        for part in parts:
            kind = part.get("part_kind") if isinstance(part, dict) else None
            if not isinstance(kind, str):
                raise _TraceError("trace has a part without a string part_kind")
            kinds.append(kind)
        returns += kinds.count(_TOOL_RETURN)
        last_requested = _TOOL_CALL in kinds
        last_answered = _TOOL_RETURN in kinds
    floor = bool(messages) and last_requested and not last_answered
    return returns, floor


def _mentioned_arms(text: str, arms: list[str]) -> set[str]:
    """Arm names in ``text``, longest first, each match blanked so a prefix cannot recur."""
    found: set[str] = set()
    for arm in sorted(arms, key=len, reverse=True):
        if arm in text:
            found.add(arm)
            text = text.replace(arm, " " * len(arm))
    return found


def _mentions_task(text: str, task: str) -> bool:
    return re.search(rf"(?<![0-9A-Za-z]){re.escape(task)}(?![0-9A-Za-z])", text) is not None


def _check_trace_identity(
    trace_path: str, task: str, arm: str, tasks: set[str], arms: list[str], where: str
) -> None:
    """Fatal when the trace path names a different run (a path naming nothing passes)."""
    name = trace_path.replace("\\", "/")
    named_arms = _mentioned_arms(name, arms)
    if named_arms and arm not in named_arms:
        raise IngestionError(f"{where}: trace path names a different arm than the run's")
    others = [t for t in tasks if t != task and _mentions_task(name, t)]
    if others and not _mentions_task(name, task):
        raise IngestionError(f"{where}: trace path names a different task than the run's")


def _grant(token_cap: int, request_limit: int) -> Grant:
    return Grant(
        limits={
            "tokens": Limit(bound=Bound.FINITE, value=token_cap),
            "cost_usd": Limit(bound=Bound.UNBOUNDED),
            "tool_invocations": Limit(bound=Bound.FINITE, value=MAX_TOOL_CALLS),
            "iterations": Limit(bound=Bound.FINITE, value=request_limit),
            "time_s": Limit(bound=Bound.NOT_APPLICABLE),
        },
        derivation=Derivation(
            adapter=DABSTEP_ADAPTER[0],
            formula=_FORMULA,
            inputs={
                "token_cap": token_cap,
                "request_limit": request_limit,
                "max_tool_calls": MAX_TOOL_CALLS,
            },
        ),
    )


def _identity(r: Any) -> tuple[str, str] | None:
    if not isinstance(r, dict):
        return None
    task, arm = r.get("task_id"), r.get("arm")
    if isinstance(task, bool) or not isinstance(task, (str, int)) or not isinstance(arm, str):
        return None
    return (str(task), arm) if arm else None


def _required_count(r: dict[str, Any], name: str, where: str) -> int:
    value = as_count(r.get(name), field=name)
    if value is None:
        raise IngestionError(f"{where}: no {name}: the run has no grant")
    return value


def load(
    results_dir: Path,
    runs: Mapping[str, str] = RUNS,
    *,
    allow_untested: bool = False,
) -> IngestionResult:
    notes: list[str] = []
    for model, fname in runs.items():
        if RUNS.get(model) != fname:
            if not allow_untested:
                raise IngestionError(
                    f"results file {fname!r} for {model!r} is outside the tested population; "
                    "pass allow_untested=True"
                )
            notes.append(
                f"results file {fname} for {model} is outside the tested population (allowed)"
            )
    traces_dir = (results_dir.parent / "traces").resolve()

    parsed: list[tuple[str, str, int, dict[str, Any], str, str]] = []
    issues: list[IngestionIssue] = []
    n_lines = bad_lines = 0
    for model, fname in runs.items():
        path = results_dir / fname
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            raise IngestionError(
                f"results file {fname!r} is unreadable ({type(exc).__name__})"
            ) from exc
        for lineno, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            n_lines += 1
            source = f"dabstep:{fname}:{lineno}"
            try:
                r = json.loads(line)
            except ValueError:
                r = None
                reason = "results line is not valid JSON"
            else:
                reason = "results line is not an object with a task_id and an arm"
            ident = _identity(r)
            if ident is None:
                bad_lines += 1
                issues.append(IngestionIssue(source=source, message=reason))
                continue
            parsed.append((model, fname, lineno, r, ident[0], ident[1]))

    tasks_by_model: dict[str, set[str]] = defaultdict(set)
    arms_seen: set[str] = set(ARMS)
    for model, _f, _n, _r, task, arm in parsed:
        tasks_by_model[model].add(task)
        arms_seen.add(arm)
    arms_list = sorted(arms_seen)

    attempts: Counter[tuple[str, str, str]] = Counter()
    records: list[RunRecord] = []
    n_floor = n_trace_issues = 0
    for model, fname, lineno, r, task, arm in parsed:
        where = f"dabstep:{fname}:{lineno}"
        attempts[(model, task, arm)] += 1
        attempt = attempts[(model, task, arm)]
        token_cap = _required_count(r, "token_cap", where)
        request_limit = _required_count(r, "request_limit", where)
        n_in = as_count(r.get("input_tokens"), field="input_tokens")
        n_out = as_count(r.get("output_tokens"), field="output_tokens")
        tokens = n_in + n_out if n_in is not None and n_out is not None else None
        turns = as_count(r.get("turns"), field="turns")
        calls = r.get("tool_calls")
        requested = len(calls) if isinstance(calls, list) else None

        key = RecordKey(model, arm, task, "1", attempt)
        executed: int | None = None
        floor = False
        trace_path = r.get("trace_path")
        problem: str | None = None
        if not isinstance(trace_path, str) or not trace_path:
            problem = "the run records no trace_path"
        else:
            _check_trace_identity(trace_path, task, arm, tasks_by_model[model], arms_list, where)
            full = (traces_dir / trace_path).resolve()
            if not full.is_relative_to(traces_dir):
                raise IngestionError(f"{where}: trace path leaves the traces directory")
            try:
                executed, floor = _read_trace(full)
            except _TraceError as exc:
                problem = str(exc)
        if problem is not None:
            n_trace_issues += 1
            issues.append(
                IngestionIssue(
                    source=where,
                    message=problem,
                    key=key,
                    dimensions=frozenset({"tool_invocations"}),
                )
            )
        n_floor += int(floor)

        stops: tuple[Stop, ...] = ()
        if r.get("forced_answer"):
            exact_at_cap = executed == MAX_TOOL_CALLS and not floor
            stops = (
                Stop(
                    dimension="tool_invocations" if exact_at_cap else "unknown",
                    phase="agent",
                    source_event="forced_answer",
                ),
            )
        verdict = r.get("verdict")
        score = 1.0 if verdict == "correct" else 0.0 if verdict == "incorrect" else None
        provenance = {
            name: str(r[name])
            for name in _PROVENANCE_FIELDS
            if isinstance(r.get(name), (str, int, float)) and not isinstance(r.get(name), bool)
        }
        records.append(
            RunRecord(
                run_id=f"{model}/{task}/{arm}/{attempt}",
                comparison=model,
                arm=arm,
                task_id=task,
                repeat="1",
                attempt=attempt,
                grant=_grant(token_cap, request_limit),
                consumption=Consumption(
                    tokens=tokens,
                    iterations=turns,
                    tool_invocations=executed,
                    requested_tool_calls=requested,
                    lower_bound=frozenset({"tool_invocations"}) if floor else frozenset(),
                ),
                score=score,
                stops=stops,
                stop_status=StopStatus.OBSERVED,
                provenance=provenance,
                source=where,
            )
        )

    notes.append(
        "executed tool calls are the tool-return parts of each run's trace; the results row's "
        "tool_calls list is recorded as requested_tool_calls only"
    )
    notes.append(
        "a trace path is checked against its run only where it names an arm or another task "
        "of the same file; a path naming neither is accepted"
    )
    return IngestionResult(
        records=tuple(records),
        issues=tuple(issues),
        source_counts={
            "result_lines": n_lines,
            "bad_lines": bad_lines,
            "records": len(records),
            "trace_issues": n_trace_issues,
            "trace_floors": n_floor,
        },
        adapters={DABSTEP_ADAPTER[0]: DABSTEP_ADAPTER[1]},
        notes=tuple(notes),
    )


def legacy(data: IngestionResult) -> dict[str, dict[str, Any]]:
    """The pilot's per-model summary, from the adapter's records.

    Reproduces ``dabstep_pilot``: a retried (task, arm) keeps its last attempt, the
    DeepSeek run is complete-cased (every arm scoreable on the task) BEFORE certifying,
    and each run is certified by the pilot's own ``certify`` (a real ``verify()``).
    Per model: ``tasks``, ``runs``, ``certified`` (share), ``over_tools``, ``refused``,
    ``min_bound`` (the smallest worst-case contract lead, a fraction), ``forced_by_arm``,
    ``by_arm`` (``runs``, ``correct``, ``certified``) and ``bounds`` per comparator
    (``numerator`` and ``tasks`` as integer counts, and ``pp`` rounded to one decimal).

    Raises ``ValueError`` if a record has no executed or token count, where the pilot
    would not have produced a number.
    """
    from evaluation.spend_certification.dabstep_pilot import Grant as PilotGrant
    from evaluation.spend_certification.dabstep_pilot import certify

    last: dict[tuple[str, str, str], RunRecord] = {}
    for rec in data.records:
        cell = (rec.comparison, rec.task_id, rec.arm)
        if cell not in last or rec.attempt > last[cell].attempt:
            last[cell] = rec

    out: dict[str, dict[str, Any]] = {}
    for model in sorted({m for m, _t, _a in last}):
        rows = {(t, a): r for (m, t, a), r in last.items() if m == model}
        if model in _COMPLETE_CASE_MODELS:
            ok: dict[str, set[str]] = defaultdict(set)
            for (t, a), r in rows.items():
                if r.score is not None:
                    ok[t].add(a)
            keep = {t for t, arms in ok.items() if len(arms) == len(ARMS)}
            rows = {k: r for k, r in rows.items() if k[0] in keep}
        out[model] = _model_summary(rows, certify, PilotGrant)
    return out


def _model_summary(
    rows: Mapping[tuple[str, str], RunRecord], certify: Any, pilot_grant: Any
) -> dict[str, Any]:
    n_certified = over_tools = refused = 0
    by_arm: dict[str, dict[str, int]] = {}
    forced_by_arm: Counter[str] = Counter()
    for (_task, arm), rec in sorted(rows.items()):
        c = rec.consumption
        if c.tool_invocations is None or c.tokens is None or c.iterations is None:
            raise ValueError(
                f"{rec.source}: tool_invocations, tokens or iterations is not recorded, "
                "so the pilot's predicates are undefined"
            )
        lim = rec.grant.limits
        grant = pilot_grant(
            int(lim["tokens"].value or 0), MAX_TOOL_CALLS, int(lim["iterations"].value or 0)
        )
        ok = certify(grant, tokens=c.tokens, tool_calls=c.tool_invocations, iterations=c.iterations)
        forced = any(s.source_event == "forced_answer" for s in rec.stops)
        cell = by_arm.setdefault(arm, {"runs": 0, "correct": 0, "certified": 0})
        cell["runs"] += 1
        cell["correct"] += int(rec.score == 1.0)
        cell["certified"] += int(ok)
        n_certified += int(ok)
        over_tools += int(c.tool_invocations > MAX_TOOL_CALLS)
        refused += max((c.requested_tool_calls or 0) - c.tool_invocations, 0)
        if forced:
            forced_by_arm[arm] += 1

    tasks = {t for t, _a in rows}
    full = sorted(t for t in tasks if all((t, a) in rows for a in ARMS))
    bounds: dict[str, dict[str, Any]] = {}
    for arm in COMPARATORS:
        if not full:
            break
        contract_correct = sum(rows[(t, REFERENCE_ARM)].score == 1.0 for t in full)
        correct = sum(rows[(t, arm)].score == 1.0 for t in full)
        forced_wrong = sum(
            any(s.source_event == "forced_answer" for s in rows[(t, arm)].stops)
            and rows[(t, arm)].score != 1.0
            for t in full
        )
        numerator = contract_correct - correct - forced_wrong
        bounds[arm] = {
            "numerator": numerator,
            "tasks": len(full),
            "pp": round(100 * numerator / len(full), 1),
        }
    return {
        "tasks": len(tasks),
        "runs": len(rows),
        "certified": n_certified / len(rows) if rows else None,
        "over_tools": over_tools,
        "refused": refused,
        "min_bound": min((b["numerator"] / b["tasks"] for b in bounds.values()), default=None),
        "forced_by_arm": dict(forced_by_arm),
        "by_arm": by_arm,
        "bounds": bounds,
    }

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

``tool_invocations`` means SUCCESSFUL tool calls, matching pydantic-ai's
``tool_calls_limit``: the distinct call ids answered by a ``tool-return`` part (see
``_read_trace`` for when that count is exact). A results row's ``tool_calls`` lists
every call the model REQUESTED, including calls the harness refused at the cap, so
it is recorded only as ``requested_tool_calls``.

Security: results lines and traces can carry arbitrary text (prompts, tool arguments,
answers). This module reads WHITELISTED fields by name, counts ``part_kind`` values,
and never copies a message, a tool argument or a results line into a record, an issue,
a derivation or a note. The provenance fields it copies are held to controlled
vocabularies (module constants beside ``RUNS``): ``provider_tag`` to
``PROVIDER_TAGS`` (the four in the tested runs), ``quantization`` to
``QUANTIZATIONS`` and ``reasoning_effort`` to ``REASONING_EFFORTS``. A value outside
its vocabulary is recorded as ``unlisted:<first 12 hex digits of its SHA-256>`` with
one note per field, so distinct values stay distinct and none is reproduced.
Identity fields (``task_id``, ``arm``, the model) are copied verbatim, because
identity must round-trip.
"""

from __future__ import annotations

import gzip
import json
import re
import zlib
from collections import Counter, defaultdict
from pathlib import Path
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
from evaluation.spend_certification.adapters._fields import FieldCheck

if TYPE_CHECKING:
    from collections.abc import Mapping

DABSTEP_ADAPTER = ("dabstep", "1")

# The four-arm runs the pilot's headline table is built from; this is the tested
# population (same mapping as dabstep_pilot.RUNS).
RUNS: dict[str, str] = {
    "glm-5.3-flash": "glm-full.jsonl",
    "deepseek-v4-flash": "dsflash-full.jsonl",
    "gpt-5.6-sol": "sol-full.jsonl",
    "claude-sonnet-5": "sonnet5-full.jsonl",
}
# Controlled vocabularies for the provenance the adapter copies (see the module
# docstring). A value outside one is recorded as ``unlisted:<sha256[:12]>``.
PROVIDER_TAGS: frozenset[str] = frozenset(
    {"baidu/fp8", "bedrock-eu/eu.anthropic.claude-sonnet-5", "openai", "z-ai"}
)  # the four in the tested runs
QUANTIZATIONS: frozenset[str] = frozenset(
    {"fp4", "fp6", "fp8", "fp16", "bf16", "fp32", "int4", "int8", "unknown"}
)
REASONING_EFFORTS: frozenset[str] = frozenset(
    {"none", "minimal", "low", "medium", "high", "xhigh", "max"}
)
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
_VOCABULARIES: dict[str, frozenset[str]] = {
    "provider_tag": PROVIDER_TAGS,
    "quantization": QUANTIZATIONS,
    "reasoning_effort": REASONING_EFFORTS,
}
_TOOL_RETURN = "tool-return"
_RETRY_PROMPT = "retry-prompt"
_TOOL_CALL = "tool-call"
_ANSWERS = (_TOOL_RETURN, _RETRY_PROMPT)
_REQUEST = "request"  # pydantic-ai ModelRequest: carries tool returns and retries
_RESPONSE = "response"  # pydantic-ai ModelResponse: carries tool calls


class _TraceError(Exception):
    """A trace that cannot give an executed count (never carries trace content)."""


def _read_trace(path: Path, *, cap: int) -> tuple[int, bool]:
    """(executed count, floor). Raises ``_TraceError`` with a content-free reason.

    ``tool_invocations`` counts SUCCESSFUL tool calls, as the grant does:
    pydantic-ai's ``_usage_attribution.record_tool_call`` counts "one successful
    tool call", and ``tool_calls_limit`` counts successful calls only. A call
    answered by a tool ``retry-prompt`` (a ``ModelRetry`` or an argument-
    validation failure) is answered but not counted. A ``retry-prompt`` with no
    ``tool_name`` is an OUTPUT-validation retry, which answers no tool call: it
    is ignored entirely.

    Calls and answers are matched by ``tool_call_id`` across the WHOLE trace. The
    count is the number of distinct call ids with a ``tool-return``. It is exact
    only when:

    - every call and every answer (``tool-return`` or tool ``retry-prompt``)
      carries a non-empty string id, no call id repeats, every answer id belongs
      to a call, and every call is answered at most once, by one part;
    - every call sits in a message of ``kind`` ``"response"`` and every answer
      in a ``"request"`` message AFTER its call's message;
    - every call is answered, with one exception: the batch that provably
      tripped the cap. Unanswered calls are allowed when they ALL sit in the
      LAST message, that message is a ``"response"`` holding no answer, and
      ``count + len(batch) > cap`` (``cap`` is the run's derived
      ``tool_invocations`` limit). pydantic-ai's ``_tool_execution`` checks
      ``tool_calls_limit`` against the PROJECTED usage before executing a batch,
      so only a batch that would exceed the cap is proven never to have run; the
      harness's ``dce/agent.py`` ``_trim_dangling_tool_calls`` says "A cap trips
      mid-turn, so the captured transcript usually ends with a ModelResponse
      carrying ToolCallParts that never ran". A final batch within the cap may
      have been stopped by a token or request guard instead, after running.

    Anything else leaves executions unaccounted for, so the count is a floor.
    """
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
    if not messages:
        raise _TraceError("trace has no messages")
    calls: Counter[str] = Counter()
    call_at: dict[str, int] = {}  # call id -> index of its (first) message
    answers: Counter[str] = Counter()  # tool-return and tool retry-prompt parts by id
    answered_at: list[tuple[str, int]] = []
    returned: set[str] = set()  # ids answered by a tool-return: successful calls
    sound = True  # no part without an id, none in the wrong kind of message
    last_index = len(messages) - 1
    last_calls: set[str] = set()  # call ids in the last message
    last_answers = False  # whether the last message holds an answer part
    last_kind: object = None
    for index, msg in enumerate(messages):
        parts = msg.get("parts") if isinstance(msg, dict) else None
        if not isinstance(parts, list):
            raise _TraceError("trace has a message without a parts list")
        assert isinstance(msg, dict)
        kind = msg.get("kind")
        last = index == last_index
        if last:
            last_kind = kind
        for part in parts:
            part_kind = part.get("part_kind") if isinstance(part, dict) else None
            if not isinstance(part_kind, str):
                raise _TraceError("trace has a part without a string part_kind")
            if part_kind != _TOOL_CALL and part_kind not in _ANSWERS:
                continue
            assert isinstance(part, dict)
            if part_kind == _RETRY_PROMPT and part.get("tool_name") is None:
                continue  # an output-validation retry: no tool call is answered
            call_id = part.get("tool_call_id")
            if part_kind == _TOOL_CALL:
                sound = sound and kind == _RESPONSE
                if not isinstance(call_id, str) or not call_id:
                    sound = False
                    continue
                calls[call_id] += 1
                call_at.setdefault(call_id, index)
                if last:
                    last_calls.add(call_id)
                continue
            sound = sound and kind == _REQUEST
            if last:
                last_answers = True
            if not isinstance(call_id, str) or not call_id:
                sound = False
                continue
            answers[call_id] += 1
            answered_at.append((call_id, index))
            if part_kind == _TOOL_RETURN:
                returned.add(call_id)
    executed = len(set(calls) & returned)
    unanswered = set(calls) - set(answers)
    cap_tripped = (
        unanswered <= last_calls
        and not last_answers
        and last_kind == _RESPONSE
        and executed + len(unanswered) > cap
    )
    exact = (
        sound
        and all(n == 1 for n in calls.values())
        and all(n == 1 for n in answers.values())
        and set(answers) <= set(calls)
        and all(index > call_at[i] for i, index in answered_at if i in call_at)
        and (not unanswered or cap_tripped)
    )
    return executed, not exact


_SLUG = re.compile(r"[^A-Za-z0-9._-]+")


def _slug(value: object) -> str:
    """Restated from the harness, ``dce/trace.py`` lines 60-65 (``_slug``); not imported."""
    return _SLUG.sub("-", str(value)).strip("-") or "unknown"


_TRACE_SUFFIX = ".json.gz"


def _check_trace_identity(
    trace_path: str, fname: str, task: str, arm: str, model_id: object, where: str
) -> None:
    """Fatal unless the path is exactly ``<results stem>/<task>__<arm>__<model>.json.gz``.

    The harness builds it in ``dce/trace.py`` lines 97-100 (``trace_name``) and
    ``dce/runner.py`` ``default_trace_dir`` (``traces/<results stem>``), stamping the path
    relative to ``traces/``. Task, arm and model are slugged as the harness slugs them.
    A row recording no model checks task, arm and stem only.
    """
    parts = trace_path.split("/")
    prefix = f"{_slug(task)}__{_slug(arm)}__"
    ok = len(parts) == 2 and parts[0] == Path(fname).stem and parts[1].endswith(_TRACE_SUFFIX)
    if ok:
        stem = parts[1][: -len(_TRACE_SUFFIX)]
        if isinstance(model_id, str) and model_id:
            ok = parts[1] == f"{prefix}{_slug(model_id)}{_TRACE_SUFFIX}"
        else:
            ok = stem.startswith(prefix) and len(stem) > len(prefix)
    if not ok:
        raise IngestionError(
            f"{where}: trace path is not <results stem>/<task>__<arm>__<model>.json.gz "
            "for this run's task, arm, model and results file"
        )


def _tool_cap() -> int:
    """The run's derived ``tool_invocations`` limit: the value ``_grant`` applies."""
    return MAX_TOOL_CALLS


def _grant(token_cap: int, request_limit: int) -> Grant:
    return Grant(
        limits={
            "tokens": Limit(bound=Bound.FINITE, value=token_cap),
            "cost_usd": Limit(bound=Bound.UNBOUNDED),
            "tool_invocations": Limit(bound=Bound.FINITE, value=_tool_cap()),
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


def _slot(resolved: Path) -> str:
    """The file a resolved trace path names, case-folded (see the claimant grouping)."""
    return str(resolved).casefold()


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

    # Claims are grouped by RESOLVED trace path, not by raw task id: the harness
    # slugs task, arm and model into the file name, so distinct tasks (``a/b``
    # and ``a-b``) can name one file, and the later run overwrites the earlier.
    # The key is case-folded: on a case-insensitive filesystem (macOS) ``T1`` and
    # ``t1`` are one file too. On a case-sensitive one this flags a pair that did
    # not collide, which costs a verdict, never a false certificate.
    claimants: dict[str, set[tuple[str, str, str]]] = defaultdict(set)
    last_by_trace: dict[tuple[str, str, str, str], int] = {}
    for idx, (model, _f, _n, row, task, arm) in enumerate(parsed):
        tp = row.get("trace_path")
        if isinstance(tp, str) and tp:
            slot = _slot((traces_dir / tp).resolve())
            claimants[slot].add((model, task, arm))
            last_by_trace[(model, task, arm, slot)] = idx

    check = FieldCheck()
    attempts: Counter[tuple[str, str, str]] = Counter()
    records: list[RunRecord] = []
    n_floor = n_trace_issues = n_shared = n_collided = 0
    for idx, (model, fname, lineno, r, task, arm) in enumerate(parsed):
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
            _check_trace_identity(trace_path, fname, task, arm, r.get("model"), where)
            full = (traces_dir / trace_path).resolve()
            if not full.is_relative_to(traces_dir):
                raise IngestionError(f"{where}: trace path leaves the traces directory")
            slot = _slot(full)
            if len(claimants[slot]) > 1:
                n_collided += 1
                problem = (
                    "trace path is also claimed by a different run (another task, arm or "
                    "model resolves to the same file), so it may hold that run's trace"
                )
            elif last_by_trace[(model, task, arm, slot)] != idx:
                n_shared += 1
                problem = "trace is shared with a later attempt of the same run and was overwritten"
            else:
                try:
                    executed, floor = _read_trace(full, cap=_tool_cap())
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
            name: check.listed(str(r[name]), _VOCABULARIES[name], name)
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

    notes += check.notes("run")
    notes.append(
        "executed tool calls are the tool-return parts of each run's trace; the results row's "
        "tool_calls list is recorded as requested_tool_calls only"
    )
    if any(
        not isinstance(r.get("model"), str) or not r["model"] for _m, _f, _n, r, _t, _a in parsed
    ):
        notes.append(
            "a results row's model is not recorded: its trace path is checked for "
            "results stem, task and arm only"
        )
    if n_collided:
        notes.append(
            f"{n_collided} run(s) resolve to a trace path that a different run (another task, "
            "arm or model) also resolves to; the later write overwrote the file, so the "
            "executed count of every claimant is unverifiable"
        )
    if n_shared:
        notes.append(
            f"{n_shared} attempt(s) share a trace file with a later attempt of the same "
            "(model, task, arm), which overwrote it: only the last attempt's executed count is "
            "verifiable"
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
        out[model] = _model_summary(rows, certify, PilotGrant, model=model)
    return out


def _model_summary(
    rows: Mapping[tuple[str, str], RunRecord], certify: Any, pilot_grant: Any, *, model: str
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
    gaps = sorted(t for t in tasks if not all((t, a) in rows for a in ARMS))
    if gaps and model not in _COMPLETE_CASE_MODELS:
        raise ValueError(
            f"{model}: {len(gaps)} task(s) lack a run for every arm; the pilot's "
            "model_report pivots over all arms, so its bounds are undefined here"
        )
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

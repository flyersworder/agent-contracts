"""The DABStep adapter, on synthetic results JSONL and gzipped traces.

Nothing here reads real run data: ``Fixture`` builds ``results/<file>.jsonl`` and
``traces/<name>.json.gz`` in ``tmp_path`` (the layout ``dabstep_pilot.load_run``
expects, traces beside ``results``).

Never run the opt-in test with -l/--showlocals. It deliberately binds no loaded
rows, messages or tool arguments to locals beyond the ingestion result, and it
never prints a trace or a tool argument, only counts and ratios.
"""

from __future__ import annotations

import gzip
import json
import os
import re
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from agent_contracts.certification import (
    Bound,
    CertificationConfig,
    IngestionError,
    IngestionResult,
    StopStatus,
    certify_runs,
    compare_arms,
)
from evaluation.spend_certification import dabstep_pilot
from evaluation.spend_certification.adapters import dabstep

MODEL = "glm-5.3-flash"
FNAME = "glm-full.jsonl"
DS_MODEL = "deepseek-v4-flash"
DS_FNAME = "dsflash-full.jsonl"
ARMS = dabstep_pilot.ARMS
CFG = CertificationConfig(attempt="last", missing="exclude")


MODEL_IDS = {FNAME: "z-ai/glm-5.3-flash", DS_FNAME: "deepseek/deepseek-v4-flash"}


def slug(value: str) -> str:
    """dce/trace.py `_slug` (lines 60-65), restated for the fixtures."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(value)).strip("-") or "unknown"


def trace_file(fname: str, task: str, arm: str, model_id: str) -> str:
    return f"{Path(fname).stem}/{slug(task)}__{slug(arm)}__{slug(model_id)}.json.gz"


def call(i: object) -> dict[str, Any]:
    return {"part_kind": "tool-call", "tool_call_id": f"call-{i}"}


def ret(i: object) -> dict[str, Any]:
    return {"part_kind": "tool-return", "tool_call_id": f"call-{i}"}


def retry(i: object) -> dict[str, Any]:
    """A tool retry: pydantic-ai names the tool it answers."""
    return {"part_kind": "retry-prompt", "tool_call_id": f"call-{i}", "tool_name": "run_query"}


def output_retry(i: object) -> dict[str, Any]:
    """An OUTPUT-validation retry: it carries an id but no tool name."""
    return {"part_kind": "retry-prompt", "tool_call_id": f"out-{i}", "tool_name": None}


def resp(*parts: dict[str, Any]) -> dict[str, Any]:
    return {"kind": "response", "parts": list(parts)}


def req(*parts: dict[str, Any]) -> dict[str, Any]:
    return {"kind": "request", "parts": list(parts)}


def trace_messages(returns: int, *, trailing_request: bool = False) -> list[dict[str, Any]]:
    """A pydantic-ai-shaped trace: every call and return carries its ``tool_call_id``,
    calls sit in ``response`` messages and returns in ``request`` messages."""
    msgs: list[dict[str, Any]] = [req({"part_kind": "user-prompt"})]
    for i in range(returns):
        msgs.append(resp(call(i)))
        msgs.append(req(ret(i)))
    msgs.append(resp({"part_kind": "text"}))
    if trailing_request:
        msgs.append(resp(call("trailing")))
    return msgs


class Fixture:
    def __init__(self, root: Path) -> None:
        self.results = root / "results"
        self.traces = root / "traces"
        self.results.mkdir()
        self.traces.mkdir()
        self.lines: dict[str, list[str]] = {}

    def trace(self, name: str, payload: Any) -> None:
        (self.traces / name).parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(self.traces / name, "wt") as fh:
            json.dump(payload, fh)

    def row(
        self,
        task: str,
        arm: str,
        *,
        fname: str = FNAME,
        returns: int | None = 5,
        requested: int | None = None,
        trace_payload: Any = None,
        write_trace: bool = True,
        trace_name: str | None = None,
        **over: Any,
    ) -> dict[str, Any]:
        model_id = over.get("model", MODEL_IDS.get(fname, MODEL_IDS[FNAME]))
        name = trace_name or trace_file(fname, task, arm, model_id)
        n_req = returns if requested is None else requested
        row: dict[str, Any] = {
            "task_id": task,
            "arm": arm,
            "model": model_id,
            "input_tokens": 1000,
            "output_tokens": 200,
            "turns": 6,
            "tool_calls": [{"tool_name": "x"} for _ in range(n_req or 0)],
            "trace_path": name,
            "verdict": "correct",
            "forced_answer": False,
            "token_cap": 3_294_000,
            "request_limit": 50,
            "provider_tag": "openai",
            "quantization": "fp8",
            "reasoning_effort": "high",
        }
        row.update(over)
        if write_trace:
            if trace_payload is None:
                trace_payload = trace_messages(returns or 0)
            self.trace(name, trace_payload)
        self.lines.setdefault(fname, []).append(json.dumps(row))
        return row

    def raw_line(self, text: str, fname: str = FNAME) -> None:
        self.lines.setdefault(fname, []).append(text)

    def flush(self) -> None:
        for fname, lines in self.lines.items():
            (self.results / fname).write_text("\n".join(lines) + "\n")

    def load(self, **kw: Any) -> IngestionResult:
        self.flush()
        runs = kw.pop("runs", {MODEL: FNAME})
        return dabstep.load(self.results, runs, **kw)


@pytest.fixture
def fx(tmp_path: Path) -> Fixture:
    return Fixture(tmp_path)


def only(data: IngestionResult) -> Any:
    assert len(data.records) == 1
    return data.records[0]


# ---------------------------------------------------------------- constants


def test_constants_match_the_pilot() -> None:
    assert dabstep.RUNS == dabstep_pilot.RUNS
    assert dabstep.MAX_TOOL_CALLS == dabstep_pilot.MAX_TOOL_CALLS == 40


# ---------------------------------------------------------------- mapping


def test_mapping_of_one_row(fx: Fixture) -> None:
    fx.row("t1", "contract")
    rec = only(fx.load())
    assert (rec.comparison, rec.arm, rec.task_id, rec.repeat, rec.attempt) == (
        MODEL,
        "contract",
        "t1",
        "1",
        1,
    )
    lim = rec.grant.limits
    assert (lim["tokens"].bound, lim["tokens"].value) == (Bound.FINITE, 3_294_000)
    assert (lim["tool_invocations"].bound, lim["tool_invocations"].value) == (Bound.FINITE, 40)
    assert (lim["iterations"].bound, lim["iterations"].value) == (Bound.FINITE, 50)
    assert lim["cost_usd"].bound is Bound.UNBOUNDED
    assert lim["time_s"].bound is Bound.NOT_APPLICABLE
    inputs = rec.grant.derivation.inputs
    assert dict(inputs) == {"token_cap": 3_294_000, "request_limit": 50, "max_tool_calls": 40}
    c = rec.consumption
    assert (c.tokens, c.iterations, c.tool_invocations, c.requested_tool_calls) == (
        1200,
        6,
        5,
        5,
    )
    assert c.lower_bound == frozenset()
    assert rec.score == 1.0
    assert rec.stop_status is StopStatus.OBSERVED and rec.stops == ()
    assert dict(rec.provenance) == {
        "provider_tag": "openai",
        "quantization": "fp8",
        "reasoning_effort": "high",
    }


def test_scores(fx: Fixture) -> None:
    fx.row("t1", "contract", verdict="correct")
    fx.row("t2", "contract", verdict="incorrect")
    fx.row("t3", "contract", verdict="error")
    scores = {r.task_id: r.score for r in fx.load().records}
    assert scores == {"t1": 1.0, "t2": 0.0, "t3": None}


def test_retried_pair_is_two_attempts(fx: Fixture) -> None:
    fx.row("t1", "contract", verdict="error")
    fx.row("t1", "contract", verdict="correct")
    fx.row("t1", "schema_only")
    data = fx.load()
    attempts = sorted((r.arm, r.attempt, r.score) for r in data.records)
    assert attempts == [("contract", 1, None), ("contract", 2, 1.0), ("schema_only", 1, 1.0)]
    last = certify_runs(data, CFG)
    assert {k.attempt for k in last.selected if k.arm == "contract"} == {2}


def test_integral_float_tokens_accepted_fractional_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract", input_tokens=1000.0, output_tokens=200.0)
    assert only(fx.load()).consumption.tokens == 1200


def test_fractional_tokens_are_fatal(tmp_path: Path) -> None:
    f = Fixture(tmp_path)
    f.row("t1", "contract", input_tokens=12.5)
    with pytest.raises(IngestionError, match="input_tokens"):
        f.load()


def test_missing_token_component_is_not_a_partial_sum(fx: Fixture) -> None:
    row = fx.row("t1", "contract")
    del row["output_tokens"]
    fx.lines[FNAME][-1] = json.dumps(row)
    assert only(fx.load()).consumption.tokens is None


def test_missing_grant_field_is_fatal(tmp_path: Path) -> None:
    f = Fixture(tmp_path)
    row = f.row("t1", "contract")
    del row["token_cap"]
    f.lines[FNAME][-1] = json.dumps(row)
    with pytest.raises(IngestionError, match="token_cap"):
        f.load()


# ---------------------------------------------------------------- executed vs requested


def test_requested_205_executed_16_is_certified_with_r6_info(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=16, requested=205)
    data = fx.load()
    rec = only(data)
    assert rec.consumption.tool_invocations == 16
    assert rec.consumption.requested_tool_calls == 205
    cert = certify_runs(data, CFG).certificates[0]
    assert cert.verdict.value == "certified"
    r6 = [f for f in cert.findings if f.check == "R6"]
    assert len(r6) == 1 and r6[0].severity == "info"


def test_executed_over_the_cap_is_a_violation(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=45)
    cert = certify_runs(fx.load(), CFG).certificates[0]
    assert cert.verdict.value == "violated"


# ---------------------------------------------------------------- forced answers


def test_forced_with_40_exact_returns_is_a_tool_stop(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=40, forced_answer=True)
    rec = only(fx.load())
    assert [(s.dimension, s.phase, s.source_event) for s in rec.stops] == [
        ("tool_invocations", "agent", "forced_answer")
    ]


def test_forced_with_12_returns_is_an_unknown_stop(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=12, forced_answer=True)
    rec = only(fx.load())
    assert [(s.dimension, s.phase, s.source_event) for s in rec.stops] == [
        ("unknown", "agent", "forced_answer")
    ]


def test_forced_with_40_returns_and_a_cap_tripped_batch_is_a_tool_stop(fx: Fixture) -> None:
    """Wave 3 item 3 amendment: the final unanswered batch never ran (the cap tripped)."""
    fx.row(
        "t1",
        "contract",
        returns=40,
        forced_answer=True,
        trace_payload=trace_messages(40, trailing_request=True),
    )
    data = fx.load()
    rec = only(data)
    assert rec.consumption.tool_invocations == 40
    assert "tool_invocations" not in rec.consumption.lower_bound
    stops = [(s.dimension, s.source_event) for s in rec.stops]
    assert stops == [("tool_invocations", "forced_answer")]


def test_forced_with_40_returns_and_a_mid_trace_unanswered_call_is_unknown(fx: Fixture) -> None:
    msgs = trace_messages(40)
    msgs.insert(-1, resp(call(40)))
    fx.row("t1", "contract", returns=40, forced_answer=True, trace_payload=msgs)
    data = fx.load()
    rec = only(data)
    assert "tool_invocations" in rec.consumption.lower_bound
    assert [(s.dimension, s.source_event) for s in rec.stops] == [("unknown", "forced_answer")]
    cert = certify_runs(data, CFG).certificates[0]
    assert cert.verdict.value != "certified"


def test_not_forced_has_no_stops(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=40, forced_answer=False)
    assert only(fx.load()).stops == ()


# ---------------------------------------------------------------- trace validation


def trace_issue_dims(data: IngestionResult) -> list[frozenset[str]]:
    return [i.dimensions for i in data.issues if i.key is not None]


def test_trailing_request_below_the_cap_is_a_lower_bound(fx: Fixture) -> None:
    """Wave 4 item 1 (CX4-3): 7 returns + 1 unanswered call cannot have tripped 40."""
    fx.row("t1", "contract", returns=7, trace_payload=trace_messages(7, trailing_request=True))
    data = fx.load()
    c = only(data).consumption
    assert c.tool_invocations == 7 and c.lower_bound == frozenset({"tool_invocations"})
    assert data.issues == ()


def _executed(fx: Fixture, payload: Any) -> tuple[int | None, bool]:
    fx.row("t1", "contract", trace_payload=payload)
    c = only(fx.load()).consumption
    return c.tool_invocations, "tool_invocations" in c.lower_bound


def test_unmatched_call_mid_trace_is_a_floor(fx: Fixture) -> None:
    """Fix wave 3 item 3 (CX3-3): 40 returns, a later unanswered call, a final text."""
    msgs = trace_messages(40)
    msgs.insert(-1, resp(call(40)))
    assert _executed(fx, msgs) == (40, True)


def test_unmatched_call_in_a_final_answered_message_is_a_floor(fx: Fixture) -> None:
    """CX3-3's second shape: the final message holds a return AND an unmatched call."""
    msgs = trace_messages(39)[:-1]  # drop the final text
    msgs.append(resp(call(39)))
    msgs.append({"kind": "request", "parts": [ret(39), call(40)]})
    assert _executed(fx, msgs) == (40, True)


def test_call_without_an_id_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(3)
    msgs.insert(-1, resp({"part_kind": "tool-call"}))
    assert _executed(fx, msgs) == (3, True)


def test_duplicate_return_ids_count_once_as_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(3)
    msgs.insert(-1, req(ret(2)))
    assert _executed(fx, msgs) == (3, True)


def test_returns_without_a_matching_call_are_a_floor(fx: Fixture) -> None:
    orphan = trace_messages(3)
    orphan.insert(-1, req(ret("nobody")))
    assert _executed(fx, orphan) == (3, True)


def test_return_without_an_id_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(2)
    msgs.insert(-1, req({"part_kind": "tool-return"}))
    assert _executed(fx, msgs) == (2, True)


def test_every_call_answered_by_id_is_exact(fx: Fixture) -> None:
    msgs = trace_messages(0)[:-1]
    msgs.append(resp(call(0), call(1)))  # parallel calls in one response
    msgs.append(req(ret(1), ret(0)))
    msgs.append(resp({"part_kind": "text"}))
    assert _executed(fx, msgs) == (2, False)


def test_retry_prompt_answers_a_call_without_counting_it(fx: Fixture) -> None:
    """Amendment: a retry-prompt is an answer, not a successful (counted) tool call."""
    msgs = trace_messages(0)[:-1]
    msgs += [resp(call(0)), req(ret(0))]
    msgs += [resp(call(1)), req(retry(1))]
    msgs += [resp(call(2), call(3)), req(retry(3), ret(2))]
    msgs.append(resp({"part_kind": "text"}))
    assert _executed(fx, msgs) == (2, False)


# Wave 4 item 1 (CX4-3): a final unanswered batch is exact only when it provably
# tripped the cap, returns + len(batch) > 40 (pydantic-ai checks projected usage
# before the batch runs).


def _final_batch(returns: int, batch: int) -> list[dict[str, Any]]:
    msgs = trace_messages(returns)[:-1]  # the run ends on the model response
    msgs.append(resp({"part_kind": "text"}, *(call(f"b{i}") for i in range(batch))))
    return msgs


def test_final_batch_far_below_the_cap_is_a_floor(fx: Fixture) -> None:
    """Codex's shape: 3 returns + 2 unanswered calls against a cap of 40."""
    assert _executed(fx, _final_batch(3, 2)) == (3, True)


def test_final_batch_crossing_the_cap_is_exact(fx: Fixture) -> None:
    assert _executed(fx, _final_batch(39, 2)) == (39, False)


def test_final_batch_after_40_returns_is_exact(fx: Fixture) -> None:
    assert _executed(fx, _final_batch(40, 1)) == (40, False)


def test_final_batch_reaching_but_not_crossing_the_cap_is_a_floor(fx: Fixture) -> None:
    """38 + 2 = 40 is not greater than 40: the batch was allowed to run."""
    assert _executed(fx, _final_batch(38, 2)) == (38, True)


def test_cap_tripped_batch_after_a_retry_is_exact(fx: Fixture) -> None:
    msgs = trace_messages(39)[:-1]
    msgs += [resp(call("r")), req(retry("r")), resp(call("b0"), call("b1"))]
    assert _executed(fx, msgs) == (39, False)


def test_retried_calls_do_not_count_toward_crossing_the_cap(fx: Fixture) -> None:
    """39 successful returns + 1 unanswered = 40, not > 40, however many retries."""
    msgs = trace_messages(39)[:-1]
    msgs += [resp(call("r")), req(retry("r")), resp(call("b0"))]
    assert _executed(fx, msgs) == (39, True)


def test_final_batch_with_a_retry_answer_and_an_unanswered_call_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(40)[:-1]
    msgs += [resp(call(40)), {"kind": "request", "parts": [retry(40), call(41)]}]
    assert _executed(fx, msgs) == (40, True)


def test_unanswered_calls_split_across_messages_are_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(40)[:-1]
    msgs += [resp(call(40)), resp(call(41))]
    assert _executed(fx, msgs) == (40, True)


def test_retry_prompt_without_an_id_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(2)
    msgs.insert(-1, req({"part_kind": "retry-prompt", "tool_name": "run_query"}))
    assert _executed(fx, msgs) == (2, True)


def test_orphan_retry_prompt_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(2)
    msgs.insert(-1, req(retry("nobody")))
    assert _executed(fx, msgs) == (2, True)


def test_call_answered_by_a_return_and_a_retry_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(2)
    msgs.insert(-1, req(retry(1)))
    assert _executed(fx, msgs) == (2, True)


def test_repeated_call_id_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(2)
    msgs.insert(-1, resp(call(1)))
    assert _executed(fx, msgs) == (2, True)


# Wave 4 item 9 (RR3-N6): message kind, order, and output-validation retries.


@pytest.mark.parametrize(
    "part",
    [
        output_retry(0),
        {"part_kind": "retry-prompt", "tool_call_id": "out-1"},  # tool_name missing
        {"part_kind": "retry-prompt", "tool_name": None},  # and no id either
    ],
)
def test_output_validation_retry_is_ignored(fx: Fixture, part: dict[str, Any]) -> None:
    """(a) A retry-prompt with no tool name answers no tool call: ignore it."""
    msgs = trace_messages(3)
    msgs.insert(-1, req(part))
    assert _executed(fx, msgs) == (3, False)


def test_call_outside_a_response_is_a_floor(fx: Fixture) -> None:
    """(b) A tool-call must sit in a response message."""
    msgs = trace_messages(1)[:-1]
    msgs += [req(call(1)), req(ret(1)), resp({"part_kind": "text"})]
    assert _executed(fx, msgs) == (2, True)


@pytest.mark.parametrize(("answer", "count"), [(ret(1), 2), (retry(1), 1)])
def test_answer_outside_a_request_is_a_floor(
    fx: Fixture, answer: dict[str, Any], count: int
) -> None:
    msgs = trace_messages(1)[:-1]
    msgs += [resp(call(1)), resp(answer), resp({"part_kind": "text"})]
    assert _executed(fx, msgs) == (count, True)


def test_message_without_a_kind_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(1)[:-1]
    msgs += [resp(call(1)), {"parts": [ret(1)]}, resp({"part_kind": "text"})]
    assert _executed(fx, msgs) == (2, True)


def test_answer_before_its_call_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(1)[:-1]
    msgs += [req(ret(1)), resp(call(1)), resp({"part_kind": "text"})]
    assert _executed(fx, msgs) == (2, True)


def test_answer_in_the_same_message_as_its_call_is_a_floor(fx: Fixture) -> None:
    msgs = trace_messages(1)[:-1]
    msgs += [resp(call(1), ret(1)), resp({"part_kind": "text"})]
    assert _executed(fx, msgs) == (2, True)


def test_cap_tripped_batch_must_be_a_response(fx: Fixture) -> None:
    """(c) A final unanswered batch in a request message is not the cap-tripped batch."""
    msgs = trace_messages(40)[:-1]
    msgs.append(req(call("b0")))
    assert _executed(fx, msgs) == (40, True)


def test_empty_trace_list_is_a_per_run_issue(fx: Fixture) -> None:
    # a run that made a model request cannot have zero messages
    fx.row("t1", "contract", returns=0, trace_payload=[])
    data = fx.load()
    assert only(data).consumption.tool_invocations is None
    assert trace_issue_dims(data) == [frozenset({"tool_invocations"})]


def test_messages_without_a_tool_return_are_an_exact_zero(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=0)
    c = only(fx.load()).consumption
    assert c.tool_invocations == 0 and c.lower_bound == frozenset()


def test_missing_trace_is_a_per_run_issue(fx: Fixture) -> None:
    fx.row("t1", "contract", write_trace=False)
    data = fx.load()
    assert only(data).consumption.tool_invocations is None
    assert trace_issue_dims(data) == [frozenset({"tool_invocations"})]
    assert data.issues[0].key == only(data).key
    cert = certify_runs(data, CFG).certificates[0]
    assert cert.verdict.value == "unverifiable"


def test_corrupt_gzip_and_invalid_json_are_per_run_issues(fx: Fixture) -> None:
    fx.row("t1", "contract", write_trace=False)
    bad = fx.traces / trace_file(FNAME, "t1", "contract", MODEL_IDS[FNAME])
    bad.parent.mkdir(parents=True)
    bad.write_bytes(b"this is not gzip")
    fx.row("t2", "contract", write_trace=False)
    with gzip.open(fx.traces / trace_file(FNAME, "t2", "contract", MODEL_IDS[FNAME]), "wt") as fh:
        fh.write("{not json")
    data = fx.load()
    assert all(r.consumption.tool_invocations is None for r in data.records)
    assert trace_issue_dims(data) == [frozenset({"tool_invocations"})] * 2
    assert len({i.key for i in data.issues}) == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"parts": []},
        ["not a message"],
        [{"parts": [{"no_kind": 1}]}],
        [{"parts": [{"part_kind": 7}]}],
        [{"parts": "nope"}],
        [{"no_parts": []}],
    ],
)
def test_wrong_schema_trace_is_never_counted_as_zero(fx: Fixture, payload: Any) -> None:
    fx.row("t1", "contract", trace_payload=payload)
    data = fx.load()
    assert only(data).consumption.tool_invocations is None
    assert trace_issue_dims(data) == [frozenset({"tool_invocations"})]


def test_mismatched_trace_arm_is_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract", trace_name=trace_file(FNAME, "t1", "schema_only", MODEL_IDS[FNAME]))
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_mismatched_trace_task_is_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract")
    fx.row("t2", "contract", trace_name=trace_file(FNAME, "t1", "contract", MODEL_IDS[FNAME]))
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_task_digit_in_the_model_slug_does_not_satisfy_the_task(fx: Fixture) -> None:
    # "3" appears in the slug "z-ai-glm-5.3-flash", but the trace is task 5's
    fx.row("3", "contract", trace_name=trace_file(FNAME, "5", "contract", MODEL_IDS[FNAME]))
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_trace_naming_a_task_absent_from_the_file_is_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract", trace_name=trace_file(FNAME, "t99", "contract", MODEL_IDS[FNAME]))
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_trace_of_another_model_is_fatal(fx: Fixture) -> None:
    other = trace_file(FNAME, "t1", "contract", "deepseek/deepseek-v4-flash")
    fx.row("t1", "contract", trace_name=other)
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_trace_under_another_results_stem_is_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract", trace_name=trace_file(DS_FNAME, "t1", "contract", MODEL_IDS[FNAME]))
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


@pytest.mark.parametrize(
    "name",
    [
        "t1__contract__z-ai-glm-5.3-flash.json.gz",  # no stem directory
        "glm-full/sub/t1__contract__z-ai-glm-5.3-flash.json.gz",  # too deep
        "glm-full/t1__contract__z-ai-glm-5.3-flash.json",  # wrong suffix
    ],
)
def test_trace_path_shape_is_exact(fx: Fixture, name: str) -> None:
    fx.row("t1", "contract", trace_name=name, write_trace=False)
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_row_without_a_model_field_checks_task_arm_and_stem_and_says_so(fx: Fixture) -> None:
    row = fx.row("t1", "contract", trace_name="glm-full/t1__contract__anything.json.gz")
    del row["model"]
    fx.lines[FNAME][-1] = json.dumps(row)
    fx.trace("glm-full/t1__contract__anything.json.gz", trace_messages(2))
    data = fx.load()
    assert only(data).consumption.tool_invocations == 2
    assert any("model" in n and "not recorded" in n for n in data.notes)
    row["trace_path"] = "glm-full/t2__contract__anything.json.gz"
    fx.lines[FNAME][-1] = json.dumps(row)
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_trace_path_may_not_escape_the_traces_directory(fx: Fixture) -> None:
    fx.row("t1", "contract", write_trace=False, trace_name="../results/t1__contract.json.gz")
    with pytest.raises(IngestionError, match="trace"):
        fx.load()


def test_arm_prefix_is_not_a_mismatch(fx: Fixture) -> None:
    fx.row("t1", "contract_hollow")
    assert only(fx.load()).arm == "contract_hollow"


def test_retried_attempts_share_one_trace_only_the_last_is_verified(fx: Fixture) -> None:
    fx.row("t1", "contract", verdict="error", returns=3)
    fx.row("t1", "contract", returns=7)  # the retry overwrote the first attempt's trace
    data = fx.load()
    first, last = sorted(data.records, key=lambda r: r.attempt)
    assert first.consumption.tool_invocations is None
    assert last.consumption.tool_invocations == 7
    assert [i.key for i in data.issues if i.key is not None] == [first.key]
    assert data.issues[0].dimensions == frozenset({"tool_invocations"})
    assert any("share a trace" in n for n in data.notes)
    by_attempt = {
        c.record.attempt: c.verdict.value
        for c in certify_runs(
            data, CertificationConfig(attempt="first", missing="exclude")
        ).certificates
    }
    assert by_attempt[1] == "unverifiable" and by_attempt[2] == "certified"


def test_slug_collision_across_tasks_is_unverifiable_for_every_claimant(fx: Fixture) -> None:
    """Fix wave item 3: tasks ``a/b`` and ``a-b`` slug to one trace path.

    The second task's 10-call trace overwrites the first task's 41-call trace;
    neither run may be certified on the other's executed count.
    """
    fx.row("a/b", "contract", returns=41)
    fx.row("a-b", "contract", returns=10)  # same trace name: overwrites the 41-call trace
    data = fx.load()
    assert {r.task_id for r in data.records} == {"a/b", "a-b"}
    keyed = [i for i in data.issues if i.key is not None]
    assert sorted(i.key.task_id for i in keyed) == ["a-b", "a/b"]
    assert all(i.dimensions == frozenset({"tool_invocations"}) for i in keyed)
    assert all(r.consumption.tool_invocations is None for r in data.records)
    assert sum("different run" in n for n in data.notes) == 1
    verdicts = {c.record.task_id: c.verdict.value for c in certify_runs(data, CFG).certificates}
    assert verdicts == {"a/b": "unverifiable", "a-b": "unverifiable"}


def test_case_only_collision_is_unverifiable_for_every_claimant(fx: Fixture) -> None:
    """Fix wave 2 item 7 (RR-1): ``T1`` and ``t1`` share one file on macOS.

    Keyed on the case-folded resolved path, so both claimants are flagged on every
    platform, whether or not the filesystem folds case.
    """
    fx.row("T1", "contract", returns=41)
    fx.row("t1", "contract", returns=10)
    data = fx.load()
    keyed = [i for i in data.issues if i.key is not None]
    assert sorted(i.key.task_id for i in keyed) == ["T1", "t1"]
    assert all(r.consumption.tool_invocations is None for r in data.records)
    assert sum("different run" in n for n in data.notes) == 1


def test_slug_collision_and_retry_both_apply(fx: Fixture) -> None:
    fx.row("a/b", "contract", returns=3)
    fx.row("a/b", "contract", returns=3)  # a retry of the same identity
    fx.row("a-b", "contract", returns=3)
    data = fx.load()
    assert len([i for i in data.issues if i.key is not None]) == 3
    assert all(r.consumption.tool_invocations is None for r in data.records)


def test_forced_stop_on_a_shared_trace_is_unknown(fx: Fixture) -> None:
    fx.row("t1", "contract", returns=40, forced_answer=True)
    fx.row("t1", "contract", returns=40, forced_answer=True)
    first = min(fx.load().records, key=lambda r: r.attempt)
    assert [s.dimension for s in first.stops] == ["unknown"]


# ---------------------------------------------------------------- bad lines


def test_truncated_results_line_is_unattributable_and_counted(fx: Fixture) -> None:
    fx.row("t1", "contract")
    fx.raw_line('{"task_id": "t2", "arm": "contr')
    fx.raw_line("[1, 2]")
    data = fx.load()
    assert len(data.records) == 1
    assert data.source_counts["bad_lines"] == 2
    bad = [i for i in data.issues if i.key is None]
    assert len(bad) == 2 and all(i.source.startswith("dabstep:") for i in bad)
    assert certify_runs(data, CFG).coverage_complete is False


def test_bad_line_does_not_shift_attempt_numbers(fx: Fixture) -> None:
    fx.row("t1", "contract")
    fx.raw_line("garbage")
    fx.row("t1", "contract")
    assert sorted(r.attempt for r in fx.load().records) == [1, 2]


# ---------------------------------------------------------------- tested population


def test_untested_results_file_is_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract", fname="other.jsonl")
    with pytest.raises(IngestionError, match="tested"):
        fx.load(runs={MODEL: "other.jsonl"})


def test_untested_model_for_a_tested_file_is_fatal(fx: Fixture) -> None:
    fx.row("t1", "contract")
    with pytest.raises(IngestionError, match="tested"):
        fx.load(runs={"some-other-model": FNAME})


def test_untested_file_allowed_is_noted(fx: Fixture) -> None:
    fx.row("t1", "contract", fname="other.jsonl")
    data = fx.load(runs={MODEL: "other.jsonl"}, allow_untested=True)
    assert len(data.records) == 1
    assert any("outside the tested" in n for n in data.notes)


def test_missing_results_file_is_fatal(fx: Fixture) -> None:
    with pytest.raises(IngestionError, match="results file"):
        fx.load()


def test_whole_message_text_is_never_copied(fx: Fixture) -> None:
    marker = "SECRET-TRACE-TEXT-0xBEEF"
    fx.row(
        "t1",
        "contract",
        trace_payload=[{"parts": [{"part_kind": "tool-return", "content": marker}]}],
        tool_calls=[{"tool_name": "x", "args": {"q": marker}}],
    )
    data = fx.load()
    assert marker not in repr(data)
    fx.row("t2", "contract", trace_payload=[{"parts": [{"content": marker}]}])
    assert marker not in repr(fx.load())


# ---------------------------------------------------------------- legacy parity


def build_parity_fixture(root: Path) -> tuple[Fixture, IngestionResult]:
    f = Fixture(root)
    # deepseek is complete-cased by the pilot: t3 has an error in one arm
    for task in ("t1", "t2", "t3", "t4"):
        for i, arm in enumerate(ARMS):
            kw: dict[str, Any] = {"fname": DS_FNAME}
            if task == "t3" and arm == "schema_only":
                kw["verdict"] = "error"
            if task == "t2" and arm == "manual_prompt":
                kw.update(returns=40, forced_answer=True, verdict="incorrect")
            elif task == "t4" and arm == "contract_hollow":
                kw.update(returns=16, requested=205, verdict="incorrect")
            elif task == "t1" and arm == "schema_only":
                kw.update(returns=45, verdict="incorrect")  # over the tool cap
            elif task == "t4" and arm == "schema_only":
                kw.update(input_tokens=4_000_000)  # over the token cap
            else:
                kw.setdefault("returns", 3 + i)
            f.row(task, arm, **kw)
    # a retried pair: the pilot keeps the last row
    f.row("t1", "contract", fname=DS_FNAME, verdict="incorrect", returns=2)
    for task in ("t1", "t2"):
        for arm in ARMS:
            f.row(task, arm, fname=FNAME, returns=6, forced_answer=(arm == "manual_prompt"))
    f.flush()
    data = dabstep.load(f.results, {DS_MODEL: DS_FNAME, MODEL: FNAME})
    return f, data


def test_legacy_equals_the_pilot_on_the_same_rows(tmp_path: Path) -> None:
    f, data = build_parity_fixture(tmp_path)
    got = dabstep.legacy(data)
    assert set(got) == {DS_MODEL, MODEL}
    for model, fname in ((DS_MODEL, DS_FNAME), (MODEL, FNAME)):
        df = dabstep_pilot.load_run(f.results / fname)
        if model == DS_MODEL:
            df = dabstep_pilot.complete_case(df)
        df = dabstep_pilot.annotate(df)
        _, summary = dabstep_pilot.model_report(model, df)
        row = got[model]
        assert row["tasks"] == df["task_id"].nunique()
        assert row["runs"] == len(df)
        assert row["certified"] == pytest.approx(summary["certified"])
        assert row["over_tools"] == summary["over_tools"]
        assert row["refused"] == summary["refused"]
        assert row["min_bound"] == pytest.approx(summary["min_bound"])
        assert row["forced_by_arm"] == dict(summary["forced_by_arm"])
        for arm, cell in row["by_arm"].items():
            sub = df[df["arm"] == arm]
            assert cell["runs"] == len(sub)
            assert cell["certified"] == int(sub["certified"].sum())
            assert cell["correct"] == int(sub["correct"].sum())
    # the fixture really exercised the interesting cases
    assert got[DS_MODEL]["over_tools"] >= 1 and got[DS_MODEL]["certified"] < 1.0
    assert got[DS_MODEL]["tasks"] == 3  # t3 dropped by complete-case


def test_legacy_bound_is_exposed_as_integer_counts(tmp_path: Path) -> None:
    f, data = build_parity_fixture(tmp_path)
    row = dabstep.legacy(data)[DS_MODEL]
    df = dabstep_pilot.complete_case(dabstep_pilot.load_run(f.results / DS_FNAME))
    wide = df.pivot(index="task_id", columns="arm")
    n = len(wide)
    for arm in dabstep_pilot.COMPARATORS:
        acc = wide["correct"][arm]
        forced_wrong = int((wide["forced_answer"][arm].astype(bool) & ~acc.astype(bool)).sum())
        num = int(wide["correct"]["contract"].sum()) - int(acc.sum()) - forced_wrong
        b = row["bounds"][arm]
        assert (b["numerator"], b["tasks"]) == (num, n)
        assert b["pp"] == round(100 * num / n, 1)


def test_legacy_refuses_a_model_with_a_task_missing_an_arm(fx: Fixture) -> None:
    # the pilot's model_report pivots over every arm, so a gap changes its denominators
    for arm in ARMS:
        fx.row("t1", arm)
    fx.row("t2", "contract")
    with pytest.raises(ValueError, match="every arm"):
        dabstep.legacy(fx.load())


def test_legacy_refuses_unverifiable_executions(fx: Fixture) -> None:
    fx.row("t1", "contract", write_trace=False)
    with pytest.raises(ValueError, match="tool_invocations"):
        dabstep.legacy(fx.load())


# ---------------------------------------------------------------- opt-in, real data


@pytest.mark.skipif(
    not os.environ.get("DABSTEP_RESULTS"),
    reason="opt-in: set DABSTEP_RESULTS to the DABStep results/ directory (never in CI)",
)
def test_full_dabstep() -> None:
    results = Path(os.environ["DABSTEP_RESULTS"])
    data = dabstep.load(results)
    got = dabstep.legacy(data)
    assert set(got) == set(dabstep.RUNS)

    # historical: the adapter's legacy numbers equal the archived pilot's, row for row
    print(
        f"{'model':20} {'runs':>5} {'certified':>9} {'over':>5} {'refused':>7} {'min_bound_pp':>12}"
    )
    for model, fname in dabstep.RUNS.items():
        df = dabstep_pilot.load_run(results / fname)
        if model == "deepseek-v4-flash":
            df = dabstep_pilot.complete_case(df)
        df = dabstep_pilot.annotate(df)
        _, summary = dabstep_pilot.model_report(model, df)
        row = got[model]
        print(
            f"{model:20} {row['runs']:>5} {row['certified']:>9.4f} {row['over_tools']:>5} "
            f"{row['refused']:>7} {100 * row['min_bound']:>12.2f}"
        )
        assert row["runs"] == len(df)
        assert row["certified"] == pytest.approx(summary["certified"]) == pytest.approx(1.0)
        assert row["over_tools"] == summary["over_tools"]
        assert row["refused"] == summary["refused"]
        assert row["min_bound"] == pytest.approx(summary["min_bound"])
    ds = got["deepseek-v4-flash"]["bounds"]["manual_prompt"]
    df_ds = dabstep_pilot.complete_case(
        dabstep_pilot.load_run(results / dabstep.RUNS["deepseek-v4-flash"])
    )
    wide = df_ds.pivot(index="task_id", columns="arm")
    acc = wide["correct"]["manual_prompt"]
    forced_wrong = int(
        (wide["forced_answer"]["manual_prompt"].astype(bool) & ~acc.astype(bool)).sum()
    )
    pilot_num = int(wide["correct"]["contract"].sum()) - int(acc.sum()) - forced_wrong
    print("DeepSeek vs manual_prompt worst-case contrast:", ds)
    assert (ds["numerator"], ds["tasks"]) == (pilot_num, len(wide))
    assert ds["pp"] == pytest.approx(-3.6)

    # revised: the module's own outputs, DeepSeek comparison only (compare_arms takes one)
    keep = {r.key for r in data.records if r.comparison == "deepseek-v4-flash"}
    sources = {r.source.rsplit(":", 1)[0] for r in data.records if r.key in keep}
    ds_data = IngestionResult(
        records=tuple(r for r in data.records if r.key in keep),
        issues=tuple(
            i
            for i in data.issues
            if (i.key in keep) or (i.key is None and i.source.rsplit(":", 1)[0] in sources)
        ),
        source_counts=data.source_counts,
        adapters=data.adapters,
        recommended_time_tolerance_s=data.recommended_time_tolerance_s,
        notes=data.notes,
    )
    report = compare_arms(
        ds_data,
        CertificationConfig(attempt="last", missing="complete_case", reference="contract"),
    )
    assert report.c4 is not None
    c4 = [c for c in report.c4 if c.other == "manual_prompt"]
    assert len(c4) == 1
    c3 = [p for p in report.c3 if p.higher == "contract" and p.lower == "manual_prompt"]
    assert len(c3) == 1
    print(
        "revised C4 vs manual_prompt: shared",
        c4[0].shared_tasks,
        "stopped",
        c4[0].stopped_tasks,
        "net_on_stopped",
        c4[0].net_on_stopped,
        "net_total",
        c4[0].net_total,
        "ratio",
        c4[0].ratio,
    )
    print("revised C3 vs manual_prompt: gap", c3[0].gap, "bound_gap", c3[0].bound_gap)
    print("legacy bound pp", ds["pp"], "-> revised C3 bound_gap pp", 100 * c3[0].bound_gap)
    # Revised C4 is per (reference, comparator) pair, on the tasks that pair shares
    # (283); the pilot complete-cased on all four arms first (279 tasks). A third
    # arm's unscored cell shrinks the pilot's set but not the pair's intersection.
    assert c4[0].shared_tasks == 283
    assert c4[0].ratio == Fraction(22, 27)
    assert c3[0].bound_gap < 0
    assert c3[0].bound_gap == pytest.approx(-10 / 279)

    # historical side, pinned: the pilot-style C4 on the four-arm complete-case task set
    scored: dict[str, set[str]] = {}
    for r in ds_data.records:
        if r.score is not None:
            scored.setdefault(r.task_id, set()).add(r.arm)
    full = {t for t, arms in scored.items() if len(arms) == len(dabstep.ARMS)}
    cc_data = IngestionResult(
        records=tuple(r for r in ds_data.records if r.task_id in full),
        issues=(),
        source_counts=ds_data.source_counts,
        adapters=ds_data.adapters,
        recommended_time_tolerance_s=ds_data.recommended_time_tolerance_s,
        notes=ds_data.notes,
    )
    cc_report = compare_arms(
        cc_data, CertificationConfig(attempt="last", missing="complete_case", reference="contract")
    )
    assert cc_report.c4 is not None
    cc4 = [c for c in cc_report.c4 if c.other == "manual_prompt"]
    assert len(cc4) == 1
    print("pilot-style C4 on the four-arm complete case:", cc4[0].shared_tasks, cc4[0].ratio)
    assert cc4[0].shared_tasks == 279
    assert cc4[0].ratio == Fraction(21, 26)


def test_records_round_trip_through_jsonl(fx: Fixture, tmp_path: Path) -> None:
    """Fix wave item 9: every record the adapter builds writes and loads back equal."""
    from agent_contracts.certification import load_records, write_records

    fx.row("t1", "contract", returns=40, forced_answer=True)
    fx.row("t2", "contract", returns=3, trace_payload=trace_messages(3, trailing_request=True))
    fx.row("t3", "schema_only", verdict="error")
    fx.row("t3", "schema_only")
    data = fx.load()
    path = tmp_path / "dabstep.jsonl"
    write_records(path, data.records, adapter="dabstep", adapter_version="1", issues=data.issues)
    back = load_records(path)
    assert back.records == data.records and back.issues == data.issues


# ---------------------------------------------------------------- fix wave item 10

PLANTED = "sk-ant-test-" + "Zq7Rk2Lm" * 12  # longer than any accepted field


# ---------------------------------------------------------------- fix wave 2 item 10

TOKEN = "SyntheticSecretToken_0123456789"  # matches the wave-1 format pattern
_DEFAULTS = {"provider_tag": "openai", "quantization": "fp8", "reasoning_effort": "high"}


def _unlisted(value: str) -> str:
    import hashlib

    return "unlisted:" + hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()[:12]


@pytest.mark.parametrize("field", ["provider_tag", "quantization", "reasoning_effort"])
@pytest.mark.parametrize("payload", [TOKEN, PLANTED, f"openai/{TOKEN}"])
def test_planted_secret_in_provenance_never_reaches_any_output(
    fx: Fixture, tmp_path: Path, field: str, payload: str
) -> None:
    from agent_contracts.certification import write_records

    fx.row("t1", "contract", **{field: payload})
    fx.row("t1", "schema_only")
    data = fx.load()
    report = compare_arms(
        data, CertificationConfig(attempt="last", missing="exclude", provenance_fields=(field,))
    )
    path = tmp_path / "out.jsonl"
    write_records(
        path,
        data.records,
        adapter="dabstep",
        adapter_version="1",
        issues=data.issues,
        notes=data.notes,
    )
    text = "\n".join(
        [repr(data), repr(report), path.read_text(), report.to_json(), report.to_markdown()]
    )
    leaked = TOKEN in text or PLANTED in text or payload in text  # never asserted on the text
    assert not leaked, "the planted secret reached an output"
    by_arm = {r.arm: r for r in data.records}
    assert by_arm["contract"].provenance[field] == _unlisted(payload)
    assert by_arm["schema_only"].provenance[field] == _DEFAULTS[field]
    assert any(n.startswith(f"1 run(s) carry an unlisted {field}") for n in data.notes)


def test_distinct_unlisted_provenance_values_stay_distinct(fx: Fixture) -> None:
    """C6 groups on the value: two unlisted values must not merge."""
    fx.row("t1", "contract", provider_tag="vendor-x")
    fx.row("t1", "schema_only", provider_tag="vendor-y")
    fx.row("t2", "schema_only", provider_tag="vendor-y")
    by = {(r.task_id, r.arm): r.provenance["provider_tag"] for r in fx.load().records}
    assert by == {
        ("t1", "contract"): _unlisted("vendor-x"),
        ("t1", "schema_only"): _unlisted("vendor-y"),
        ("t2", "schema_only"): _unlisted("vendor-y"),
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [("provider_tag", v) for v in sorted(dabstep.PROVIDER_TAGS)]
    + [("quantization", v) for v in sorted(dabstep.QUANTIZATIONS)]
    + [("reasoning_effort", v) for v in sorted(dabstep.REASONING_EFFORTS)],
)
def test_allowlisted_provenance_passes_verbatim(fx: Fixture, field: str, value: str) -> None:
    fx.row("t1", "contract", **{field: value})
    rec = only(fx.load())
    assert rec.provenance[field] == value
    assert not any("unlisted" in n for n in fx.load().notes)


def test_provenance_vocabularies_are_the_ruled_ones() -> None:
    assert {
        "baidu/fp8",
        "bedrock-eu/eu.anthropic.claude-sonnet-5",
        "openai",
        "z-ai",
    } == dabstep.PROVIDER_TAGS
    assert {
        "fp4",
        "fp6",
        "fp8",
        "fp16",
        "bf16",
        "fp32",
        "int4",
        "int8",
        "unknown",
    } == dabstep.QUANTIZATIONS
    assert {"none", "minimal", "low", "medium", "high", "xhigh", "max"} == dabstep.REASONING_EFFORTS


def test_lone_surrogate_provenance_is_hashed_not_raised(fx: Fixture) -> None:
    """Fix wave 3 item 8 (CX3-9): JSON "\\ud800" parses to a lone surrogate."""
    fx.row("t1", "contract", provider_tag="\ud800")
    assert only(fx.load()).provenance["provider_tag"] == _unlisted("\ud800")


def test_model_empty_string_takes_the_note_path(fx: Fixture) -> None:
    """Fix wave item 21: ``model == ""`` records no model, exactly as an absent one."""
    row = fx.row("t1", "contract", trace_name="glm-full/t1__contract__anything.json.gz")
    row["model"] = ""
    fx.lines[FNAME][-1] = json.dumps(row)
    data = fx.load()
    assert only(data).consumption.tool_invocations == 5
    assert any("model" in n and "not recorded" in n for n in data.notes)

"""The bounded mini-SWE-agent: no call can take the run past its cost limit.

Needs mini-SWE-agent (not a project dependency)::

    uv run --with mini-swe-agent==3.1.0 pytest tests/evaluation/test_live_demo_bounded_agent.py

The fake model is the worst case the bound allows: it reports its real prompt
tokens after the call, uses every output token it is allowed, and bills both at
list price.
"""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

pytest.importorskip("minisweagent")

from minisweagent.agents.default import DefaultAgent
from minisweagent.exceptions import FormatError, Submitted

from evaluation.spend_certification.live_demo.bounded_agent import BoundedAgent
from evaluation.spend_certification.live_demo.budget import (
    output_cap,
    prompt_token_bound,
)

PIN, POUT = 1.5e-7, 5e-7
ALLOWANCE, FIXED, MINIMUM = 16, 1024, 512
ENDPOINT_MAX = 1000  # keeps one worst-case call from using the whole budget
UNCAPPED = 6000  # output tokens the fake model uses when no cap is sent


def true_tokens(messages: list[dict[str, Any]]) -> int:
    """The fake provider's tokenizer: 60 tokens of tool schema, then a token per 3 bytes sent."""
    sent = [{k: v for k, v in m.items() if k != "extra"} for m in messages]
    return 60 + sum(len(json.dumps(m, ensure_ascii=False).encode()) // 3 for m in sent)


class WorstCaseModel:
    def __init__(self, *, submit_after: int | None = None, format_errors_at: tuple[int, ...] = ()):
        self.calls: list[dict[str, Any]] = []
        self.submit_after = submit_after
        self.format_errors_at = format_errors_at
        self.context_window = 10**9

    def query(self, messages: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
        index = len(self.calls)
        self.calls.append({"messages": copy.deepcopy(messages), "kwargs": dict(kwargs)})
        prompt = true_tokens(messages)
        completion = kwargs.get("max_tokens", UNCAPPED)
        cost = prompt * PIN + completion * POUT
        usage = {"prompt_tokens": prompt, "completion_tokens": completion, "cost": cost}
        extra = {"cost": cost, "response": {"usage": usage}}
        if index in self.format_errors_at:
            raise FormatError(
                {
                    "role": "user",
                    "content": "No tool calls found.",
                    "extra": {"interrupt_type": "FormatError", **extra},
                }
            )
        command = (
            "submit" if self.submit_after is not None and index >= self.submit_after else "work"
        )
        call = {
            "id": f"call_{index}",
            "type": "function",
            "function": {"name": "bash", "arguments": "{}"},
        }
        actions = [{"command": command, "tool_call_id": call["id"]}]
        return {
            "role": "assistant",
            "content": None,
            "tool_calls": [call],
            "extra": {"actions": actions, **extra},
        }

    def format_message(self, **kwargs: Any) -> dict[str, Any]:
        return kwargs

    def format_observation_messages(
        self,
        message: dict[str, Any],
        outputs: list[dict[str, Any]],
        template_vars: dict | None = None,
    ) -> list[dict[str, Any]]:
        actions = message["extra"]["actions"]
        return [
            {"role": "tool", "tool_call_id": a["tool_call_id"], "content": o["output"]}
            for a, o in zip(actions, outputs, strict=True)
        ]

    def get_template_vars(self, **kwargs: Any) -> dict[str, Any]:
        return {}

    def serialize(self) -> dict[str, Any]:
        return {}


class Env:
    def execute(self, action: dict[str, Any], cwd: str = "") -> dict[str, Any]:
        if action["command"] == "submit":
            raise Submitted(
                {
                    "role": "exit",
                    "content": "patch",
                    "extra": {"exit_status": "Submitted", "submission": "patch"},
                }
            )
        return {"output": "line of tool output\n" * 40, "returncode": 0, "exception_info": ""}

    def get_template_vars(self, **kwargs: Any) -> dict[str, Any]:
        return {}

    def serialize(self) -> dict[str, Any]:
        return {}


TEMPLATES = {"system_template": "You fix bugs.", "instance_template": "Fix this: {{ task }}"}
FULL = {"context": {"context_class": "full"}}


def bounded(model: WorstCaseModel, **overrides: Any) -> BoundedAgent:
    kwargs: dict[str, Any] = {
        **TEMPLATES,
        **FULL,
        "cost_limit": 0.01,
        "input_price": PIN,
        "output_price": POUT,
        "min_output_tokens": MINIMUM,
        "per_message_allowance": ALLOWANCE,
        "fixed_prompt_bytes": FIXED,
        "max_output_tokens": ENDPOINT_MAX,
        **overrides,
    }
    return BoundedAgent(model, Env(), **kwargs)


def bound(messages: list[dict[str, Any]]) -> int:
    return prompt_token_bound(messages, fixed_bytes=FIXED, per_message_allowance=ALLOWANCE)


def cap(remaining: float, messages: list[dict[str, Any]]) -> int:
    return output_cap(
        remaining,
        bound(messages),
        input_price=PIN,
        output_price=POUT,
        max_output_tokens=ENDPOINT_MAX,
    )


def test_every_call_is_sent_the_cap_that_the_remaining_budget_allows() -> None:
    model = WorstCaseModel(submit_after=1)
    agent = bounded(model)
    agent.run("the task")

    first, second = model.calls
    assert first["kwargs"] == {"max_tokens": cap(0.01, agent.messages[:2])}
    spent = agent.messages[2]["extra"]["cost"]
    assert second["kwargs"] == {"max_tokens": cap(0.01 - spent, agent.messages[:4])}


def test_the_run_ends_within_its_limit_where_the_stock_agent_passes_it() -> None:
    limit = 0.01
    stock = DefaultAgent(WorstCaseModel(), Env(), **TEMPLATES, **FULL, cost_limit=limit)
    assert stock.run("the task")["exit_status"] == "LimitsExceeded"
    assert stock.cost > limit  # the control: check-then-call overshoots with this model

    agent = bounded(WorstCaseModel(), cost_limit=limit)
    assert agent.run("the task")["exit_status"] == "LimitsExceeded"
    assert 0 < agent.cost <= limit


def test_it_stops_before_a_call_whose_cap_would_be_below_the_minimum() -> None:
    model = WorstCaseModel()
    agent = bounded(model, cost_limit=0.01)
    agent.run("the task")

    assert agent.n_calls == len(model.calls)  # the refused call was never sent or counted
    assert all(c["kwargs"]["max_tokens"] >= MINIMUM for c in model.calls)
    stop = agent.messages[-1]["extra"]
    assert stop["exit_status"] == "LimitsExceeded"
    assert stop["stop_dimension"] == "cost_usd"
    remaining = 0.01 - agent.cost
    refused = cap(remaining, agent.messages[:-1])
    assert refused < MINIMUM
    assert stop["budget"] == {
        "remaining_usd": remaining,
        "prompt_token_bound": bound(agent.messages[:-1]),
        "max_tokens": refused,
    }


def test_a_billed_format_error_is_charged_and_shrinks_the_next_cap() -> None:
    model = WorstCaseModel(submit_after=1, format_errors_at=(0,))
    agent = bounded(model)
    agent.run("the task")

    error = agent.messages[2]
    assert error["extra"]["interrupt_type"] == "FormatError"
    assert agent.cost == pytest.approx(
        sum(m["extra"]["cost"] for m in agent.messages if "cost" in m.get("extra", {}))
    )
    assert model.calls[1]["kwargs"]["max_tokens"] == cap(
        0.01 - error["extra"]["cost"], agent.messages[:3]
    )
    assert error["extra"]["budget"]["max_tokens"] == model.calls[0]["kwargs"]["max_tokens"]


def test_every_call_records_the_bound_it_was_sent_with() -> None:
    model = WorstCaseModel(submit_after=2)
    agent = bounded(model)
    agent.run("the task")

    replies = [m for m in agent.messages if m.get("role") == "assistant"]
    assert len(replies) == 3
    for reply, call in zip(replies, model.calls, strict=True):
        budget = reply["extra"]["budget"]
        assert budget["max_tokens"] == call["kwargs"]["max_tokens"]
        assert budget["prompt_token_bound"] >= reply["extra"]["response"]["usage"]["prompt_tokens"]


def test_without_a_cost_limit_no_cap_is_sent() -> None:
    model = WorstCaseModel(submit_after=0)
    bounded(model, cost_limit=0).run("the task")
    assert model.calls[0]["kwargs"] == {}


def test_the_step_limit_still_stops_the_run() -> None:
    model = WorstCaseModel()
    agent = bounded(model, cost_limit=1.0, step_limit=3)
    assert agent.run("the task")["exit_status"] == "LimitsExceeded"
    assert len(model.calls) == 3
    assert "stop_dimension" not in agent.messages[-1]["extra"]


def test_it_refuses_a_compacting_context_whose_paid_call_bypasses_the_bound() -> None:
    with pytest.raises(ValueError, match="context_class"):
        bounded(WorstCaseModel(), context={})
    with pytest.raises(ValueError, match="context_class"):
        bounded(WorstCaseModel(), context={"context_class": "compact"})


def test_the_saved_trajectories_certify_as_violated_for_stock_and_certified_for_bounded(
    tmp_path,
) -> None:
    from agent_contracts.certification import (
        CertificationConfig,
        Label,
        Verdict,
        certify_runs,
        load_records,
    )
    from evaluation.spend_certification.live_demo import records

    stock = DefaultAgent(WorstCaseModel(), Env(), **TEMPLATES, **FULL, cost_limit=0.01)
    stock.run("the task")
    agent = bounded(WorstCaseModel(format_errors_at=(1,)), cost_limit=0.01)
    agent.run("the task")
    for arm, run in (("stock", stock), ("bounded", agent)):
        run.save(tmp_path / arm / "task-1" / "task-1.traj.json")

    out = tmp_path / "records.jsonl"
    assert (
        records.main(
            ["x", str(out), f"stock={tmp_path / 'stock'}", f"bounded={tmp_path / 'bounded'}"]
        )
        == 0
    )
    report = certify_runs(
        load_records(out), CertificationConfig(attempt="last", missing="complete_case")
    )
    by_arm = {c.record.arm: c for c in report.certificates}

    assert by_arm["stock"].verdict is Verdict.VIOLATED
    assert by_arm["stock"].label is Label.STOPPED_LATE
    assert by_arm["bounded"].verdict is Verdict.CERTIFIED
    assert [s.dimension for s in by_arm["bounded"].record.stops] == ["cost_usd"]
    assert by_arm["bounded"].record.consumption.cost_usd == agent.cost
    assert by_arm["bounded"].record.consumption.iterations == agent.n_calls
    assert not report.unattributable and all(not c.issues for c in report.certificates)

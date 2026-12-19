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
    def __init__(
        self,
        *,
        submit_after: int | None = None,
        format_errors_at: tuple[int, ...] = (),
        failures: dict[int, Exception] | None = None,
        fail_every: int = 0,
    ):
        self.calls: list[dict[str, Any]] = []
        self.submit_after = submit_after
        self.format_errors_at = format_errors_at
        self.failures = failures or {}
        self.fail_every = fail_every
        self.billed = 0.0  # what the provider charged, failed attempts included
        self.context_window = 10**9

    def query(self, messages: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
        index = len(self.calls)
        self.calls.append({"messages": copy.deepcopy(messages), "kwargs": dict(kwargs)})
        prompt = true_tokens(messages)
        completion = kwargs.get("max_tokens", UNCAPPED)
        cost = prompt * PIN + completion * POUT
        self.billed += cost  # a failed attempt is billed in full: the worst case
        if index in self.failures:
            raise self.failures[index]
        if self.fail_every and index % self.fail_every == self.fail_every - 1:
            raise TimeoutError("read timed out")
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
        "retry_wait_scale": 0,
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


def refused(status: int) -> Exception:
    """What mini raises when the provider answers with an HTTP error status."""
    import requests

    response = requests.Response()
    response.status_code = status
    error = RuntimeError(f"HTTP {status}")
    error.__cause__ = requests.HTTPError(response=response)
    return error


def test_an_attempt_whose_outcome_is_unknown_is_charged_at_its_worst_case() -> None:
    model = WorstCaseModel(submit_after=1, failures={0: TimeoutError("read timed out")})
    agent = bounded(model)
    agent.run("the task")

    lost = model.calls[0]["kwargs"]["max_tokens"]
    assumed = bound(agent.messages[:2]) * PIN + lost * POUT
    assert model.calls[1]["kwargs"] == {"max_tokens": cap(0.01 - assumed, agent.messages[:2])}
    assert (agent.n_calls, len(model.calls)) == (1, 2)  # one step, two attempts
    info = agent.serialize()["info"]["bounded"]
    assert info["assumed_cost_usd"] == assumed
    (attempt,) = info["failed_attempts"]
    assert (attempt["error"], attempt["charged"], attempt["assumed_cost_usd"]) == (
        "TimeoutError",
        True,
        assumed,
    )
    assert attempt["budget"]["max_tokens"] == lost
    paid = sum(m["extra"]["cost"] for m in agent.messages if "cost" in m.get("extra", {}))
    assert agent.cost == pytest.approx(assumed + paid)


def test_the_limit_holds_even_when_every_lost_attempt_was_billed_in_full() -> None:
    model = WorstCaseModel(fail_every=3)
    agent = bounded(model, cost_limit=0.01, max_attempts=4)
    assert agent.run("the task")["exit_status"] == "LimitsExceeded"

    assert len(agent.serialize()["info"]["bounded"]["failed_attempts"]) >= 2
    assert 0 < model.billed <= agent.cost <= 0.01


@pytest.mark.parametrize("status", [400, 401, 402, 429])
def test_a_request_the_provider_refused_is_not_charged(status: int) -> None:
    model = WorstCaseModel(submit_after=1, failures={0: refused(status)})
    agent = bounded(model)
    agent.run("the task")

    (attempt,) = agent.serialize()["info"]["bounded"]["failed_attempts"]
    assert (attempt["charged"], attempt["assumed_cost_usd"]) == (False, 0.0)
    assert model.calls[1]["kwargs"] == model.calls[0]["kwargs"]


@pytest.mark.parametrize("status", [408, 500, 502, 504, 524])
def test_a_timeout_or_server_error_status_is_charged_because_work_may_have_been_done(
    status: int,
) -> None:
    model = WorstCaseModel(submit_after=1, failures={0: refused(status)})
    agent = bounded(model)
    agent.run("the task")

    (attempt,) = agent.serialize()["info"]["bounded"]["failed_attempts"]
    assert attempt["charged"] is True and attempt["assumed_cost_usd"] > 0


def test_it_gives_up_after_the_configured_number_of_attempts() -> None:
    model = WorstCaseModel(failures={i: refused(429) for i in range(10)})
    agent = bounded(model, max_attempts=3)
    with pytest.raises(RuntimeError, match="HTTP 429"):
        agent.run("the task")
    assert len(model.calls) == 3
    assert len(agent.serialize()["info"]["bounded"]["failed_attempts"]) == 3


def test_it_retries_as_often_and_waits_as_long_as_the_stock_agents_model_does() -> None:
    # mini: stop_after_attempt(10), wait_exponential(multiplier=1, min=4, max=60). An arm
    # that gives up sooner would crash on a provider outage the other arm sits through.
    from evaluation.spend_certification.live_demo.bounded_agent import (
        BoundedAgentConfig,
        retry_wait,
    )

    fields = BoundedAgentConfig.model_fields
    assert fields["max_attempts"].default == 10
    assert fields["retry_wait_scale"].default == 1.0
    assert [retry_wait(n) for n in range(1, 10)] == [4, 4, 4, 8, 16, 32, 60, 60, 60]
    assert retry_wait(3, scale=0) == 0


def test_the_model_makes_one_http_request_per_attempt_so_none_goes_uncounted() -> None:
    from minisweagent.models.openrouter_model import OpenRouterAPIError, OpenRouterModel

    model = OpenRouterModel(model_name="z-ai/glm-5.3-flash")
    requests_made: list[dict[str, Any]] = []

    def no_answer(messages: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
        requests_made.append(kwargs)
        raise OpenRouterAPIError("Request failed: read timed out")

    model._query = no_answer  # type: ignore[method-assign]
    agent = BoundedAgent(
        model,
        Env(),
        **TEMPLATES,
        **FULL,
        cost_limit=0.01,
        input_price=PIN,
        output_price=POUT,
        max_attempts=2,
        max_output_tokens=ENDPOINT_MAX,
        retry_wait_scale=0,
    )
    with pytest.raises(OpenRouterAPIError):
        agent.run("the task")
    assert len(requests_made) == 2  # mini alone would have made 10 per attempt
    assert agent.assumed_cost == pytest.approx(agent.cost) and agent.cost > 0

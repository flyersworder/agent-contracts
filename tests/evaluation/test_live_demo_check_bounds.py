"""Replaying a saved trajectory against the bounds the bounded agent relies on."""

from __future__ import annotations

import math
from typing import Any

from evaluation.spend_certification.live_demo.budget import message_bytes
from evaluation.spend_certification.live_demo.check_bounds import check_calls, summarize

PIN, POUT = 1.5e-7, 5e-7
KW = {"fixed_bytes": 100, "per_message_allowance": 4, "input_price": PIN, "output_price": POUT}


def reply(
    prompt: int, completion: int, *, cost: float | None = None, budget: dict | None = None
) -> dict[str, Any]:
    usage = {"prompt_tokens": prompt, "completion_tokens": completion}
    extra: dict[str, Any] = {
        "cost": prompt * PIN + completion * POUT if cost is None else cost,
        "response": {"usage": usage},
    }
    if budget:
        extra["budget"] = budget
    return {"role": "assistant", "content": "ok", "extra": extra}


HEAD = [{"role": "system", "content": "s" * 40}, {"role": "user", "content": "u" * 60}]
TOOL = {"role": "tool", "content": "o" * 80}


def test_each_call_is_checked_against_the_messages_sent_before_it() -> None:
    first_bound = 100 + sum(message_bytes(m) + 4 for m in HEAD)
    calls = check_calls([*HEAD, reply(50, 10), TOOL, reply(90, 5)], **KW)
    assert [c["prompt_token_bound"] for c in calls] == [
        first_bound,
        50 + 10 + 4 + message_bytes(TOOL) + 4,
    ]
    assert [c["prompt_tokens"] for c in calls] == [50, 90]
    assert all(c["prompt_ok"] and c["price_ok"] and c["cap_ok"] is None for c in calls)


def test_a_prompt_larger_than_its_bound_is_flagged() -> None:
    (call,) = check_calls([*HEAD, reply(10_000, 10)], **KW)
    assert call["prompt_ok"] is False


def test_a_call_billed_above_list_price_is_flagged() -> None:
    (call,) = check_calls([*HEAD, reply(50, 10, cost=1.0)], **KW)
    assert call["price_ok"] is False


def test_a_call_billed_at_list_price_is_not_flagged_for_float_rounding() -> None:
    # The provider reports a decimal figure; the float product can sit one ulp below it.
    at_list = 50 * PIN + 10 * POUT
    (call,) = check_calls([*HEAD, reply(50, 10, cost=math.nextafter(at_list, math.inf))], **KW)
    assert call["price_ok"] is True
    (call,) = check_calls([*HEAD, reply(50, 10, cost=at_list * 1.001)], **KW)
    assert call["price_ok"] is False


def test_a_reply_longer_than_the_cap_it_was_sent_with_is_flagged() -> None:
    budget = {"remaining_usd": 0.01, "prompt_token_bound": 400, "max_tokens": 8}
    over, within = check_calls(
        [*HEAD, reply(50, 10, budget=budget), TOOL, reply(90, 8, budget=budget)], **KW
    )
    assert over["cap_ok"] is False and within["cap_ok"] is True


def test_a_format_error_call_is_checked_too() -> None:
    error = {"role": "user", "content": "No tool calls", "extra": reply(50, 700)["extra"]}
    calls = check_calls([*HEAD, error, reply(60, 5)], **KW)
    assert len(calls) == 2
    assert calls[1]["prompt_token_bound"] == 50 + message_bytes(error) + 4


def test_summary_counts_failures_and_reports_the_tightest_margin() -> None:
    calls = check_calls(
        [*HEAD, reply(50, 10), TOOL, reply(10_000, 5), TOOL, reply(90, 5, cost=1.0)], **KW
    )
    s = summarize(calls)
    assert (s["calls"], s["prompt_bound_failures"], s["price_failures"], s["cap_failures"]) == (
        3,
        1,
        1,
        0,
    )
    assert s["max_prompt_tokens_over_bound"] == max(
        c["prompt_tokens"] / c["prompt_token_bound"] for c in calls
    )

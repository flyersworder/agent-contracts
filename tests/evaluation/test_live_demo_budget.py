"""The pre-call bounds the bounded mini-SWE-agent arm rests on."""

from __future__ import annotations

import itertools

import pytest

from evaluation.spend_certification.live_demo.budget import (
    message_bytes,
    output_cap,
    prompt_token_bound,
)


def _assistant(prompt: int, completion: int, content: str = "ok") -> dict:
    usage = {"prompt_tokens": prompt, "completion_tokens": completion}
    return {"role": "assistant", "content": content, "extra": {"response": {"usage": usage}}}


def test_message_bytes_counts_utf8_bytes_not_characters() -> None:
    ascii_len = message_bytes({"role": "user", "content": "e"})
    assert message_bytes({"role": "user", "content": "é"}) == ascii_len + 1


def test_message_bytes_leaves_out_extra_which_is_never_sent() -> None:
    bare = {"role": "user", "content": "hello"}
    assert message_bytes({**bare, "extra": {"response": "x" * 1000}}) == message_bytes(bare)


def test_message_bytes_is_at_least_the_content_bytes() -> None:
    content = 'a "quoted"\nline with tabs\t' * 5
    assert message_bytes({"role": "tool", "content": content}) >= len(content.encode())


def test_first_call_is_bounded_by_bytes_of_everything_sent() -> None:
    msgs = [{"role": "system", "content": "s" * 10}, {"role": "user", "content": "u" * 20}]
    expected = 500 + sum(message_bytes(m) + 7 for m in msgs)
    assert prompt_token_bound(msgs, fixed_bytes=500, per_message_allowance=7) == expected


def test_later_call_starts_from_the_reported_prompt_and_completion_tokens() -> None:
    new = {"role": "tool", "content": "output " * 30}
    msgs = [{"role": "user", "content": "x" * 10_000}, _assistant(3000, 40), new]
    # 3000 + 40 for what the provider already counted, one allowance for the
    # assistant message, then bytes plus allowance for the one message added.
    expected = 3000 + 40 + 7 + message_bytes(new) + 7
    assert prompt_token_bound(msgs, fixed_bytes=500, per_message_allowance=7) == expected


def test_a_format_error_message_is_counted_by_its_bytes_not_by_the_lost_completion() -> None:
    usage = {"prompt_tokens": 2000, "completion_tokens": 900}
    error = {
        "role": "user",
        "content": "No tool calls found",
        "extra": {"response": {"usage": usage}},
    }
    msgs = [{"role": "user", "content": "task"}, error]
    expected = 2000 + message_bytes(error) + 7
    assert prompt_token_bound(msgs, fixed_bytes=500, per_message_allowance=7) == expected


@pytest.mark.parametrize(
    "usage",
    [
        {},
        {"prompt_tokens": 100},
        {"completion_tokens": 5},
        {"prompt_tokens": "100", "completion_tokens": 5},
        {"prompt_tokens": True, "completion_tokens": 5},
        {"prompt_tokens": -1, "completion_tokens": 5},
        {"prompt_tokens": 100.5, "completion_tokens": 5},
        None,
    ],
)
def test_unusable_usage_falls_back_to_bytes(usage: object) -> None:
    broken = {"role": "assistant", "content": "ok", "extra": {"response": {"usage": usage}}}
    msgs = [{"role": "user", "content": "task"}, broken]
    expected = 500 + sum(message_bytes(m) + 7 for m in msgs)
    assert prompt_token_bound(msgs, fixed_bytes=500, per_message_allowance=7) == expected


def test_the_latest_usable_usage_is_the_anchor() -> None:
    tail = {"role": "tool", "content": "t"}
    msgs = [_assistant(100, 10), {"role": "tool", "content": "a"}, _assistant(400, 20), tail]
    assert prompt_token_bound(msgs, fixed_bytes=0, per_message_allowance=0) == 420 + message_bytes(
        tail
    )


def test_output_cap_is_the_remaining_budget_after_the_prompt_at_list_price() -> None:
    # (0.0010001 - 1000 * 1e-7) / 5e-7 = 1800.2
    cap = output_cap(0.0010001, 1000, input_price=1e-7, output_price=5e-7)
    assert cap == 1800


def test_output_cap_is_the_largest_cap_whose_worst_case_cost_fits() -> None:
    prices = [(1.5e-7, 5e-7), (4.2e-8, 1.84e-7), (1e-7, 3e-7)]
    for (pin, pout), remaining, prompt in itertools.product(
        prices, [0.0301, 0.003, 0.1, 1e-4, 0.0123456789], [0, 199, 4321, 60_000]
    ):
        cap = output_cap(remaining, prompt, input_price=pin, output_price=pout)
        if cap > 0:
            assert prompt * pin + cap * pout <= remaining
        assert prompt * pin + (cap + 1) * pout > remaining


def test_output_cap_is_zero_when_the_prompt_alone_could_use_the_budget() -> None:
    assert output_cap(0.0001, 1000, input_price=1e-7, output_price=5e-7) == 0
    assert output_cap(-0.5, 10, input_price=1e-7, output_price=5e-7) == 0


def test_output_cap_is_clamped_to_the_endpoint_maximum() -> None:
    assert (
        output_cap(1.0, 0, input_price=1e-7, output_price=5e-7, max_output_tokens=131_072)
        == 131_072
    )


@pytest.mark.parametrize(
    "pin,pout", [(0.0, 5e-7), (1e-7, 0.0), (-1e-7, 5e-7), (float("nan"), 5e-7)]
)
def test_output_cap_refuses_prices_that_cannot_bound_anything(pin: float, pout: float) -> None:
    with pytest.raises(ValueError):
        output_cap(0.01, 10, input_price=pin, output_price=pout)

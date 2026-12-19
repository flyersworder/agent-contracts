"""Bounds computed BEFORE a model call, so that the call cannot pass a cost limit.

A call costs at most ``prompt_tokens * input_price + max_tokens * output_price``
when the provider honours ``max_tokens`` (reasoning included) and bills cached
input at no more than the input price. The provider reports ``prompt_tokens``
only after the call, so the agent needs an upper bound it can compute first:

- a token is at least one byte of UTF-8, so the bytes of a message as it is
  sent bound its tokens, with an allowance for what the chat template adds;
- the provider's own count for the previous call covers everything that call
  sent, and its completion count covers the reply.

Both functions are pure. Whether the bound holds for a given provider is an
empirical question: compare it with the reported count on every call.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from typing import Any


def message_bytes(message: Mapping[str, Any]) -> int:
    """UTF-8 bytes of ``message`` as it is sent: everything except ``extra``."""
    sent = {k: v for k, v in message.items() if k != "extra"}
    text = json.dumps(sent, ensure_ascii=False, default=str)
    return len(text.encode("utf-8", errors="surrogatepass"))


def _count(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def reported_usage(message: Mapping[str, Any]) -> tuple[int, int] | None:
    """(prompt tokens, completion tokens) the provider reported with this message."""
    extra = message.get("extra")
    response = extra.get("response") if isinstance(extra, Mapping) else None
    usage = response.get("usage") if isinstance(response, Mapping) else None
    if not isinstance(usage, Mapping):
        return None
    prompt, completion = _count(usage.get("prompt_tokens")), _count(usage.get("completion_tokens"))
    if prompt is None or completion is None:
        return None
    return prompt, completion


def prompt_token_bound(
    messages: Sequence[Mapping[str, Any]], *, fixed_bytes: int, per_message_allowance: int
) -> int:
    """An upper bound on the prompt tokens of a call that sends ``messages``.

    With no earlier call to go by: the bytes of every message, an allowance per
    message, and ``fixed_bytes`` for what is sent besides the messages (the tool
    schema). Otherwise it starts from the latest message that carries the
    provider's usage. That call's prompt tokens cover everything before it; an
    assistant message is covered by its completion tokens, while a format-error
    message (the reply was dropped, an error text was added) is counted by its
    bytes; every later message is counted by its bytes.
    """
    for i in range(len(messages) - 1, -1, -1):
        reported = reported_usage(messages[i])
        if reported is None:
            continue
        prompt, completion = reported
        anchor = messages[i]
        own = completion if anchor.get("role") == "assistant" else message_bytes(anchor)
        later = sum(message_bytes(m) + per_message_allowance for m in messages[i + 1 :])
        return prompt + own + per_message_allowance + later
    return fixed_bytes + sum(message_bytes(m) + per_message_allowance for m in messages)


def output_cap(
    remaining_usd: float,
    prompt_tokens: int,
    *,
    input_price: float,
    output_price: float,
    max_output_tokens: int = 0,
) -> int:
    """The largest ``max_tokens`` whose worst-case cost fits in ``remaining_usd``.

    Worst case: ``prompt_tokens * input_price + cap * output_price``. Returns 0
    when the prompt alone could use the budget. Prices are per token and must be
    positive and finite; ``max_output_tokens`` (0 = none) is the endpoint's own
    maximum.
    """
    for price in (input_price, output_price):
        if not (math.isfinite(price) and price > 0):
            raise ValueError("prices must be positive and finite")

    def worst(cap: int) -> float:
        return prompt_tokens * input_price + cap * output_price

    if not worst(0) < remaining_usd:
        return 0
    cap = max(0, int((remaining_usd - worst(0)) / output_price))
    while cap > 0 and worst(cap) > remaining_usd:  # division rounded up
        cap -= 1
    while worst(cap + 1) <= remaining_usd:  # division rounded down
        cap += 1
    return min(cap, max_output_tokens) if max_output_tokens > 0 else cap

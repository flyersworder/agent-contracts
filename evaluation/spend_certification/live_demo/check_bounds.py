"""Replay saved trajectories against the bounds ``BoundedAgent`` relies on. No model call.

Usage::

    python -m evaluation.spend_certification.live_demo.check_bounds DIR INPUT_PRICE OUTPUT_PRICE

``DIR`` holds ``<instance>/<instance>.traj.json`` files from either arm; prices
are per token. For every billed call in every trajectory it checks the three
things the bounded agent assumes:

- ``prompt_ok``: the prompt tokens the provider reported are at most the bound
  computed from the messages sent (``budget.prompt_token_bound``);
- ``price_ok``: the billed cost is at most the reported tokens at list price;
- ``cap_ok``: the completion tokens are at most the ``max_tokens`` the call was
  sent with (only for calls a ``BoundedAgent`` made; ``None`` otherwise).

A trajectory holds the full history only when the run used
``context: {context_class: full}``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from evaluation.spend_certification.live_demo.budget import prompt_token_bound, reported_usage

FIXED_BYTES, ALLOWANCE = 1024, 16  # BoundedAgentConfig's defaults
PRICE_TOLERANCE = 1e-9  # relative: the provider reports a decimal, the product is a float


def check_calls(
    messages: Sequence[Mapping[str, Any]],
    *,
    fixed_bytes: int,
    per_message_allowance: int,
    input_price: float,
    output_price: float,
) -> list[dict[str, Any]]:
    """One row per message that carries the provider's usage (a reply or a format error)."""
    rows: list[dict[str, Any]] = []
    for i, message in enumerate(messages):
        reported = reported_usage(message)
        if reported is None:
            continue
        prompt, completion = reported
        extra = message["extra"]
        bound = prompt_token_bound(
            messages[:i], fixed_bytes=fixed_bytes, per_message_allowance=per_message_allowance
        )
        cost = extra.get("cost")
        budget = extra.get("budget")
        cap = budget.get("max_tokens") if isinstance(budget, Mapping) else None
        rows.append(
            {
                "index": i,
                "prompt_token_bound": bound,
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "cost": cost,
                "max_tokens": cap,
                "prompt_ok": prompt <= bound,
                "price_ok": isinstance(cost, int | float)
                and cost
                <= (prompt * input_price + completion * output_price) * (1 + PRICE_TOLERANCE),
                "cap_ok": None if cap is None else completion <= cap,
            }
        )
    return rows


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    ratios = [r["prompt_tokens"] / r["prompt_token_bound"] for r in rows if r["prompt_token_bound"]]
    return {
        "calls": len(rows),
        "prompt_bound_failures": sum(not r["prompt_ok"] for r in rows),
        "price_failures": sum(not r["price_ok"] for r in rows),
        "cap_failures": sum(r["cap_ok"] is False for r in rows),
        "max_prompt_tokens_over_bound": max(ratios) if ratios else None,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    rows: list[dict[str, Any]] = []
    for path in sorted(Path(argv[1]).glob("*/*.traj.json")):
        messages = json.loads(path.read_text()).get("messages", [])
        rows += check_calls(
            messages,
            fixed_bytes=FIXED_BYTES,
            per_message_allowance=ALLOWANCE,
            input_price=float(argv[2]),
            output_price=float(argv[3]),
        )
    print(json.dumps(summarize(rows), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

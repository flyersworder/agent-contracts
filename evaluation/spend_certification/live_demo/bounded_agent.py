"""mini-SWE-agent with a cost limit that no call can take the run past.

The stock ``DefaultAgent`` checks its cost limit before each model call and
then makes the call, so the last call can take the run past the limit. This
agent caps each call instead: before a call it bounds the prompt tokens
(``budget.prompt_token_bound``), sends the largest ``max_tokens`` whose
worst-case cost fits in what is left (``budget.output_cap``), and stops before
a call whose cap would be below ``min_output_tokens``. A cut-off reply is billed
and yields no tool call, so a cap that small buys nothing.

Written against mini-SWE-agent 3.1.0. The bound holds only if every paid call
passes through ``query``; context compaction makes a second paid call that does
not, so the agent requires ``context: {context_class: full}``.

mini's batch runner builds a fixed agent class, so ``run.py`` in this package
runs the two arms.
"""

from __future__ import annotations

import time
from typing import Any

from minisweagent.agents.default import AgentConfig, DefaultAgent
from minisweagent.exceptions import FormatError, LimitsExceeded, TimeExceeded

from evaluation.spend_certification.live_demo.budget import output_cap, prompt_token_bound


class BoundedAgentConfig(AgentConfig):
    input_price: float
    """List price per input token of the pinned endpoint (cached input must not cost more)."""
    output_price: float
    """List price per output token of the pinned endpoint (reasoning tokens included)."""
    min_output_tokens: int = 512
    """Stop before a call whose cap would be below this."""
    per_message_allowance: int = 16
    """Tokens allowed per message for what the chat template adds."""
    fixed_prompt_bytes: int = 1024
    """Bytes sent besides the messages (the tool schema), counted on the first call."""
    max_output_tokens: int = 0
    """The endpoint's own maximum for ``max_tokens`` (0 = none)."""


def _exit(status: str, **extra: Any) -> dict[str, Any]:
    return {
        "role": "exit",
        "content": status,
        "extra": {"exit_status": status, "submission": "", **extra},
    }


class BoundedAgent(DefaultAgent):
    def __init__(self, model: Any, env: Any, **kwargs: Any) -> None:
        super().__init__(model, env, config_class=BoundedAgentConfig, **kwargs)
        if self.config.context.get("context_class") != "full":
            raise ValueError(
                "BoundedAgent needs context: {context_class: full}; a compacting context "
                "makes a paid call that the bound does not cover"
            )

    def query(self) -> dict:
        config = self.config
        if config.cost_limit <= 0:
            return super().query()
        # The stock checks for the two limits this agent leaves as they are.
        if 0 < config.step_limit <= self.n_calls:
            raise LimitsExceeded(_exit("LimitsExceeded"))
        if 0 < config.wall_time_limit_seconds <= int(time.time() - self._start_time):
            raise TimeExceeded(_exit("TimeExceeded"))

        messages = self.context(self)
        remaining = config.cost_limit - self.cost
        prompt_bound = prompt_token_bound(
            messages,
            fixed_bytes=config.fixed_prompt_bytes,
            per_message_allowance=config.per_message_allowance,
        )
        cap = output_cap(
            remaining,
            prompt_bound,
            input_price=config.input_price,
            output_price=config.output_price,
            max_output_tokens=config.max_output_tokens,
        )
        budget = {"remaining_usd": remaining, "prompt_token_bound": prompt_bound, "max_tokens": cap}
        if cap < config.min_output_tokens:
            raise LimitsExceeded(_exit("LimitsExceeded", stop_dimension="cost_usd", budget=budget))

        self.n_calls += 1
        try:
            message = self.model.query(messages, max_tokens=cap)
        except FormatError as e:
            e.messages[0].setdefault("extra", {})["budget"] = budget  # run() charges its cost
            raise
        message.setdefault("extra", {})["budget"] = budget
        self.cost += message["extra"].get("cost", 0.0)
        self.add_messages(message)
        return message

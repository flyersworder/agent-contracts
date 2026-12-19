"""mini-SWE-agent with a cost limit that no call can take the run past.

The stock ``DefaultAgent`` checks its cost limit before each model call and
then makes the call, so the last call can take the run past the limit. This
agent caps each call instead: before a call it bounds the prompt tokens
(``budget.prompt_token_bound``), sends the largest ``max_tokens`` whose
worst-case cost fits in what is left (``budget.output_cap``), and stops before
a call whose cap would be below ``min_output_tokens``. A cut-off reply is billed
and yields no tool call, so a cap that small buys nothing.

Written against mini-SWE-agent 3.1.0. The bound holds only if every paid
request is counted, so two things mini does on its own are turned off:

- context compaction makes a second paid call outside ``query``, so the agent
  requires ``context: {context_class: full}``;
- the model retries a failed request up to ten times and records none of the
  failed ones. A request that timed out, lost its connection or came back
  unreadable may still have been billed. The agent makes the model send one
  request per attempt and retries here: an attempt whose outcome is unknown is
  charged at its worst case (the prompt bound and the full cap at list price)
  before the cap for the next attempt is computed. Only a request the provider
  refused outright (a 4xx status other than 408) is not charged. The charges
  and the attempts are saved under ``info.bounded``.

mini's batch runner builds a fixed agent class, so ``run.py`` in this package
runs the two arms.
"""

from __future__ import annotations

import time
from typing import Any

import requests
from minisweagent.agents.default import AgentConfig, DefaultAgent
from minisweagent.exceptions import FormatError, InterruptAgentFlow, LimitsExceeded, TimeExceeded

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
    """A ceiling on ``max_tokens`` (0 = none): the endpoint's own maximum or less.

    It also bounds what a lost attempt is charged. Without it the cap is everything
    the budget can pay for, so one timed-out request uses up the run.
    """
    max_attempts: int = 10
    """Requests per model call before the error is raised (mini's own count)."""
    retry_wait_scale: float = 1.0
    """Multiplies the pauses of ``retry_wait``; 0 for tests."""


def retry_wait(attempt: int, *, scale: float = 1.0) -> float:
    """Seconds to pause after failed attempt ``attempt`` (from 1).

    mini's schedule, ``wait_exponential(multiplier=1, min=4, max=60)``, so that both
    arms sit through the same provider outage.
    """
    return scale * min(60.0, max(4.0, 2.0 ** (attempt - 1)))


def _refused(error: BaseException) -> bool:
    """The provider answered with a 4xx status (not 408): it did no work, so nothing was billed."""
    cause = error.__cause__
    response = getattr(cause, "response", None) if isinstance(cause, requests.HTTPError) else None
    status = getattr(response, "status_code", None)
    return isinstance(status, int) and 400 <= status < 500 and status != 408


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
        # One request per model.query; the retries are this agent's.
        self.model.abort_exceptions = [BaseException]
        self.assumed_cost = 0.0
        self.failed_attempts: list[dict[str, Any]] = []

    def serialize(self, *extra_dicts: dict) -> dict:
        bounded = {"assumed_cost_usd": self.assumed_cost, "failed_attempts": self.failed_attempts}
        return super().serialize({"info": {"bounded": bounded}}, *extra_dicts)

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
        counted = False
        for attempt in range(1, config.max_attempts + 1):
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
            budget = {
                "remaining_usd": remaining,
                "prompt_token_bound": prompt_bound,
                "max_tokens": cap,
            }
            if cap < config.min_output_tokens:
                raise LimitsExceeded(
                    _exit("LimitsExceeded", stop_dimension="cost_usd", budget=budget)
                )
            if not counted:
                self.n_calls += 1  # a step, as in the stock agent; attempts are listed separately
                counted = True
            try:
                message = self.model.query(messages, max_tokens=cap)
            except FormatError as e:
                e.messages[0].setdefault("extra", {})["budget"] = budget  # run() charges its cost
                raise
            except InterruptAgentFlow:
                raise
            except Exception as e:
                charged = not _refused(e)
                assumed = (
                    prompt_bound * config.input_price + cap * config.output_price
                    if charged
                    else 0.0
                )
                self.cost += assumed
                self.assumed_cost += assumed
                self.failed_attempts.append(
                    {
                        "error": type(e).__name__,
                        "charged": charged,
                        "assumed_cost_usd": assumed,
                        "budget": budget,
                    }
                )
                if attempt == config.max_attempts:
                    raise
                time.sleep(retry_wait(attempt, scale=config.retry_wait_scale))
                continue
            message.setdefault("extra", {})["budget"] = budget
            self.cost += message["extra"].get("cost", 0.0)
            self.add_messages(message)
            return message
        raise AssertionError("max_attempts must be at least 1")

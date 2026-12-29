"""A Pydantic AI capability that writes one spend-certification record per run.

It sees the limits a run was given, what the run used and the error that stopped
it, including when the run fails, so no adapter is needed afterwards.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.exceptions import UsageLimitExceeded

from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Derivation,
    Grant,
    Limit,
    RunRecord,
    Stop,
    StopStatus,
)

ADAPTER = "pydantic-ai-harness"
ADAPTER_VERSION = "0.1"

# The limit named in the error message, and the record's dimension for it.
_STOP_DIMENSIONS = {
    "cost_limit": "cost_usd",
    "tokens_limit": "tokens",
    "request_limit": "iterations",
    "tool_calls_limit": "tool_invocations",
}


def _limit(value: float | None) -> Limit:
    if value is None:
        return Limit(bound=Bound.UNBOUNDED)
    return Limit(bound=Bound.FINITE, value=value)


@dataclass
class CertifySpend(AbstractCapability[Any]):
    """Append a ``RunRecord`` to ``records`` for the run it is attached to.

    Two kinds of spend never reach the run's usage: requests cancelled when a run
    ends early, and replies that came without usage. In both cases the record
    states what was used as a lower bound, which can prove a violation but never
    compliance. A run that finishes normally after a sub-agent's requests were
    cancelled is NOT caught: its usage is incomplete and nothing shows it.

    A run that finishes scores 1.0 and any other has no score; set the real score
    afterwards. Time is recorded as spend, without a limit.
    """

    arm: str
    task: str
    repeat: str = "0"
    comparison: str = "pydantic-ai-harness"
    records: list[RunRecord] = field(default_factory=list)

    async def wrap_run(self, ctx: Any, *, handler: Any) -> Any:
        started = time.monotonic()
        stops: tuple[Stop, ...] = ()
        finished = False
        try:
            result = await handler()
            finished = True
            return result
        except UsageLimitExceeded as error:
            message = str(error)
            dimension = next((d for k, d in _STOP_DIMENSIONS.items() if k in message), "unknown")
            stops = (Stop(dimension=dimension, phase="agent", source_event=message[:60]),)
            raise
        finally:
            elapsed = time.monotonic() - started
            self.records.append(self._record(ctx, stops, finished, elapsed))

    def _record(
        self, ctx: Any, stops: tuple[Stop, ...], finished: bool, elapsed: float
    ) -> RunRecord:
        limits, usage = ctx.usage_limits, ctx.usage

        lower_bound: set[str] = set()
        if usage.unmeasured_requests or not finished:
            lower_bound.add("tokens")
            if usage.cost is not None:
                lower_bound.add("cost_usd")
        if not finished:
            lower_bound |= {"iterations", "tool_invocations"}

        # The record has one token limit, so a separate limit on input or output
        # tokens cannot be stated in it: unknown, never unbounded.
        split = (
            limits.input_tokens_limit,
            limits.output_tokens_limit,
            limits.per_request_input_tokens_limit,
        )
        tokens = (
            Limit(bound=Bound.UNKNOWN)
            if any(v is not None for v in split)
            else _limit(limits.total_tokens_limit)
        )
        return RunRecord(
            run_id=f"{self.arm}-{self.task}-{self.repeat}",
            comparison=self.comparison,
            arm=self.arm,
            task_id=self.task,
            repeat=self.repeat,
            source=ADAPTER,
            score=1.0 if finished else None,
            stop_status=StopStatus.OBSERVED,
            stops=stops,
            grant=Grant(
                derivation=Derivation(adapter=ADAPTER, formula="ctx.usage_limits"),
                limits={
                    "tokens": tokens,
                    "cost_usd": _limit(
                        None if limits.cost_limit is None else float(limits.cost_limit)
                    ),
                    "tool_invocations": _limit(limits.tool_calls_limit),
                    "iterations": _limit(limits.request_limit),
                    "time_s": _limit(None),
                },
            ),
            consumption=Consumption(
                tokens=usage.total_tokens,
                cost_usd=None if usage.cost is None else float(usage.cost),
                iterations=usage.requests,
                tool_invocations=usage.tool_calls,
                elapsed_s=elapsed,
                lower_bound=frozenset(lower_bound),
            ),
        )

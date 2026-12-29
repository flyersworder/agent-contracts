"""Cases where a careless record would certify a run it should not.

Skipped unless Pydantic AI is installed; it is not a dependency of this repository:

    uv run --with pydantic-ai-harness==1.0.0 pytest \
        tests/evaluation/test_spend_cert_pydantic_harness.py
"""

from __future__ import annotations

import asyncio
from decimal import Decimal
from typing import Any

import pytest

pytest.importorskip("pydantic_ai.capabilities")

import contextlib

from pydantic_ai import Agent
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import RequestUsage, UsageLimits

from agent_contracts.certification import CertificationConfig, certify_runs
from agent_contracts.certification.records_io import load_records, write_records
from evaluation.spend_certification.pydantic_harness.certify_spend import (
    ADAPTER,
    ADAPTER_VERSION,
    CertifySpend,
)


def _usage(cost: str | None = None, tokens: int = 100, unmeasured: int = 0) -> RequestUsage:
    return RequestUsage(
        input_tokens=0,
        output_tokens=tokens,
        cost=None if cost is None else Decimal(cost),
        unmeasured_requests=unmeasured,
    )


async def _run(limits: dict[str, Any], reply: RequestUsage, calls: int, fail: bool) -> CertifySpend:
    """A parent whose tool asks a worker ``calls`` times in parallel; the second call may fail."""
    started = 0

    async def child(messages: list[Any], info: Any) -> ModelResponse:
        nonlocal started
        started += 1
        turn = started
        await asyncio.sleep(0.02 * turn)
        if fail and turn == 2:
            raise RuntimeError("provider error")
        return ModelResponse(parts=[TextPart("done")], usage=reply)

    async def parent(messages: list[Any], info: Any) -> ModelResponse:
        answered = any(isinstance(p, ToolReturnPart) for m in messages for p in m.parts)
        parts: list[Any] = (
            [TextPart("ok")] if answered else [ToolCallPart("ask", {}) for _ in range(calls)]
        )
        return ModelResponse(parts=parts, usage=RequestUsage(input_tokens=1, output_tokens=0))

    worker = Agent(FunctionModel(child, model_name="sim"))
    certify = CertifySpend("arm", "task")
    agent = Agent(FunctionModel(parent, model_name="sim"), capabilities=[certify])

    @agent.tool
    async def ask(ctx) -> str:  # type: ignore[no-untyped-def]
        result = await worker.run("x", usage=ctx.usage, usage_limits=ctx.usage_limits)
        return result.output

    with contextlib.suppress(UsageLimitExceeded, RuntimeError):
        await agent.run("go", usage_limits=UsageLimits(request_limit=None, **limits))
    return certify


@pytest.mark.parametrize(
    ("limits", "reply", "calls", "fail", "verdict", "label"),
    [
        pytest.param(
            {"total_tokens_limit": 500}, _usage(), 1, False, "certified", None, id="within"
        ),
        pytest.param(
            {"total_tokens_limit": 500},
            _usage(),
            4,
            True,
            "unverifiable",
            None,
            id="error-in-flight",
        ),
        pytest.param(
            {"cost_limit": Decimal(1)},
            _usage("1.5"),
            1,
            False,
            "violated",
            "stopped late",
            id="over-cost",
        ),
        pytest.param(
            {"cost_limit": Decimal(2)}, _usage("1.5"), 1, False, "certified", None, id="within-cost"
        ),
        pytest.param(
            {"cost_limit": Decimal(2)}, _usage(), 1, False, "unverifiable", None, id="cost-unknown"
        ),
        pytest.param(
            {"total_tokens_limit": 500},
            _usage(tokens=0, unmeasured=1),
            1,
            False,
            "unverifiable",
            None,
            id="reply-without-usage",
        ),
        pytest.param(
            {"output_tokens_limit": 500},
            _usage(),
            1,
            False,
            "unverifiable",
            None,
            id="output-limit",
        ),
    ],
)
def test_verdict(tmp_path, limits, reply, calls, fail, verdict, label) -> None:
    certify = asyncio.run(_run(limits, reply, calls, fail))
    assert len(certify.records) == 1
    path = tmp_path / "runs.jsonl"
    write_records(path, certify.records, adapter=ADAPTER, adapter_version=ADAPTER_VERSION)
    report = certify_runs(
        load_records(path), CertificationConfig(attempt="last", missing="as_failure")
    )
    (certificate,) = report.certificates
    assert certificate.verdict.value == verdict
    assert (certificate.label.value if certificate.label else None) == label

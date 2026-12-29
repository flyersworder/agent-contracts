"""Eight simulated runs under 2,000 tokens, recorded by ``CertifySpend`` and certified.

    python -m evaluation.spend_certification.pydantic_harness.demo [--repeats 20]

Four runs delegate to one sub-agent and four to eight parallel ones. The models
are simulated, so nothing is paid for and what was really spent is known.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import tempfile
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

import contextlib

from pydantic_ai import Agent
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.usage import RequestUsage, UsageLimits
from pydantic_ai_harness import SubAgent, SubAgents

from agent_contracts.certification import CertificationConfig, certify_runs
from agent_contracts.certification.records_io import load_records, write_records

from .certify_spend import ADAPTER, ADAPTER_VERSION, CertifySpend

if TYPE_CHECKING:
    from agent_contracts.certification.model import RunRecord

INPUT, OUTPUT, LIMIT = 20, 100, 2000
TASKS = {"easy": 1, "medium": 2, "hard": 3, "harder": 4}  # tool calls per sub-agent


def _tool_results(messages: list[Any]) -> int:
    return sum(isinstance(p, ToolReturnPart) for m in messages for p in m.parts)


async def run(arm: str, task: str, agents: int, steps: int, repeat: int) -> tuple[RunRecord, int]:
    """One run: its record, and the tokens the simulated models really used."""
    spent = 0

    async def child(messages: list[Any], info: Any) -> ModelResponse:
        nonlocal spent
        spent += INPUT + OUTPUT
        await asyncio.sleep(0.02)
        more = _tool_results(messages) < steps
        return ModelResponse(
            parts=[ToolCallPart("work", {}) if more else TextPart("done")],
            usage=RequestUsage(input_tokens=INPUT, output_tokens=OUTPUT),
        )

    async def parent(messages: list[Any], info: Any) -> ModelResponse:
        nonlocal spent
        spent += 1
        parts: list[Any] = [TextPart("ok")]
        if not _tool_results(messages):
            parts = [
                ToolCallPart("delegate_task", {"agent_name": "worker", "task": str(i)})
                for i in range(agents)
            ]
        return ModelResponse(parts=parts, usage=RequestUsage(input_tokens=1, output_tokens=0))

    worker = Agent(FunctionModel(child, model_name="sim"), name="worker", description="Works.")

    @worker.tool_plain
    async def work() -> str:
        return "ok"

    certify = CertifySpend(arm, task, repeat=str(repeat))
    agent = Agent(
        FunctionModel(parent, model_name="sim"),
        capabilities=[certify, SubAgents(agents=[SubAgent(worker)])],
    )
    limits = UsageLimits(request_limit=None, total_tokens_limit=LIMIT)
    with contextlib.suppress(UsageLimitExceeded):
        await agent.run("go", usage_limits=limits)
    await asyncio.sleep(0.05)  # nothing arrives late
    return certify.records[0], spent


async def main(repeats: int) -> None:
    runs = [
        await run(arm, task, agents, steps * (3 if agents == 1 else 1), repeat)
        for repeat in range(repeats)
        for task, steps in TASKS.items()
        for arm, agents in (("one-agent", 1), ("eight-agents", 8))
    ]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "runs.jsonl"
        write_records(path, [r for r, _ in runs], adapter=ADAPTER, adapter_version=ADAPTER_VERSION)
        report = certify_runs(
            load_records(path), CertificationConfig(attempt="last", missing="as_failure")
        )
    spent = {record.run_id: true for record, true in runs}
    verdicts: Counter[tuple[str, str]] = Counter()
    missed = []
    for c in sorted(report.certificates, key=lambda c: c.record.run_id):
        recorded, true = c.record.consumption.tokens or 0, spent[c.record.run_id]
        verdict = c.verdict.value + (f" ({c.label.value})" if c.label else "")
        verdicts[c.record.arm, verdict] += 1
        if c.record.stops:
            missed.append(1 - recorded / true)
        if repeats == 1:
            print(f"{c.record.run_id:24} recorded {recorded:5}  really used {true:5}  {verdict}")
    for (arm, verdict), n in sorted(verdicts.items()):
        print(f"{arm}: {n} {verdict}")
    if missed:
        print(f"stopped runs miss {min(missed):.0%} to {max(missed):.0%} of the tokens used")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=1)
    asyncio.run(main(parser.parse_args().repeats))

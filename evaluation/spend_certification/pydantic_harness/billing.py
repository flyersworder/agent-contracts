"""What does a provider bill for replies that a usage limit cancelled?

    OPENROUTER_API_KEY=... python -m evaluation.spend_certification.pydantic_harness.billing Doubleword

Four real sub-agent requests through OpenRouter, three of them cancelled when the
first reply crosses the limit. Costs well under one cent. See README.md for the
two results of 24 December 2026.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import sys
from typing import Any

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

import httpx2 as httpx
from pydantic_ai import Agent
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.usage import RequestUsage, RunUsage, UsageLimits
from pydantic_ai_harness import SubAgent, SubAgents

API = "https://openrouter.ai/api/v1"
MODEL = "deepseek/deepseek-v4.1-flash-1214"
TASKS = ["Write a 500-word essay about the number 3."] + [
    f"Write a 900-word essay about the number {n}." for n in (7, 8, 9)
]


async def main(provider: str) -> None:
    key = os.environ["OPENROUTER_API_KEY"]
    generations: list[str] = []

    async def on_response(response: Any) -> None:
        generations.append(response.headers.get("x-generation-id"))

    http = httpx.AsyncClient(timeout=60, event_hooks={"response": [on_response]})
    model = OpenAIChatModel(
        MODEL, provider=OpenAIProvider(base_url=API, api_key=key, http_client=http)
    )
    routing = {"order": [provider], "allow_fallbacks": False}
    worker = Agent(
        model,
        name="worker",
        description="Writes.",
        model_settings={
            "max_tokens": 1500,
            "extra_body": {"provider": routing, "reasoning": {"effort": "low"}},
        },
    )

    async def parent(messages: list[Any], info: Any) -> ModelResponse:
        calls = [ToolCallPart("delegate_task", {"agent_name": "worker", "task": t}) for t in TASKS]
        return ModelResponse(parts=calls, usage=RequestUsage(input_tokens=1, output_tokens=0))

    agent = Agent(FunctionModel(parent), capabilities=[SubAgents(agents=[SubAgent(worker)])])
    usage = RunUsage()
    limits = UsageLimits(total_tokens_limit=300)
    with contextlib.suppress(UsageLimitExceeded):
        await asyncio.wait_for(agent.run("go", usage=usage, usage_limits=limits), 50)
    print(f"recorded: requests={usage.requests} tokens={usage.total_tokens}")

    await asyncio.sleep(25)  # the bill appears a little later
    headers = {"Authorization": f"Bearer {key}"}
    async with httpx.AsyncClient(timeout=20, headers=headers) as client:
        for generation in generations:
            reply = await client.get(f"{API}/generation", params={"id": generation})
            data = reply.json().get("data", {})
            fields = ("provider_name", "cancelled", "finish_reason", "total_cost")
            print({k: data.get(k) for k in fields})


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))

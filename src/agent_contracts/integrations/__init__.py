"""Integration modules for various LLM and agent frameworks.

This module contains adapters for popular frameworks and LLM providers.
"""

import typing as _typing
from collections.abc import Callable as _Callable

from agent_contracts.core.wrapper import ContractViolationError

if _typing.TYPE_CHECKING:
    from agent_contracts.integrations.causalchamber import (
        CAUSAL_CHAMBER_AVAILABLE,
        ContractedChamberAgent,
        create_contracted_chamber_agent,
    )
    from agent_contracts.integrations.claude_agent_sdk import (
        CLAUDE_AGENT_SDK_AVAILABLE,
        ContractedClaudeAgent,
    )
    from agent_contracts.integrations.google_adk import (
        GOOGLE_ADK_AVAILABLE,
        ContractedAdkAgent,
        ContractedAdkMultiAgent,
        DelegatingAdkAgent,
        create_contracted_adk_agent,
    )
    from agent_contracts.integrations.langchain import (
        ContractedChain,
        ContractedChainLLM,
        create_contracted_chain,
    )
    from agent_contracts.integrations.langgraph import (
        ContractedGraph,
        create_contracted_graph,
    )
    from agent_contracts.integrations.litellm_wrapper import ContractedLLM

    LANGCHAIN_AVAILABLE: bool
    LANGGRAPH_AVAILABLE: bool
    LITELLM_AVAILABLE: bool
    LangChainContractedLLM = ContractedChainLLM


# Optional integrations load lazily, on first attribute access, so importing
# the core library loads no integration SDK (some, e.g. ``causalchamber``,
# touch the network on import). Each loader reproduces the former eager
# ``try/except ImportError`` block and returns every name that block bound;
# ``__getattr__`` caches them in the module globals.


def _load_litellm() -> dict[str, object]:
    try:
        from agent_contracts.integrations.litellm_wrapper import ContractedLLM

        return {"LITELLM_AVAILABLE": True, "ContractedLLM": ContractedLLM}
    except ImportError:
        return {"LITELLM_AVAILABLE": False, "ContractedLLM": None}


def _load_langchain() -> dict[str, object]:
    try:
        from agent_contracts.integrations.langchain import (
            ContractedChain,
            ContractedChainLLM,
            create_contracted_chain,
        )

        return {
            "LANGCHAIN_AVAILABLE": True,
            "ContractedChain": ContractedChain,
            "ContractedChainLLM": ContractedChainLLM,
            # Backward-compat alias (pre-1.0)
            "LangChainContractedLLM": ContractedChainLLM,
            "create_contracted_chain": create_contracted_chain,
        }
    except ImportError:
        return {
            "LANGCHAIN_AVAILABLE": False,
            "ContractedChain": None,
            "ContractedChainLLM": None,
            "LangChainContractedLLM": None,
            "create_contracted_chain": None,
        }


def _load_langgraph() -> dict[str, object]:
    try:
        from agent_contracts.integrations.langgraph import (
            ContractedGraph,
            create_contracted_graph,
        )

        return {
            "LANGGRAPH_AVAILABLE": True,
            "ContractedGraph": ContractedGraph,
            "create_contracted_graph": create_contracted_graph,
        }
    except ImportError:
        return {
            "LANGGRAPH_AVAILABLE": False,
            "ContractedGraph": None,
            "create_contracted_graph": None,
        }


def _load_google_adk() -> dict[str, object]:
    try:
        from agent_contracts.integrations.google_adk import (
            GOOGLE_ADK_AVAILABLE,
            ContractedAdkAgent,
            ContractedAdkMultiAgent,
            DelegatingAdkAgent,
            create_contracted_adk_agent,
        )

        # Re-check: the module may load but google.adk may not be available
        if not GOOGLE_ADK_AVAILABLE:
            raise ImportError("google-adk not installed")
        return {
            "GOOGLE_ADK_AVAILABLE": GOOGLE_ADK_AVAILABLE,
            "ContractedAdkAgent": ContractedAdkAgent,
            "ContractedAdkMultiAgent": ContractedAdkMultiAgent,
            "DelegatingAdkAgent": DelegatingAdkAgent,
            "create_contracted_adk_agent": create_contracted_adk_agent,
        }
    except ImportError:
        return {
            "GOOGLE_ADK_AVAILABLE": False,
            "ContractedAdkAgent": None,
            "ContractedAdkMultiAgent": None,
            "DelegatingAdkAgent": None,
            "create_contracted_adk_agent": None,
        }


def _load_claude_agent_sdk() -> dict[str, object]:
    try:
        from agent_contracts.integrations.claude_agent_sdk import (
            CLAUDE_AGENT_SDK_AVAILABLE,
            ContractedClaudeAgent,
        )

        if not CLAUDE_AGENT_SDK_AVAILABLE:
            raise ImportError("claude-agent-sdk not installed")
        return {
            "CLAUDE_AGENT_SDK_AVAILABLE": CLAUDE_AGENT_SDK_AVAILABLE,
            "ContractedClaudeAgent": ContractedClaudeAgent,
        }
    except ImportError:
        return {
            "CLAUDE_AGENT_SDK_AVAILABLE": False,
            "ContractedClaudeAgent": None,
        }


def _load_causalchamber() -> dict[str, object]:
    # M1 stub: see docs/causal_chamber_M1_decisions.md section 2.1
    try:
        from agent_contracts.integrations.causalchamber import (
            CAUSAL_CHAMBER_AVAILABLE,
            ContractedChamberAgent,
            create_contracted_chamber_agent,
        )

        if not CAUSAL_CHAMBER_AVAILABLE:
            raise ImportError("causalchamber not installed")
        return {
            "CAUSAL_CHAMBER_AVAILABLE": CAUSAL_CHAMBER_AVAILABLE,
            "ContractedChamberAgent": ContractedChamberAgent,
            "create_contracted_chamber_agent": create_contracted_chamber_agent,
        }
    except ImportError:
        return {
            "CAUSAL_CHAMBER_AVAILABLE": False,
            "ContractedChamberAgent": None,
            "create_contracted_chamber_agent": None,
        }


_LOADERS: dict[str, _Callable[[], dict[str, object]]] = {
    "LITELLM_AVAILABLE": _load_litellm,
    "ContractedLLM": _load_litellm,
    "LANGCHAIN_AVAILABLE": _load_langchain,
    "ContractedChain": _load_langchain,
    "ContractedChainLLM": _load_langchain,
    "LangChainContractedLLM": _load_langchain,
    "create_contracted_chain": _load_langchain,
    "LANGGRAPH_AVAILABLE": _load_langgraph,
    "ContractedGraph": _load_langgraph,
    "create_contracted_graph": _load_langgraph,
    "GOOGLE_ADK_AVAILABLE": _load_google_adk,
    "ContractedAdkAgent": _load_google_adk,
    "ContractedAdkMultiAgent": _load_google_adk,
    "DelegatingAdkAgent": _load_google_adk,
    "create_contracted_adk_agent": _load_google_adk,
    "CLAUDE_AGENT_SDK_AVAILABLE": _load_claude_agent_sdk,
    "ContractedClaudeAgent": _load_claude_agent_sdk,
    "CAUSAL_CHAMBER_AVAILABLE": _load_causalchamber,
    "ContractedChamberAgent": _load_causalchamber,
    "create_contracted_chamber_agent": _load_causalchamber,
}


def __getattr__(name: str) -> object:
    loader = _LOADERS.get(name)
    if loader is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    values = loader()
    globals().update(values)
    return values[name]


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LOADERS))


__all__ = [
    "CAUSAL_CHAMBER_AVAILABLE",
    "CLAUDE_AGENT_SDK_AVAILABLE",
    "GOOGLE_ADK_AVAILABLE",
    "LANGCHAIN_AVAILABLE",
    "LANGGRAPH_AVAILABLE",
    "LITELLM_AVAILABLE",
    "ContractViolationError",
    "ContractedAdkAgent",
    "ContractedAdkMultiAgent",
    "ContractedChain",
    "ContractedChainLLM",
    "ContractedChamberAgent",
    "ContractedClaudeAgent",
    "ContractedGraph",
    "ContractedLLM",
    "DelegatingAdkAgent",
    "LangChainContractedLLM",
    "create_contracted_adk_agent",
    "create_contracted_chain",
    "create_contracted_chamber_agent",
    "create_contracted_graph",
]

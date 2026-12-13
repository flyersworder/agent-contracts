"""Agent Contracts: A Resource-Bounded Optimization Framework for Autonomous AI Systems.

This package provides formal contracts for governing autonomous AI agents through
explicit resource constraints and temporal boundaries.
"""

__version__ = "0.5.0"
__author__ = "Qing Ye"
__license__ = "Apache-2.0"

import importlib as _importlib
import typing as _typing
from collections.abc import Callable as _Callable

# Core contract components
from agent_contracts.core.capabilities import (
    AgentSpec,
    Capabilities,
    CoordinationPattern,
    ExecutionConfig,
)
from agent_contracts.core.contract import (
    Contract,
    ContractMode,
    ContractState,
    DeadlineType,
    InputSpecification,
    OutputSpecification,
    ResourceConstraints,
    SuccessCriterion,
    TemporalConstraints,
    TerminationCondition,
)
from agent_contracts.core.delegation import (
    AllocationRecord,  # noqa: F401
    ConservationViolationError,  # noqa: F401
    ContractingCapability,
    DelegationSummary,  # noqa: F401
)

# Monitoring and enforcement
from agent_contracts.core.enforcement import (
    CheckContext,
    CheckHook,
    ContractEnforcer,
    EnforcementAction,  # noqa: F401
    EnforcementCallback,  # noqa: F401
    EnforcementEvent,
    HookResult,
)

# Execution engine
from agent_contracts.core.executor import ContractExecutionResult, ContractExecutor
from agent_contracts.core.monitor import (
    ResourceMonitor,
    ResourceUsage,
    TemporalMonitor,  # noqa: F401
    ViolationInfo,  # noqa: F401
)
from agent_contracts.core.planning import (
    ResourceAllocation,  # noqa: F401
    StrategyRecommendation,  # noqa: F401
    Task,  # noqa: F401
    TaskPriority,  # noqa: F401
    estimate_quality_cost_time,  # noqa: F401
    plan_resource_allocation,  # noqa: F401
    prioritize_tasks,  # noqa: F401
    recommend_strategy,  # noqa: F401
)
from agent_contracts.core.prompts import (
    estimate_prompt_tokens,  # noqa: F401
    generate_adaptive_instruction,  # noqa: F401
    generate_budget_prompt,  # noqa: F401
)
from agent_contracts.core.skillspec import SkillSpec
from agent_contracts.core.tokens import (
    CostEstimate,  # noqa: F401
    TokenCount,  # noqa: F401
    TokenCounter,  # noqa: F401
)
from agent_contracts.core.wrapper import (
    ContractAgent,
    ContractViolationError,
    ExecutionLog,
    ExecutionResult,
)

# Contract templates
from agent_contracts.templates import (
    CodeReviewContract,  # noqa: F401
    CustomerSupportContract,  # noqa: F401
    DataAnalysisContract,  # noqa: F401
    ResearchContract,  # noqa: F401
    get_template,  # noqa: F401
)

# Integrations are optional and load lazily on first attribute access, so
# importing agent_contracts loads no integration SDK and opens no socket.
# Each loader reproduces the former eager try/except ImportError block.
if _typing.TYPE_CHECKING:
    from agent_contracts.integrations.langchain import (
        ContractedChain,  # noqa: F401
        create_contracted_chain,  # noqa: F401
    )
    from agent_contracts.integrations.litellm_wrapper import ContractedLLM

    LANGCHAIN_AVAILABLE: bool
    LITELLM_AVAILABLE: bool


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
            create_contracted_chain,
        )

        return {
            "LANGCHAIN_AVAILABLE": True,
            "ContractedChain": ContractedChain,
            "create_contracted_chain": create_contracted_chain,
        }
    except ImportError:
        return {
            "LANGCHAIN_AVAILABLE": False,
            "ContractedChain": None,
            "create_contracted_chain": None,
        }


_LOADERS: dict[str, _Callable[[], dict[str, object]]] = {
    "LITELLM_AVAILABLE": _load_litellm,
    "ContractedLLM": _load_litellm,
    "LANGCHAIN_AVAILABLE": _load_langchain,
    "ContractedChain": _load_langchain,
    "create_contracted_chain": _load_langchain,
}


def __getattr__(name: str) -> object:
    if name == "integrations":  # reachable as an attribute, as it was when eager
        return _importlib.import_module("agent_contracts.integrations")
    loader = _LOADERS.get(name)
    if loader is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    values = loader()
    globals().update(values)
    return values[name]


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LOADERS) | {"integrations"})


__all__ = [
    "LITELLM_AVAILABLE",
    "AgentSpec",
    "Capabilities",
    "CheckContext",
    "CheckHook",
    "Contract",
    "ContractAgent",
    "ContractEnforcer",
    "ContractExecutionResult",
    "ContractExecutor",
    "ContractMode",
    "ContractState",
    "ContractViolationError",
    "ContractedLLM",
    "ContractingCapability",
    "CoordinationPattern",
    "DeadlineType",
    "EnforcementEvent",
    "ExecutionConfig",
    "ExecutionLog",
    "ExecutionResult",
    "HookResult",
    "InputSpecification",
    "OutputSpecification",
    "ResourceConstraints",
    "ResourceMonitor",
    "ResourceUsage",
    "SkillSpec",
    "SuccessCriterion",
    "TemporalConstraints",
    "TerminationCondition",
]

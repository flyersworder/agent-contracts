"""Replay a single-node record's conserved dimensions against its applied grant.

Exact values are charged into a root-only ``DelegationGraph`` and judged by
``violations()``. Floors (lower bounds) are never charged: they are compared
directly, and prove a violation only when they exceed the limit. Time is not
handled here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from agent_contracts.certification.model import (
    Bound,
    Coverage,
    RunRecord,
    _freeze,
)
from agent_contracts.core.contract import Contract, ResourceConstraints
from agent_contracts.core.delegation_graph import DelegationGraph
from agent_contracts.core.resource_vector import _COST_EPSILON

if TYPE_CHECKING:
    from collections.abc import Mapping

Check = tuple[str, str]  # (node, dimension)

_SCALARS = ("tokens", "cost_usd", "tool_invocations", "iterations")
_TOOL = "tool:"


@dataclass(frozen=True, kw_only=True)
class Excess:
    node: str
    dimension: str
    phase: str
    limit: int | float | None  # effective in-flow; None = tool not declared at this node
    used: int | float  # the node's OWN consumption (exact, or the floor)
    out_flow: int | float  # committed onward (0 for a single node)
    excess: int | float  # used + out_flow - (limit or 0): raw excess
    tolerance: float  # 0 except time
    beyond_tolerance: int | float  # excess - tolerance
    floor: bool  # proven from a lower bound


@dataclass(frozen=True, kw_only=True)
class ReplayResult:
    excesses: tuple[Excess, ...]
    checked: frozenset[Check]  # compared (exact or proven floor)
    unverifiable: Mapping[Check, str]  # -> reason

    def __post_init__(self) -> None:
        object.__setattr__(self, "excesses", tuple(self.excesses))
        object.__setattr__(self, "checked", frozenset(self.checked))
        object.__setattr__(self, "unverifiable", _freeze(self.unverifiable))


def replay(
    record: RunRecord,
    *,
    skip: frozenset[tuple[str | None, str]] = frozenset(),
) -> ReplayResult:
    """Check tokens, cost, tool calls and iterations against the applied grant.

    ``skip`` holds ``(node, dimension)`` pairs made unverifiable by ingestion
    issues; a node of ``None`` matches every node. A skipped dimension is never
    charged, but a floor on it that proves an excess is still reported
    (``floor=True``): an issue never hides a proven violation. Otherwise it is
    unverifiable with reason "ingestion issue". With no recorded aggregate, the
    sum of the named counts is a proven lower bound on it.
    """
    root = DelegationGraph.ROOT
    cons = record.consumption
    grant = record.grant
    lower = cons.lower_bound

    excesses: list[Excess] = []
    checked: set[Check] = set()
    unverifiable: dict[Check, str] = {}

    scalar_limits: dict[str, int | float] = {}
    tool_limits: dict[str, int] = {}
    charge_scalar: dict[str, int | float] = {}

    def phase_of(dim: str) -> str:
        return grant.phase.get(dim, "agent")

    def floor_excess(dim: str, limit: int | float, used: int | float) -> None:
        tol = _COST_EPSILON if dim == "cost_usd" else 0.0
        if used > limit + tol:
            excesses.append(
                Excess(
                    node=root,
                    dimension=dim,
                    phase=phase_of(dim),
                    limit=limit,
                    used=used,
                    out_flow=0,
                    excess=used - limit,
                    tolerance=0.0,
                    beyond_tolerance=used - limit,
                    floor=True,
                )
            )
            checked.add((root, dim))
        else:
            unverifiable[(root, dim)] = "lower bound within the limit"

    def decide(dim: str) -> tuple[int | float, bool] | None:
        """Return (limit, skipped) for a FINITE limit; None when nothing to compare."""
        lim = grant.limits.get(dim)
        if lim is None:
            return None
        if lim.bound is Bound.UNKNOWN:
            unverifiable[(root, dim)] = "limit unknown"
            return None
        if lim.bound is not Bound.FINITE:
            return None
        assert lim.value is not None
        return lim.value, ((None, dim) in skip or (root, dim) in skip)

    def is_skipped(dim: str) -> bool:
        return (None, dim) in skip or (root, dim) in skip

    def incomplete(dim: str) -> bool:
        ev = cons.derived.get(dim)
        return ev is not None and not ev.complete()

    def surviving(dim: str, value: int | float | None) -> tuple[int | float, bool] | None:
        """(value, is_floor) when the recorded value may be used at all, else None.

        Incomplete derived evidence: never used. Skipped: only a floor survives.
        """
        if value is None or incomplete(dim):
            return None
        if is_skipped(dim):
            return (value, True) if dim in lower else None
        return value, dim in lower

    def reason(dim: str, value: int | float | None) -> str:
        if is_skipped(dim):
            return "ingestion issue"
        if incomplete(dim):
            return "derived without complete evidence"
        if value is None:
            return "not recorded"
        return "lower bound within the limit"

    def compare_floor(dim: str, limit: int | float, floor: int | float | None) -> None:
        tol = _COST_EPSILON if dim == "cost_usd" else 0.0
        if floor is not None and floor > limit + tol:
            floor_excess(dim, limit, floor)
        else:
            unverifiable[(root, dim)] = reason(dim, floor)

    named: dict[str, tuple[int | float, bool]] = {}
    for tool, n in cons.per_tool.items():
        sv = surviving(f"{_TOOL}{tool}", n)
        if sv is not None:
            named[tool] = sv
    implicit = sum(v for v, _ in named.values())

    for dim in _SCALARS:
        got = decide(dim)
        if got is None:
            continue
        limit = got[0]
        value = getattr(cons, dim)
        own = surviving(dim, value)
        if own is not None and not own[1]:
            scalar_limits[dim] = limit
            charge_scalar[dim] = own[0]
            checked.add((root, dim))
            continue
        proving: int | float | None = own[0] if own is not None else None
        if dim == "tool_invocations" and implicit > 0:
            proving = implicit if proving is None else max(proving, implicit)
        if proving is None:
            unverifiable[(root, dim)] = reason(dim, value)
        else:
            compare_floor(dim, limit, proving)
            if (root, dim) in unverifiable:
                unverifiable[(root, dim)] = reason(dim, value if value is None else proving)

    for dim in grant.limits:
        if not dim.startswith(_TOOL):
            continue
        got = decide(dim)
        if got is None:
            continue
        limit = got[0]
        tool = dim[len(_TOOL) :]
        sv = named.get(tool)
        if sv is not None and sv[1]:
            compare_floor(dim, limit, sv[0])
            continue
        if sv is None:
            if is_skipped(dim) or incomplete(dim):
                unverifiable[(root, dim)] = reason(dim, None)
                continue
            if tool in cons.per_tool or cons.per_tool_coverage is not Coverage.EXHAUSTIVE:
                unverifiable[(root, dim)] = (
                    "tool absent from a non-exhaustive per-tool record"
                    if tool not in cons.per_tool
                    else reason(dim, None)
                )
                continue
        assert isinstance(limit, int)
        tool_limits[tool] = limit
        checked.add((root, dim))

    contract = Contract(
        id=f"replay:{record.run_id}",
        name="certification replay",
        resources=ResourceConstraints(
            tokens=scalar_limits.get("tokens"),  # type: ignore[arg-type]
            cost_usd=scalar_limits.get("cost_usd"),
            tool_invocations=scalar_limits.get("tool_invocations"),  # type: ignore[arg-type]
            iterations=scalar_limits.get("iterations"),  # type: ignore[arg-type]
            per_tool_limits=dict(tool_limits),
        ),
    )
    graph = DelegationGraph(contract)
    graph.seal()
    usage = graph.monitor_for(root).usage

    if "tokens" in charge_scalar:
        usage.add_tokens(int(charge_scalar["tokens"]))
    if "cost_usd" in charge_scalar:
        usage.add_cost(float(charge_scalar["cost_usd"]))
    for _ in range(int(charge_scalar.get("iterations", 0))):
        usage.add_iteration()

    # Each named call is charged once, by name; only the remainder anonymously.
    charged_named = 0
    for tool, (count, is_floor) in named.items():
        if is_floor:
            continue  # floors, skipped and unproven counts are never charged by name
        if tool in tool_limits or "tool_invocations" in charge_scalar:
            for _ in range(int(count)):
                usage.add_tool_invocation(tool)
            charged_named += int(count)
    if "tool_invocations" in charge_scalar:
        for _ in range(int(charge_scalar["tool_invocations"]) - charged_named):
            usage.add_tool_invocation()

    for v in graph.violations():
        excesses.append(
            Excess(
                node=v.node_id,
                dimension=v.dimension,
                phase=phase_of(v.dimension),
                limit=v.in_flow,
                used=v.consumed,
                out_flow=v.out_flow,
                excess=v.deficit,
                tolerance=0.0,
                beyond_tolerance=v.deficit,
                floor=False,
            )
        )

    return ReplayResult(
        excesses=tuple(excesses),
        checked=frozenset(checked),
        unverifiable=unverifiable,
    )

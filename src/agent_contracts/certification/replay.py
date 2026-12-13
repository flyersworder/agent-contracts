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

    def skipped_floor(dim: str, limit: int | float, floor: int | float | None) -> None:
        """A skipped dimension still reports a floor that proves an excess."""
        tol = _COST_EPSILON if dim == "cost_usd" else 0.0
        if floor is not None and floor > limit + tol:
            floor_excess(dim, limit, floor)
        else:
            unverifiable[(root, dim)] = "ingestion issue"

    def incomplete(dim: str) -> bool:
        ev = cons.derived.get(dim)
        return ev is not None and not ev.complete()

    # Tools whose count must not be charged by name (incomplete derived evidence).
    uncharged: set[str] = set()
    for dim in cons.derived:
        if dim.startswith(_TOOL) and incomplete(dim):
            uncharged.add(dim[len(_TOOL) :])

    for dim in _SCALARS:
        got = decide(dim)
        if got is None:
            continue
        limit, skipped = got
        value = getattr(cons, dim)
        floor_value: int | float | None = value if dim in lower else None
        if dim == "tool_invocations" and value is None:
            # Named counts are a proven lower bound on the aggregate.
            implicit = sum(n for t, n in cons.per_tool.items() if t not in uncharged)
            floor_value = implicit if implicit > 0 else None
        if skipped:
            skipped_floor(dim, limit, floor_value)
        elif incomplete(dim):
            unverifiable[(root, dim)] = "derived without complete evidence"
        elif value is None:
            if floor_value is not None and floor_value > limit:
                floor_excess(dim, limit, floor_value)
            else:
                unverifiable[(root, dim)] = "not recorded"
        elif dim in lower:
            floor_excess(dim, limit, value)
        else:
            scalar_limits[dim] = limit
            charge_scalar[dim] = value
            checked.add((root, dim))

    for dim in grant.limits:
        if not dim.startswith(_TOOL):
            continue
        got = decide(dim)
        if got is None:
            continue
        limit, skipped = got
        tool = dim[len(_TOOL) :]
        n = cons.per_tool.get(tool)
        if skipped:
            uncharged.add(tool)
            skipped_floor(dim, limit, n if dim in lower else None)
            continue
        if incomplete(dim):
            unverifiable[(root, dim)] = "derived without complete evidence"
            continue
        if n is not None:
            if dim in lower:
                floor_excess(dim, limit, n)
                continue
        elif cons.per_tool_coverage is not Coverage.EXHAUSTIVE:
            unverifiable[(root, dim)] = "tool absent from a non-exhaustive per-tool record"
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
    for tool, n in cons.per_tool.items():
        if f"{_TOOL}{tool}" in lower or tool in uncharged:
            continue  # floors and unproven counts are never charged by name
        if tool in tool_limits or "tool_invocations" in charge_scalar:
            for _ in range(n):
                usage.add_tool_invocation(tool)
            charged_named += n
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

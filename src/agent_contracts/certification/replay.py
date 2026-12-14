"""Replay a record's conserved dimensions through a ``DelegationGraph``.

A single-node record is a root-only graph; a record with a ``GraphSpec`` is a
static sealed DAG whose edges are allocated in topological order. Both go
through one per-node evaluator (:func:`_plan_node`), which applies the same
usability rule at every (node, dimension) pair. Exact values are charged into
the graph and judged by ``violations()``. Floors (lower bounds) are never
charged: they are compared directly, including the node's out-flow, and prove a
violation only when they exceed the in-flow. Time is not handled here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from agent_contracts.certification.canonical import OMIT_IF_DEFAULT
from agent_contracts.certification.model import (
    CONSERVED_SCALARS,
    Bound,
    Consumption,
    Coverage,
    Grant,
    IngestionIssue,
    RunRecord,
    _freeze,
)
from agent_contracts.core.contract import Contract, ResourceConstraints
from agent_contracts.core.delegation import ConservationViolationError
from agent_contracts.core.delegation_graph import CycleError, DelegationGraph, GraphLintError
from agent_contracts.core.resource_vector import _COST_EPSILON, ResourceVector, _le

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping


Check = tuple[str, str]  # (node, dimension)

_SCALARS = CONSERVED_SCALARS
_TOOL = "tool:"
ANY_TOOL = "tool:*"  # pseudo-dimension: undeclared tool use at a non-root node
HISTORY_REASON = "dynamic graph history not supported in v1"
MALFORMED_REASON = "malformed delegation graph"
UNATTRIBUTED_REASON = "unattributed flow violation"
_WITHIN = "lower bound within the limit"
OUT_FLOW_FLOOR_REASON = "an out-edge omits this dimension: out-flow is only a lower bound"
# The target of an edge omitting a dimension: its in-flow is unknown, and the
# edge is an ingestion issue there (see graph_issues), so this is its reason.
MISSING_ALLOCATION_REASON = "ingestion issue"
_ROOT = DelegationGraph.ROOT
_ALLOC_ERRORS = (KeyError, ValueError, TypeError, CycleError, GraphLintError)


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
    # "run": the run-boundary check, where ``used`` bounds the WHOLE run's spend
    # (not the root's own) and ``limit`` is the root grant. Omitted from the
    # canonical form while "node", so a node excess renders as it always has.
    scope: str = field(default="node", metadata={OMIT_IF_DEFAULT: True})


@dataclass(frozen=True, kw_only=True)
class ReplayResult:
    excesses: tuple[Excess, ...]
    checked: frozenset[Check]  # compared (exact or proven floor)
    unverifiable: Mapping[Check, str]  # -> reason

    def __post_init__(self) -> None:
        object.__setattr__(self, "excesses", tuple(self.excesses))
        object.__setattr__(self, "checked", frozenset(self.checked))
        object.__setattr__(self, "unverifiable", _freeze(self.unverifiable))


# ---------------------------------------------------------------- per-node evaluator


@dataclass(frozen=True, kw_only=True)
class _Budget:
    """What one node is judged against.

    ``limits`` maps a dimension to its in-flow; ``None`` marks a tool the node
    was never granted (zero at a non-root node). ``unknown`` dimensions are
    unverifiable with "limit unknown". ``tools`` orders the tool dimensions to
    consider (limited or unknown). On a ``floor_out`` dimension the node's
    out-flow is only a lower bound (an out-edge omits it, so the replay stated
    an explicit 0): its own value is never charged, only compared as a floor.
    """

    limits: Mapping[str, int | float | None]
    unknown: frozenset[str]
    tools: tuple[str, ...]
    out_flow: Mapping[str, int | float]
    is_root: bool
    tools_applicable: bool  # False when no tool is applicable at the root (see _tools_applicable)
    floor_out: frozenset[str] = frozenset()  # out-flow only a floor: an out-edge omits the dim
    # An in-edge omits the dim: the in-flow is unknown, so no comparison of any
    # kind (exact or floor) may use the placeholder 0 the replay stated for it.
    unknown_in: frozenset[str] = frozenset()


@dataclass
class _Plan:
    charge_scalar: dict[str, int | float] = field(default_factory=dict)
    named: dict[str, tuple[int | float, bool]] = field(default_factory=dict)
    exact: set[str] = field(default_factory=set)  # dims judged by violations()
    checked: set[str] = field(default_factory=set)
    unverifiable: dict[str, str] = field(default_factory=dict)
    floor_excesses: list[Excess] = field(default_factory=list)


def _plan_node(
    node: str,
    cons: Consumption,
    budget: _Budget,
    skipped: Callable[[str], bool],
    phase_of: Callable[[str], str],
) -> _Plan:
    """Apply the usability rule to every dimension of one node.

    An incomplete-derived value is never used. On a skipped (issue-targeted)
    dimension only a usable floor survives, and it may still prove an excess.
    With no usable aggregate, the sum of the usable named counts is a proven
    lower bound on it; a non-authoritative aggregate proves an excess with
    ``max(own floor, implicit sum)``.
    """
    plan = _Plan()
    lower = cons.lower_bound

    def incomplete(dim: str) -> bool:
        ev = cons.derived.get(dim)
        return ev is not None and not ev.complete()

    def surviving(dim: str, value: int | float | None) -> tuple[int | float, bool] | None:
        """(value, is_floor) when the recorded value may be used at all, else None."""
        if value is None or incomplete(dim):
            return None
        if skipped(dim):
            return (value, True) if dim in lower else None
        return value, dim in lower

    def reason(dim: str, value: int | float | None) -> str:
        if skipped(dim):
            return "ingestion issue"
        if incomplete(dim):
            return "derived without complete evidence"
        if value is None:
            return "not recorded"
        return _WITHIN

    def decide(dim: str) -> tuple[int | float | None] | None:
        """(limit,) when the dimension is checked at this node; None otherwise."""
        if dim in budget.unknown:
            plan.unverifiable[dim] = "limit unknown"
            return None
        if dim in budget.unknown_in:
            plan.unverifiable[dim] = MISSING_ALLOCATION_REASON
            return None
        if dim not in budget.limits:
            return None
        return (budget.limits[dim],)

    def compare_floor(dim: str, limit: int | float | None, floor: int | float | None) -> None:
        out = budget.out_flow.get(dim, 0)
        cap = 0 if limit is None else limit
        if floor is None:
            return
        # The floor plus the out-flow can round past 2**53 even when each is
        # representable: decide on the exact sum whenever an int takes part.
        # Two floats keep Python's float sum, so their path is unchanged.
        committed = _decision_sum([floor, out], cap)
        if not _exact_le(committed, cap, _COST_EPSILON if dim == "cost_usd" else 0.0):
            over = _display(_exact_sub(committed, cap), floor, out, cap)
            plan.floor_excesses.append(
                Excess(
                    node=node,
                    dimension=dim,
                    phase=phase_of(dim),
                    limit=limit,
                    used=floor,
                    out_flow=out,
                    excess=over,
                    tolerance=0.0,
                    beyond_tolerance=over,
                    floor=True,
                )
            )
            plan.checked.add(dim)
        else:
            plan.unverifiable[dim] = reason(dim, floor)

    for tool, n in cons.per_tool.items():
        sv = surviving(f"{_TOOL}{tool}", n)
        if sv is not None:
            plan.named[tool] = sv
    implicit = sum(v for v, _ in plan.named.values())

    for dim in _SCALARS:
        got = decide(dim)
        if got is None:
            continue
        limit = got[0]
        value = getattr(cons, dim)
        own = surviving(dim, value)
        if own is not None and not own[1] and dim not in budget.floor_out:
            plan.charge_scalar[dim] = own[0]
            plan.exact.add(dim)
            plan.checked.add(dim)
            continue
        proving: int | float | None = own[0] if own is not None else None
        if dim == "tool_invocations" and implicit > 0:
            proving = implicit if proving is None else max(proving, implicit)
        if proving is None:
            plan.unverifiable[dim] = reason(dim, value)
        else:
            compare_floor(dim, limit, proving)
            if dim in plan.unverifiable:
                plan.unverifiable[dim] = reason(dim, value if value is None else proving)
                if dim in budget.floor_out and plan.unverifiable[dim] == _WITHIN:
                    plan.unverifiable[dim] = OUT_FLOW_FLOOR_REASON

    for dim in budget.tools:
        got = decide(dim)
        if got is None:
            continue
        limit = got[0]
        tool = dim[len(_TOOL) :]
        sv = plan.named.get(tool)
        if sv is not None and sv[1]:
            compare_floor(dim, limit, sv[0])
            continue
        if sv is None:
            if skipped(dim) or incomplete(dim):
                plan.unverifiable[dim] = reason(dim, None)
                continue
            if tool in cons.per_tool or cons.per_tool_coverage is not Coverage.EXHAUSTIVE:
                plan.unverifiable[dim] = (
                    "tool absent from a non-exhaustive per-tool record"
                    if tool not in cons.per_tool
                    else reason(dim, None)
                )
                continue
        plan.exact.add(dim)
        plan.checked.add(dim)

    if (
        not budget.is_root
        and budget.tools_applicable
        and cons.per_tool_coverage is not Coverage.EXHAUSTIVE
    ):
        # Only a usable EXACT zero says no tool ran (or exhaustive coverage,
        # excluded above). A floor of 0 is no evidence: the use is unknown.
        positive = any(n > 0 for n in cons.per_tool.values())
        if positive or surviving("tool_invocations", cons.tool_invocations) != (0, False):
            plan.unverifiable[ANY_TOOL] = (
                "tool use at a non-root node without an exhaustive per-tool record"
            )
    return plan


def _charge(graph: DelegationGraph, node: str, plan: _Plan) -> None:
    """Charge a node's exact values; each named call once, by name.

    The counters are set in bulk on the node's fresh monitor, so replay is
    O(nodes + named tools) however large a recorded count is.
    """
    usage = graph.monitor_for(node).usage
    if "tokens" in plan.charge_scalar:
        usage.add_tokens(int(plan.charge_scalar["tokens"]))
    if "cost_usd" in plan.charge_scalar:
        # Never cast to float, and start from the int zero: a fresh monitor holds
        # 0.0, and 0.0 + n rounds an int cost above 2**53.
        usage.cost_usd = 0
        usage.add_cost(plan.charge_scalar["cost_usd"])
    usage.iterations += int(plan.charge_scalar.get("iterations", 0))
    aggregate = "tool_invocations" in plan.exact
    charged_named = 0
    for tool, (count, is_floor) in plan.named.items():
        if is_floor:
            continue  # floors, skipped and unproven counts are never charged by name
        if f"{_TOOL}{tool}" in plan.exact or aggregate:
            usage.tool_usage_by_name[tool] = usage.tool_usage_by_name.get(tool, 0) + int(count)
            usage.tool_invocations += int(count)
            charged_named += int(count)
    if aggregate:
        rest = int(plan.charge_scalar["tool_invocations"]) - charged_named
        usage.tool_invocations += max(0, rest)


# ---------------------------------------------------------------- graph construction


def _root_contract(record: RunRecord) -> Contract:
    """The applied grant's FINITE conserved limits; anything else unbounded."""
    grant = record.grant
    finite = {
        d: lim.value
        for d, lim in grant.limits.items()
        if lim.bound is Bound.FINITE and lim.value is not None
    }
    return Contract(
        id=f"replay:{record.run_id}",
        name="certification replay",
        resources=ResourceConstraints(
            tokens=finite.get("tokens"),  # type: ignore[arg-type]
            cost_usd=finite.get("cost_usd"),
            tool_invocations=finite.get("tool_invocations"),  # type: ignore[arg-type]
            iterations=finite.get("iterations"),  # type: ignore[arg-type]
            per_tool_limits={
                d[len(_TOOL) :]: int(v) for d, v in finite.items() if d.startswith(_TOOL)
            },
        ),
    )


def _bound(grant: Grant, dim: str) -> Bound | None:
    lim = grant.limits.get(dim)
    return None if lim is None else lim.bound


def _allocated(grant: Grant, dim: str) -> bool:
    """Edges carry a dimension unless the root marks it NOT_APPLICABLE or UNKNOWN.

    A named tool with no key at the root is applicable whenever tool use is
    judged at all (:func:`_tools_applicable`): the aggregate applies, or the
    root declares any ``tool:<name>``, which makes the per-tool regime active
    everywhere, so an undeclared tool at a non-root node is an excess. Only
    with a NOT_APPLICABLE aggregate and no root tool key are named tools
    neither allocated nor judged at any node.
    """
    bound = _bound(grant, dim)
    if bound is None and dim.startswith(_TOOL):
        return _tools_applicable(grant)
    return bound not in (Bound.NOT_APPLICABLE, Bound.UNKNOWN)


def _tools_applicable(grant: Grant) -> bool:
    """Tool use is judged at all: the aggregate applies, or the root declares a tool."""
    if _bound(grant, "tool_invocations") is not Bound.NOT_APPLICABLE:
        return True
    return any(
        d.startswith(_TOOL) and lim.bound is not Bound.NOT_APPLICABLE
        for d, lim in grant.limits.items()
    )


class _MalformedGraphError(Exception):
    """The graph cannot be built: a cycle, or allocate()/seal() rejected it."""


@dataclass
class _Built:
    graph: DelegationGraph | None
    error: str | None
    missing: list[tuple[str, str, str]]  # (source, target, scalar) an edge omits


def _topological(nodes: tuple[str, ...], edges: tuple[tuple[str, str, object], ...]) -> list[str]:
    indegree = dict.fromkeys(nodes, 0)
    for _, target, _ in edges:
        indegree[target] += 1
    ready = [n for n in nodes if indegree[n] == 0]
    order: list[str] = []
    while ready:
        current = ready.pop(0)
        order.append(current)
        for source, target, _ in edges:
            if source == current:
                indegree[target] -= 1
                if indegree[target] == 0:
                    ready.append(target)
    if len(order) != len(nodes):
        raise _MalformedGraphError("budget edges form a cycle")
    return order


def _build(record: RunRecord) -> _Built:
    """Build and seal the record's graph; a single-node record is root-only."""
    graph = DelegationGraph(_root_contract(record))
    spec = record.graph
    missing: list[tuple[str, str, str]] = []
    if spec is None:
        graph.seal()
        return _Built(graph=graph, error=None, missing=missing)
    grant = record.grant
    try:
        for name in spec.nodes:
            graph.add_node(name)
        order = _topological(spec.all_nodes, spec.edges)
        for source in order:
            for edge_source, target, allocation in spec.edges:
                if edge_source != source:
                    continue
                scalars: dict[str, int | float] = {}
                for dim in _SCALARS:
                    if not _allocated(grant, dim):
                        scalars[dim] = 0  # never allocated, never charged
                    elif dim in allocation:
                        scalars[dim] = allocation[dim]
                    else:
                        missing.append((source, target, dim))
                        # Stated explicitly and flagged as an issue at the target.
                        # If the target delegates this dimension onward, its
                        # in-flow is now 0 and allocate() rejects that edge: the
                        # run becomes a malformed-graph issue, never a certificate.
                        scalars[dim] = 0
                per_tool = {
                    k[len(_TOOL) :]: int(v)
                    for k, v in allocation.items()
                    if k.startswith(_TOOL) and _allocated(grant, k)
                }
                graph.allocate(source, target, **scalars, per_tool=per_tool)
        graph.seal()
    except _MalformedGraphError as exc:
        return _Built(graph=None, error=str(exc), missing=missing)
    except (*_ALLOC_ERRORS, ConservationViolationError) as exc:
        return _Built(graph=None, error=f"{type(exc).__name__}: {exc}", missing=missing)
    return _Built(graph=graph, error=None, missing=missing)


def _unknown_in(built: _Built, node: str) -> frozenset[str]:
    """Dimensions an in-edge of ``node`` omits: its cap there is unknown.

    The replay states an explicit 0 for the omitted value, a placeholder and
    never a grant, so neither an exact value nor a floor is compared with it.
    """
    return frozenset(dim for _, target, dim in built.missing if target == node)


def _floor_out(built: _Built, node: str) -> frozenset[str]:
    """Dimensions on which ``node``'s out-flow is only a lower bound.

    An out-edge omitting an applicable scalar carries the explicit placeholder
    0, so the known out-flow understates the real one. The source is not
    skipped: its own value plus the known out-flow still proves an excess
    (``floor=True``); otherwise that dimension is unverifiable there. The
    target's in-flow is unknown, so the target is skipped (an issue).

    The placeholder also means the target has nothing to delegate onward on
    that dimension: if it does, ``allocate()`` rejects the graph and the whole
    run becomes a malformed-graph issue (never a certificate).
    """
    return frozenset(dim for source, _, dim in built.missing if source == node)


def _vector_value(vec: ResourceVector, dim: str) -> int | float | None:
    if dim.startswith(_TOOL):
        return vec.per_tool.get(dim[len(_TOOL) :])
    value: int | float | None = getattr(vec, dim)
    return value


def _budget(
    record: RunRecord,
    node: str,
    cons: Consumption,
    graph: DelegationGraph | None,
    floor_out: frozenset[str] = frozenset(),
    unknown_in: frozenset[str] = frozenset(),
) -> _Budget:
    grant = record.grant
    is_root = node == _ROOT
    unknown = frozenset(
        d for d, lim in grant.limits.items() if lim.bound is Bound.UNKNOWN and d != "time_s"
    )
    tools_applicable = _tools_applicable(grant)
    out_flow: dict[str, int | float] = {}
    if graph is not None and record.graph is not None:
        out = graph.out_flow(node)
        for dim in _SCALARS:
            out_flow[dim] = getattr(out, dim) or 0
        for tool, n in out.per_tool.items():
            out_flow[f"{_TOOL}{tool}"] = n
    if is_root:
        limits: dict[str, int | float | None] = {
            d: lim.value
            for d, lim in grant.limits.items()
            if lim.bound is Bound.FINITE and lim.value is not None and d != "time_s"
        }
        tools = tuple(d for d in grant.limits if d.startswith(_TOOL))
        return _Budget(
            limits=limits,
            unknown=unknown,
            tools=tools,
            out_flow=out_flow,
            is_root=True,
            tools_applicable=tools_applicable,
            floor_out=floor_out,
            unknown_in=unknown_in,
        )
    assert graph is not None
    inflow = graph.in_flow(node)
    limits = {d: getattr(inflow, d) for d in _SCALARS if _allocated(grant, d)}
    declared = {f"{_TOOL}{t}" for t in inflow.per_tool}
    used = {f"{_TOOL}{t}" for t in cons.per_tool}
    for dim in declared | used:
        if _allocated(grant, dim):
            limits[dim] = _vector_value(inflow, dim)  # None = never granted
    tool_dims = sorted(
        {d for d in limits if d.startswith(_TOOL)} | {d for d in unknown if d.startswith(_TOOL)}
    )
    return _Budget(
        limits=limits,
        unknown=unknown,
        tools=tuple(tool_dims),
        out_flow=out_flow,
        is_root=False,
        tools_applicable=tools_applicable,
        floor_out=floor_out,
        unknown_in=unknown_in,
    )


def _node_consumption(record: RunRecord, node: str) -> Consumption:
    if record.graph is None:
        return record.consumption
    return record.graph.consumption.get(node, Consumption())


def node_dimensions(record: RunRecord, node: str) -> frozenset[str]:
    """Every dimension an unscoped issue targets at ``node``.

    For the root of a single-node record: every grant key, every recorded tool
    and every derived dimension. At a graph node: the same from its own
    consumption, plus the tools its in-edges carry; time is per run, so it
    belongs to the root alone.
    """
    cons = _node_consumption(record, node)
    dims = set(record.grant.limits) | {f"{_TOOL}{t}" for t in cons.per_tool} | set(cons.derived)
    if record.graph is not None:
        for _, target, allocation in record.graph.edges:
            if target == node:
                dims |= {k for k in allocation if k.startswith(_TOOL)}
        if node != _ROOT:
            dims.discard("time_s")
    return frozenset(dims)


def conserved_dimensions(record: RunRecord, node: str | None = None) -> frozenset[str]:
    """The conserved dimensions a graph-structure issue invalidates (never time).

    The scalars, every named tool the record mentions at ``node`` (every node
    when None), and the ``tool:*`` pseudo-dimension. A malformed graph, a
    missing allocation, a run-total mismatch or a node-limit disagreement says
    nothing about the run's clock, so it never covers ``time_s``.
    """
    dims: set[str] = {*_SCALARS, ANY_TOOL}
    for n in nodes_of(record) if node is None else (node,):
        dims |= {d for d in node_dimensions(record, n) if d.startswith(_TOOL)}
    return frozenset(dims)


def nodes_of(record: RunRecord) -> tuple[str, ...]:
    return (_ROOT,) if record.graph is None else record.graph.all_nodes


# ---------------------------------------------------------------- public


def replay(
    record: RunRecord,
    *,
    skip: frozenset[tuple[str | None, str]] = frozenset(),
    boundary_skip: frozenset[tuple[str | None, str]] | None = None,
) -> ReplayResult:
    """Check tokens, cost, tool calls and iterations at every node.

    ``skip`` holds ``(node, dimension)`` pairs made unverifiable by ingestion
    issues; a node of ``None`` matches every node. A skipped dimension is never
    charged, but a floor on it that proves an excess is still reported
    (``floor=True``): an issue never hides a proven violation. Otherwise it is
    unverifiable with reason "ingestion issue". With no recorded aggregate, the
    sum of the named counts is a proven lower bound on it.

    A record with a ``GraphSpec`` is judged per node against the in-flow its
    edges derive (the root against the applied grant), with each excess
    carrying the node's out-flow. A graph with dynamic ``history`` is
    unverifiable throughout; one that cannot be built is unverifiable with
    reason "malformed delegation graph" (``graph_issues`` reports why).

    ``boundary_skip`` (default: ``skip``) is what the run-boundary check reads:
    the issues that flag recorded CONSUMPTION. A caller excludes the structural
    issues (:func:`structural_issues`) from it: that check uses no edge, and an
    absent node entry is missing telemetry, not contradictory telemetry. The
    run boundary runs even when the graph cannot be built.
    """
    grant = record.grant
    nodes = nodes_of(record)
    flagged = skip if boundary_skip is None else boundary_skip

    def phase_of(dim: str) -> str:
        return grant.phase.get(dim, "agent")

    if record.graph is not None and record.graph.history:
        return _all_unverifiable(record, nodes, HISTORY_REASON)
    built = _build(record)
    graph = built.graph
    if graph is None:
        # The run boundary needs only the root grant, the run total and the
        # node values, so a graph that cannot be built does not hide it.
        broken = _all_unverifiable(record, nodes, MALFORMED_REASON)
        run = _run_boundary(record, flagged, [], phase_of)
        return ReplayResult(
            excesses=tuple(run),
            checked=frozenset((e.node, e.dimension) for e in run),
            unverifiable=broken.unverifiable,
        )
    # The explicit 0 stated for an omitted scalar is a placeholder, never a grant:
    # the target is skipped, the source judged only by a floor (see _floor_out).
    skip = skip | {(target, dim) for _, target, dim in built.missing}
    # A node_limits entry disagreeing with the derived in-flow disputes that cap:
    # no node-level comparison may use it, exact or floor.
    disputed: dict[str, set[str]] = {}
    for node, dim, _message in _limit_disagreements(record, built):
        disputed.setdefault(node, set()).add(dim)

    excesses: list[Excess] = []
    checked: set[Check] = set()
    unverifiable: dict[Check, str] = {}
    plans: dict[str, _Plan] = {}
    for node in nodes:
        cons = _node_consumption(record, node)

        def skipped(dim: str, node: str = node) -> bool:
            return (None, dim) in skip or (node, dim) in skip

        budget = _budget(
            record,
            node,
            cons,
            graph,
            _floor_out(built, node),
            _unknown_in(built, node) | frozenset(disputed.get(node, ())),
        )
        plan = _plan_node(node, cons, budget, skipped, phase_of)
        plans[node] = plan
        excesses.extend(plan.floor_excesses)
        checked |= {(node, d) for d in plan.checked}
        unverifiable.update({(node, d): r for d, r in plan.unverifiable.items()})
    for node in nodes:
        _charge(graph, node, plans[node])

    for v in graph.violations():
        judged = plans.get(v.node_id)
        if v.dimension == "unknown":
            # The graph says the node violates but cannot say on what: never
            # dropped, and never a proven excess either.
            unverifiable[(v.node_id, "unknown")] = UNATTRIBUTED_REASON
            continue
        if judged is None or v.dimension not in judged.exact:
            continue  # not judged exactly here: unverifiable, a floor, or not applicable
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
    if record.graph is not None:
        for ex in _run_boundary(record, flagged, excesses, phase_of):
            excesses.append(ex)
            checked.add((ex.node, ex.dimension))

    return ReplayResult(
        excesses=tuple(excesses),
        checked=frozenset(checked),
        unverifiable=unverifiable,
    )


def _exceeds(dim: str, used: int | float | Fraction, cap: int | float | Fraction) -> bool:
    """``used > cap``: cost beyond one epsilon, counts exactly.

    Whenever an int (or a ``Fraction``) takes part the comparison is exact in
    rationals; two floats keep the float path (see ``resource_vector._le``).
    """
    tolerance = _COST_EPSILON if dim == "cost_usd" else 0.0
    if isinstance(used, Fraction) or isinstance(cap, Fraction):
        # Core ``_le`` adds the tolerance in float arithmetic, which would call
        # float() on an exact sum: rounded below float max, OverflowError above.
        return not _exact_le(used, cap, tolerance)
    return not _le(used, cap, tolerance)


def _is_mixed(*values: object) -> bool:
    """True when an int (or a ``Fraction``) meets a float: exact arithmetic applies.

    A non-finite float always takes the plain float path. Since wave 5 every
    cost and time input is exactly representable as binary64 (an int is at most
    2**53), so this matters only where a sum of several values can round: the
    run boundary, the total-mismatch check and the time comparison.
    """
    if any(isinstance(v, float) and not math.isfinite(v) for v in values):
        return False
    if any(isinstance(v, Fraction) for v in values):
        return True
    return any(isinstance(v, float) for v in values) and any(isinstance(v, int) for v in values)


def _exact_sub(a: int | float | Fraction, b: int | float | Fraction) -> int | float | Fraction:
    """``a - b``, exact when an int or a ``Fraction`` meets a float."""
    if _is_mixed(a, b):
        return Fraction(a) - Fraction(b)
    return a - b


def _exact_le(a: int | float | Fraction, b: int | float | Fraction, tolerance: float) -> bool:
    """``a <= b + tolerance``: two floats on the float path, else exactly.

    A non-finite operand absorbs any finite tolerance, so it is compared as is:
    ``Fraction`` cannot hold inf or nan, and ``Fraction + float`` would call
    float() on a ``Fraction`` beyond float range.
    """
    if not tolerance:
        return bool(a <= b)  # Python compares int, float and Fraction exactly
    if isinstance(a, float) and isinstance(b, float):
        return bool(a <= b + tolerance)
    if any(isinstance(v, float) and not math.isfinite(v) for v in (a, b)):
        return bool(a <= b)
    return Fraction(a) <= Fraction(b) + Fraction(tolerance)


def _display(value: object, *operands: object) -> Any:
    """A decision value as it is reported: never a ``Fraction``, never raises.

    A float when any operand is a float, an int when every operand is an int
    (a non-integral exact value of int operands is shown as a float). A value
    too large for a float is the int truncated toward zero, which stays a lower
    bound on a positive excess. Anything that is not a ``Fraction`` passes
    through unchanged.
    """
    if not isinstance(value, Fraction):
        return value
    as_int = int(value)  # truncates toward zero
    if value.denominator == 1 and not any(isinstance(o, float) for o in operands):
        return as_int
    try:
        return float(value)
    except OverflowError:
        return as_int


def _rational_sum(values: list[int | float]) -> int | Fraction:
    """The exact sum: an int when every value is an int, else a ``Fraction``."""
    ints = [v for v in values if isinstance(v, int)]
    if len(ints) == len(values):
        return sum(ints)
    return sum((Fraction(v) for v in values), Fraction(0))


def _decision_sum(values: list[int | float], *others: int | float) -> int | float | Fraction:
    """A sum compared against ``others``: exact whenever any operand is an int.

    All-float operands (the values and what they are compared with) keep
    Python's float sum, so a comparison of floats keeps the float path.
    """
    if _is_mixed(*values, *others) or all(isinstance(v, int) for v in (*values, *others)):
        return _rational_sum(values)
    return sum(values)


def _usable(cons: Consumption, dim: str, skipped: bool) -> tuple[int | float, bool] | None:
    """(value, is_floor) when the value may be used: as everywhere, a skipped
    exact value is not, a skipped floor still is, and incomplete-derived never."""
    value, floor = _part(cons, dim)
    if value is None or (skipped and not floor):
        return None
    return value, floor


def _run_boundary(
    record: RunRecord,
    flagged: frozenset[tuple[str | None, str]],
    excesses: list[Excess],
    phase_of: Callable[[str], str],
) -> list[Excess]:
    """Judge the whole run's spend against the root grant, once per dimension.

    Every node is judged with its own epsilon, so a chain of nodes can each
    pass cost while together exceeding the root grant by more than one
    epsilon; and a node whose cap is unknown (an in-edge omits a dimension) is
    not judged at all. The run's spend needs no edge: it is bounded below by
    (a) the recorded run total, exact or a floor, and (b) the sum of the usable
    node values, exact or a floor. The stronger bound proves an excess when it
    exceeds the grant (cost by more than one epsilon, counts at all); the
    excess is a floor when the proving bound is.

    ``flagged`` holds the issues on recorded consumption. Any issue on the
    dimension, at any node or run-wide, makes the run total unusable, makes (b)
    a floor, and drops a flagged node's exact value from (b). Every finite
    conserved dimension of the grant is judged (never time), except one whose
    root cap a ``node_limits`` entry disputes: the grant it would be compared
    against is itself in question, graph built or not. Reported only when no
    node-level excess on the dimension already proves the run, as ``Excess`` at
    the root with out-flow 0.
    """
    assert record.graph is not None
    out: list[Excess] = []
    root_disputed = {d for n, d, _ in _limit_disagreements(record, _build(record)) if n == _ROOT}
    for dim, lim in record.grant.limits.items():
        if dim == "time_s" or lim.bound is not Bound.FINITE or lim.value is None:
            continue
        if dim in root_disputed:
            continue
        if any(e.dimension == dim for e in excesses):
            continue
        disputed = any(d == dim for _, d in flagged)
        # Each bound: (exact value, shown value, floor, operands it was summed from).
        bounds: list[tuple[int | float | Fraction, int | float, bool, list[int | float]]] = []
        total, total_floor = _part(record.consumption, dim)
        if total is not None and not disputed:
            bounds.append((total, total, total_floor, [total]))
        parts = [
            _usable(
                record.graph.consumption.get(n, Consumption()),
                dim,
                (None, dim) in flagged or (n, dim) in flagged,
            )
            for n in record.graph.all_nodes
        ]
        known = [p for p in parts if p is not None]
        if known:
            floor = disputed or len(known) < len(parts) or any(f for _, f in known)
            values = [v for v, _ in known]
            # A new check with no baseline to keep: the sum is always exact.
            exact = _rational_sum(values)
            bounds.append((exact, _display(exact, *values), floor, values))
        if not bounds:
            continue
        # The larger bound, compared exactly; on a tie the exact one.
        exact_used, used, floor, operands = max(bounds, key=lambda b: (b[0], not b[2]))
        if _exceeds(dim, exact_used, lim.value):
            over = _display(_exact_sub(exact_used, lim.value), *operands, lim.value)
            out.append(
                Excess(
                    node=_ROOT,
                    dimension=dim,
                    phase=phase_of(dim),
                    limit=lim.value,
                    used=used,
                    out_flow=0,
                    excess=over,
                    tolerance=0.0,
                    beyond_tolerance=over,
                    floor=floor,
                    scope="run",
                )
            )
    return out


def _all_unverifiable(record: RunRecord, nodes: tuple[str, ...], reason: str) -> ReplayResult:
    """Every check the record would make, unverifiable for one reason."""
    grant = record.grant
    unverifiable: dict[Check, str] = {}
    for node in nodes:
        for dim in sorted(node_dimensions(record, node)):
            bound = _bound(grant, dim)
            if dim == "time_s":
                continue  # time is the per-run check, made outside the replay
            if node == _ROOT and bound not in (Bound.FINITE, Bound.UNKNOWN):
                continue  # the root checks only what its grant bounds
            if bound is Bound.NOT_APPLICABLE:
                continue
            if bound is None and not _allocated(grant, dim):
                continue  # a named tool not applicable anywhere (see _allocated)
            unverifiable[(node, dim)] = reason
    return ReplayResult(excesses=(), checked=frozenset(), unverifiable=unverifiable)


def _differs(dim: str, a: int | float | Fraction, b: int | float | Fraction) -> bool:
    return _exceeds(dim, a, b) or _exceeds(dim, b, a)


def _part(cons: Consumption, dim: str) -> tuple[int | float | None, bool]:
    """(value or None when unknown, is_floor) for a run-total consistency check.

    An incomplete-derived value is never used, here as everywhere else.
    """
    ev = cons.derived.get(dim)
    if ev is not None and not ev.complete():
        return None, False
    floor = dim in cons.lower_bound
    if dim.startswith(_TOOL):
        tool = dim[len(_TOOL) :]
        if tool in cons.per_tool:
            return cons.per_tool[tool], floor
        if cons.per_tool_coverage is Coverage.EXHAUSTIVE:
            return 0, False
        return None, False
    value: int | float | None = getattr(cons, dim)
    return value, floor


def _total_mismatch(record: RunRecord, dim: str) -> str | None:
    assert record.graph is not None
    total, total_floor = _part(record.consumption, dim)
    if total is None:
        return None
    parts = [
        _part(record.graph.consumption.get(n, Consumption()), dim) for n in record.graph.all_nodes
    ]
    known = [v for v, _ in parts if v is not None]
    total_parts = sum(known)  # as reported in the message
    exact_parts = _decision_sum(known, total)  # exact whenever any operand is an int
    all_exact = all(v is not None and not f for v, f in parts)
    mismatch = False
    if all_exact and not total_floor:
        mismatch = _differs(dim, total, exact_parts)
    elif not total_floor and _exceeds(dim, exact_parts, total):
        mismatch = True  # the parts' proven spend already exceeds the exact total
    elif total_floor and all_exact and _exceeds(dim, total, exact_parts):
        mismatch = True  # the total's floor exceeds the exactly known parts
    if not mismatch:
        return None
    shown = repr(total_parts)
    if total_parts == total:
        # The float sum looks equal to the total; only the exact sum differs.
        exact = _rational_sum(known)
        if isinstance(exact, int) or exact.denominator == 1:
            shown = str(int(exact))
        else:
            shown = f"{_display(exact, 0.0)!r} (exact sum differs)"
    return f"run total {dim} {total!r} does not equal root-local plus node consumption {shown}"


def structural_issues(record: RunRecord) -> tuple[IngestionIssue, ...]:
    """The issues of :func:`graph_issues` that do not flag recorded SPEND.

    A node with no consumption entry (missing telemetry, not contradictory: the
    node sum just becomes a floor), a graph that cannot be built, an edge
    omitting an applicable scalar, and a non-root ``node_limits`` entry
    disagreeing with the derived in-flow. The run-boundary check uses no edge
    and no node cap, so it ignores them. A ROOT ``node_limits`` disagreement is
    not structural: it disputes the grant the boundary compares against, so it
    flags that dimension there too.
    """
    return tuple(i for i, structural in _graph_issues(record) if structural)


def _limit_disagreements(record: RunRecord, built: _Built) -> list[tuple[str, str, str]]:
    """(node, dimension, message) for each ``node_limits`` entry the edges contradict.

    The root's derived in-flow is the applied grant, so a root entry is checked
    from the record alone, even when the graph cannot be built: a disputed root
    cap must still keep the run boundary from proving against it. A non-root
    entry needs the edges, so it is checked only on a built graph; on a
    malformed graph every node is unverifiable anyway, and a non-root
    disagreement is structural (it never flags the run boundary).
    """
    spec = record.graph
    graph = built.graph
    if spec is None:
        return []
    root_in = ResourceVector.from_constraints(_root_contract(record).resources)
    out: list[tuple[str, str, str]] = []
    for node in sorted(spec.node_limits):
        if node == _ROOT:
            inflow = root_in
        elif graph is None:
            continue
        else:
            inflow = graph.in_flow(node)
        for dim, stated in sorted(spec.node_limits[node].items()):
            if not _allocated(record.grant, dim):
                continue  # never allocated: nothing derived to validate against
            derived = _vector_value(inflow, dim)
            if derived is None and node != _ROOT and dim.startswith(_TOOL):
                derived = 0 if stated == 0 else None  # never granted is zero here
            if derived is None or _differs(dim, stated, derived):
                shown = "unbounded" if derived is None else repr(derived)
                out.append(
                    (
                        node,
                        dim,
                        f"node {node!r} limit {dim} {stated!r} disagrees with the in-flow "
                        f"the edges derive ({shown})",
                    )
                )
    return out


def graph_issues(record: RunRecord) -> tuple[IngestionIssue, ...]:
    """Per-run consistency issues of a record's ``GraphSpec`` (empty without one).

    Reported: a node (or the root) with no consumption entry; a graph that
    cannot be built (a cycle, or anything ``allocate()``/``seal()`` rejects);
    an edge omitting an applicable scalar (at its target only: the source is
    judged by a floor, see ``_floor_out``); a ``node_limits`` entry disagreeing
    with the derived in-flow; and a run total that is not root-local plus node
    consumption (counts exactly, cost within the core epsilon; incomplete-derived
    values are unknown).
    """
    return tuple(i for i, _structural in _graph_issues(record))


def _graph_issues(record: RunRecord) -> list[tuple[IngestionIssue, bool]]:
    """Every graph issue, in report order, with whether it is structural."""
    spec = record.graph
    if spec is None:
        return []
    out: list[tuple[IngestionIssue, bool]] = []

    def issue(
        message: str,
        *,
        structural: bool,
        node: str | None = None,
        dims: frozenset[str] = frozenset(),
    ) -> None:
        out.append(
            (
                IngestionIssue(
                    source=record.source,
                    message=message,
                    key=record.key,
                    dimensions=dims,
                    node=node,
                ),
                structural,
            )
        )

    for node in spec.all_nodes:
        if node not in spec.consumption:
            issue(
                f"graph node {node!r} has no consumption entry",
                structural=True,
                node=node,
                dims=conserved_dimensions(record, node),
            )

    built = _build(record)
    if built.error is not None:
        issue(
            f"{MALFORMED_REASON}: {built.error}",
            structural=True,
            dims=conserved_dimensions(record),
        )
    for source, target, dim in built.missing:
        msg = f"edge {source}->{target} does not state applicable dimension {dim}"
        issue(msg, structural=True, node=target, dims=frozenset({dim}))
    for node, dim, disagreement in _limit_disagreements(record, built):
        issue(disagreement, structural=node != _ROOT, node=node, dims=frozenset({dim}))

    tools = {f"{_TOOL}{t}" for t in record.consumption.per_tool}
    for cons in spec.consumption.values():
        tools |= {f"{_TOOL}{t}" for t in cons.per_tool}
    for dim in (*_SCALARS, *sorted(tools)):
        message = _total_mismatch(record, dim)
        if message is not None:
            issue(message, structural=False, dims=frozenset({dim}))
    return out

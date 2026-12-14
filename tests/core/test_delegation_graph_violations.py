"""``DelegationGraph.violations()``: every flow violation, not just the first."""

import random

import pytest

from agent_contracts.core.contract import Contract, ResourceConstraints
from agent_contracts.core.delegation_graph import DelegationGraph, FlowConservationError
from tests.core.test_delegation_graph_properties import (
    SEEDS,
    _random_dag,
    _saturate,
)


def _graph(**resources) -> DelegationGraph:
    return DelegationGraph(
        Contract(id="root", name="Root", resources=ResourceConstraints(**resources))
    )


def _pairs(graph: DelegationGraph) -> list[tuple[str, str]]:
    return [(v.node_id, v.dimension) for v in graph.violations()]


def test_two_dimensions_both_reported():
    g = _graph(tokens=100, tool_invocations=40)
    g.seal()
    usage = g.monitor_for("root").usage
    usage.add_tokens(110)
    for _ in range(50):
        usage.add_tool_invocation()
    assert _pairs(g) == [("root", "tokens"), ("root", "tool_invocations")]


def test_two_nodes_both_reported():
    g = _graph(tokens=100)
    for name in ("a", "b"):
        g.add_node(name)
        g.allocate("root", name, tokens=10)
    g.seal()
    for name in ("a", "b"):
        g.monitor_for(name).usage.add_tokens(11)
    assert [v.node_id for v in g.violations()] == ["a", "b"]


def test_clean_graph_empty():
    g = _graph(tokens=100)
    g.add_node("a")
    g.allocate("root", "a", tokens=10)
    g.seal()
    g.monitor_for("a").usage.add_tokens(10)
    assert g.violations() == []


def test_undeclared_tool_at_child():
    g = _graph(tokens=100, tool_invocations=20)
    g.add_node("child")
    g.allocate("root", "child", tokens=10, tool_invocations=5)
    g.seal()
    g.monitor_for("child").usage.add_tool_invocation("write")
    (v,) = g.violations()
    assert v.node_id == "child"
    assert v.dimension == "tool:write"
    assert v.in_flow is None


def test_undeclared_tool_with_zero_aggregate():
    g = _graph(tokens=100, tool_invocations=20)
    g.add_node("child")
    g.allocate("root", "child", tokens=10)  # tool_invocations defaults to 0
    g.seal()
    g.monitor_for("child").usage.add_tool_invocation("write")
    first, second = g.violations()
    assert (first.node_id, first.dimension) == ("child", "tool_invocations")
    assert first.in_flow == 0
    assert first.deficit == 1
    assert (second.node_id, second.dimension) == ("child", "tool:write")
    assert second.in_flow is None


def test_scalar_and_named_together():
    g = _graph(tokens=100, tool_invocations=20, per_tool_limits={"search": 10})
    g.add_node("c")
    g.allocate("root", "c", tokens=10, tool_invocations=6, per_tool={"search": 2})
    g.seal()
    usage = g.monitor_for("c").usage
    usage.add_tokens(11)
    for _ in range(3):
        usage.add_tool_invocation("search")
    assert _pairs(g) == [("c", "tokens"), ("c", "tool:search")]


def test_abandoned_node_reported():
    g = _graph(tokens=100)
    g.add_node("a")
    g.allocate("root", "a", tokens=10)
    g.seal()
    g.monitor_for("a").usage.add_tokens(11)
    g.abandon("a")
    # Judged against the frozen pre-refund in-flow of 10, not the live 0.
    (v,) = g.violations()
    assert (v.node_id, v.dimension, v.in_flow, v.consumed, v.deficit) == ("a", "tokens", 10, 11, 1)


def test_iterations_reported_with_tokens():
    g = _graph(tokens=100)
    g.add_node("c")
    g.allocate("root", "c", tokens=10)  # iterations defaults to 0
    g.seal()
    usage = g.monitor_for("c").usage
    usage.add_tokens(11)
    usage.add_iteration()
    first, second = g.violations()
    assert (first.dimension, second.dimension) == ("tokens", "iterations")
    assert (second.in_flow, second.consumed, second.deficit) == (0, 1, 1)


def test_cost_epsilon():
    g = _graph(cost_usd=1.0)
    g.seal()
    usage = g.monitor_for("root").usage
    usage.add_cost(1.0 + 5e-10)
    assert g.violations() == []
    usage.add_cost(2e-9 - 5e-10)  # total 1.0 + 2e-9
    assert _pairs(g) == [("root", "cost_usd")]


def _capture(thunk):
    with pytest.raises(FlowConservationError) as excinfo:
        thunk()
    e = excinfo.value
    return (
        str(e),
        e.node_id,
        e.dimension,
        e.in_flow,
        e.consumed,
        e.out_flow,
        e.deficit,
        e.contributing_edges,
    )


def _verify_scalar():
    g = _graph(tokens=100)
    g.add_node("c")
    g.allocate("root", "c", tokens=10)
    g.seal()
    g.monitor_for("c").usage.add_tokens(11)
    g.verify()


def _verify_undeclared():
    g = _graph(tokens=100, tool_invocations=20)
    g.add_node("c")
    g.allocate("root", "c", tokens=10, tool_invocations=5)
    g.seal()
    g.monitor_for("c").usage.add_tool_invocation("write")
    g.verify()


def _verify_per_tool():
    g = _graph(tokens=100, tool_invocations=20, per_tool_limits={"search": 10})
    g.add_node("c")
    g.allocate("root", "c", tokens=10, tool_invocations=6, per_tool={"search": 2})
    g.seal()
    usage = g.monitor_for("c").usage
    for _ in range(3):
        usage.add_tool_invocation("search")
    g.verify()


def _verify_iterations():
    g = _graph(tokens=100)
    g.add_node("c")
    g.allocate("root", "c", tokens=10)
    g.seal()
    g.monitor_for("c").usage.add_iteration()
    g.verify()


def _allocate_overfund():
    g = _graph(tokens=100)
    g.add_node("c")
    g.allocate("root", "c", tokens=101)


def _allocate_undeclared_grant():
    g = _graph(tokens=100, tool_invocations=20, per_tool_limits={"x": 5})
    g.add_node("c")
    g.add_node("d")
    g.allocate("root", "c", tokens=50, tool_invocations=5)
    g.allocate("c", "d", tokens=1, per_tool={"search": 3})


def test_error_messages_unchanged():
    """Literals captured from the pre-refactor code (verify and allocate paths)."""
    assert _capture(_verify_scalar) == (
        "node 'c' violates flow conservation on tokens: consumption 11 + out-flow 0 "
        "exceeds in-flow 10",
        "c",
        "tokens",
        10,
        11,
        0,
        1,
        ["root->c"],
    )
    assert _capture(_verify_undeclared) == (
        "node 'c' violates flow conservation on tool 'write': its in-flow does not fund "
        "that tool at all (consumption 1 + out-flow 0)",
        "c",
        "tool:write",
        None,
        1,
        0,
        1,
        ["root->c"],
    )
    assert _capture(_verify_per_tool) == (
        "node 'c' violates flow conservation on tool 'search': consumption 3 + out-flow 0 "
        "exceeds in-flow 2",
        "c",
        "tool:search",
        2,
        3,
        0,
        1,
        ["root->c"],
    )
    # Captured from the unchanged base code (c389213), not the refactor.
    assert _capture(_verify_iterations) == (
        "node 'c' violates flow conservation on iterations: consumption 1 + out-flow 0 "
        "exceeds in-flow 0",
        "c",
        "iterations",
        0,
        1,
        0,
        1,
        ["root->c"],
    )
    assert _capture(_allocate_overfund) == (
        "node 'root' would over-allocate tokens: consumption 0 + out-flow 101 exceeds in-flow 100",
        "root",
        "tokens",
        100,
        0,
        101,
        1,
        [],
    )
    assert _capture(_allocate_undeclared_grant) == (
        "node 'c' cannot grant tool 'search': its in-flow does not constrain that tool, "
        "so the grant would be unbounded downstream",
        "c",
        "tool:search",
        None,
        0,
        3,
        3,
        ["root->c"],
    )


def _perturbed(seed: int) -> DelegationGraph:
    rng = random.Random(seed)
    graph, names = _random_dag(rng)
    graph.seal()
    _saturate(graph, names)
    if seed % 4 == 3:
        return graph  # clean: exercises the "no raise => no violations" direction
    for name in names:
        usage = graph.monitor_for(name).usage
        roll = rng.random()
        if roll < 0.3:
            usage.add_tokens(rng.randint(1, 5))
        elif roll < 0.5:
            usage.add_cost(rng.choice([5e-10, 2e-9, 0.5]))
        elif roll < 0.7:
            usage.add_tool_invocation(rng.choice(["unfunded", "exp"]))
        elif roll < 0.8:
            usage.add_iteration()
    non_root = [n for n in names if n != DelegationGraph.ROOT]
    if rng.random() < 0.5:
        graph.abandon(rng.choice(non_root))
    return graph


@pytest.mark.parametrize("seed", SEEDS)
def test_verify_raises_iff_violations(seed):
    g = _perturbed(seed)
    found = g.violations()
    try:
        g.verify()
    except FlowConservationError as e:
        assert found
        assert (e.node_id, e.dimension) == (found[0].node_id, found[0].dimension)
    else:
        assert not found


@pytest.mark.parametrize("seed", SEEDS)
def test_violations_match_violates_gate(seed):
    g = _perturbed(seed)
    found = {v.node_id for v in g.violations()}
    for n in g.node_names():
        state = dict(zip(("in_flow", "consumed", "out_flow"), g._flow_state(n), strict=True))
        assert (n in found) == g._violates(n, **state)


def _oracle(g: DelegationGraph, n: str) -> dict[str, float]:
    """Expected {dimension: deficit} from the raw flow state, written independently."""
    fin, used, out = g._flow_state(n)
    expected: dict[str, float] = {}
    for dim in ("tokens", "cost_usd", "tool_invocations", "iterations"):
        cap = getattr(fin, dim)
        total = (getattr(used, dim) or 0) + (getattr(out, dim) or 0)
        eps = 1e-9 if dim == "cost_usd" else 0
        if cap is not None and total > cap + eps:
            expected[dim] = total - cap
    for tool in set(fin.per_tool) | set(used.per_tool) | set(out.per_tool):
        total = used.per_tool.get(tool, 0) + out.per_tool.get(tool, 0)
        if tool in fin.per_tool:
            if total > fin.per_tool[tool]:
                expected[f"tool:{tool}"] = total - fin.per_tool[tool]
        elif n != DelegationGraph.ROOT and total > 0:
            expected[f"tool:{tool}"] = total
    return expected


@pytest.mark.parametrize("seed", SEEDS)
def test_violations_exact_oracle(seed):
    g = _perturbed(seed)
    for n in g.node_names():
        got = {v.dimension: v.deficit for v in g.violations() if v.node_id == n}
        assert "unknown" not in got
        assert got == _oracle(g, n)


# ---------------------------------------------------------------- large integer counts


def test_large_integer_token_excess_is_attributed_exactly():
    """Spend-certification fix wave, item 1: no float rounding of int counts."""
    big = 2**53
    g = _graph(tokens=big + 3)
    g.seal()
    g.monitor_for("root").usage.add_tokens(big + 4)
    [v] = g.violations()
    assert (v.node_id, v.dimension, v.deficit) == ("root", "tokens", 1)


def test_large_integer_token_spend_at_the_grant_is_within():
    big = 2**53
    g = _graph(tokens=big + 1)
    g.seal()
    g.monitor_for("root").usage.add_tokens(big + 1)
    assert g.violations() == []
    g.verify()


def test_large_integer_cost_grant_is_rejected():
    """Wave 2 item 3 (CX2-3) as of wave 5: an int cost above 2**53 is not accepted."""
    big = 2**53
    with pytest.raises(ValueError, match=r"cost_usd .*2\*\*53"):
        _graph(cost_usd=big + 3)


def test_representable_int_cost_excess_is_attributed():
    big = 2**53
    g = _graph(cost_usd=big - 2)
    g.seal()
    usage = g.monitor_for("root").usage
    usage.cost_usd = 0
    usage.add_cost(big)
    [v] = g.violations()
    assert (v.node_id, v.dimension, v.deficit) == ("root", "cost_usd", 2)


# ------------------------------------------------- spend certification fix wave 4
# Item 4 (RR3-N1): exact decisions, plain public values, non-finite as before.

import contextlib as _contextlib  # noqa: E402
import json as _json  # noqa: E402
import math as _math  # noqa: E402
from fractions import Fraction as _Fraction  # noqa: E402

import pytest as _pytest  # noqa: E402

from agent_contracts.core.contract import Contract as _Contract  # noqa: E402
from agent_contracts.core.contract import ResourceConstraints as _Resources  # noqa: E402
from agent_contracts.core.delegation_graph import (  # noqa: E402
    DelegationGraph as _Graph,
)
from agent_contracts.core.delegation_graph import (  # noqa: E402
    FlowConservationError as _FlowError,
)
from agent_contracts.core.delegation_graph import GraphLintError as _LintError  # noqa: E402


def _root(**kw: object) -> _Contract:
    return _Contract(id="r", name="R", resources=_Resources(**kw))  # type: ignore[arg-type]


def _plain(value: object) -> None:
    assert not isinstance(value, _Fraction), value


def _plain_vector(v: object) -> None:
    for name in ("tokens", "cost_usd", "tool_invocations", "iterations"):
        _plain(getattr(v, name))


def test_public_flow_values_carry_no_fraction_at_ordinary_scale() -> None:
    g = _Graph(_root(cost_usd=10))
    for n in ("a", "b", "agg"):
        g.add_node(n)
    g.allocate("root", "a", cost_usd=1)
    g.allocate("root", "b", cost_usd=0.1)
    g.allocate("a", "agg", cost_usd=1)
    g.allocate("b", "agg", cost_usd=0.1)
    out = g.out_flow("root")
    _plain_vector(out)
    assert out.cost_usd == 1 + 0.1 and type(out.cost_usd) is float
    inflow = g.in_flow("agg")
    _plain_vector(inflow)
    assert inflow.cost_usd == 1 + 0.1
    assert _json.dumps(inflow.cost_usd) == _json.dumps(1 + 0.1)
    assert "Fraction" not in repr(inflow)
    g.seal()
    _plain_vector(g.residual("root"))
    assert g.residual("root").cost_usd == 10 - 0.0 - (1 + 0.1)
    g.monitor_for("agg").usage.add_api_call(cost=0.37)
    assert g.residual("agg").cost_usd == (1 + 0.1) - 0.37 - 0
    g.verify()
    g.monitor_for("agg").usage.add_api_call(cost=1.0)
    with _pytest.raises(_FlowError) as info:
        g.check_node("agg")
    err = info.value
    for value in (err.deficit, err.in_flow, err.consumed, err.out_flow):
        _plain(value)
    assert "/" not in str(err)
    for v in g.violations():
        for value in (v.in_flow, v.consumed, v.out_flow, v.deficit):
            _plain(value)
    _plain_vector(g.release("a", "agg"))

    g2 = _Graph(_root(cost_usd=5))
    g2.seal()
    g2.monitor_for("root").usage.add_api_call(cost=0.37)
    assert g2.residual("root").cost_usd == 4.63
    assert type(g2.residual("root").cost_usd) is float


@_pytest.mark.parametrize(
    "build",
    [
        # CX3-1 graph variant: 2**53+2 delegated, 0.5 spent at the root.
        lambda: _Graph(_root(cost_usd=2**53 + 2)),
        # RR4 fan-out: an int grant 2**53+2 split into 2**53+1 and 2.0.
        lambda: _Graph(_root(cost_usd=2**53 + 2)),
        # RR4 fan-in and release: a 10 * 2**53 root grant.
        lambda: _Graph(_root(cost_usd=10 * 2**53)),
    ],
)
def test_wave_3_4_core_scenarios_are_rejected_at_input(build: object) -> None:
    with _pytest.raises(ValueError, match=r"cost_usd .*2\*\*53"):
        build()  # type: ignore[operator]


def test_unrepresentable_allocation_is_rejected() -> None:
    """Codex's wave-4 regression: allocate 2**53+2 then 0.5 from a 2**53+2 grant."""
    g = _Graph(_root(cost_usd=2**53))
    g.add_node("a")
    with _pytest.raises(ValueError, match=r"cost_usd .*2\*\*53"):
        g.allocate("root", "a", cost_usd=2**53 + 2)
    g.allocate("root", "a", cost_usd=2**53)  # the bound itself is representable


def test_unrepresentable_spend_is_rejected_when_recorded() -> None:
    """RR4 release probe: an int cost above 2**53 is refused as it is recorded.

    Fix wave 7: the rule checks INPUTS; the monitor's accumulated total is an
    arithmetic result and is never re-checked when the graph reads it.
    """
    g = _Graph(_root(cost_usd=2**53))
    g.seal()
    usage = g.monitor_for("root").usage
    usage.cost_usd = 0
    with _pytest.raises(ValueError, match=r"cost_usd .*2\*\*53"):
        usage.add_cost(2**53 + 4)


@_pytest.mark.parametrize("field", ["cost_usd", "compute_seconds"])
def test_constraints_require_representable_cost_and_time(field: str) -> None:
    assert getattr(_Resources(**{field: 2**53}), field) == 2**53
    assert getattr(_Resources(**{field: 1e300}), field) == 1e300
    with _pytest.raises(ValueError, match=field + r" .*2\*\*53") as info:
        _Resources(**{field: 2**53 + 1})
    assert str(2**53 + 1) not in str(info.value)


def test_inf_cost_grant_behaves_as_before() -> None:
    g = _Graph(_root(cost_usd=float("inf")))
    g.add_node("c")
    g.allocate("root", "c", cost_usd=1)
    g.seal()
    g.monitor_for("c").usage.add_api_call(cost=0.5)
    g.verify()
    assert g.in_flow("c").cost_usd == 1
    assert g.residual("root").cost_usd == float("inf")
    assert g.violations() == []
    g.monitor_for("c").usage.add_api_call(cost=1.0)
    [v] = g.violations()
    assert (v.node_id, v.dimension, v.in_flow, v.consumed, v.deficit) == (
        "c",
        "cost_usd",
        1,
        1.5,
        0.5,
    )


def test_nan_cost_grant_behaves_as_before() -> None:
    """A NaN budget refuses every allocation and every seal with spend.

    At 418714d the refusal escaped as a raw ``ValueError`` from ``math.floor(nan)``
    inside the error's constructor; fix wave 8 reports the NaN as is, so the
    refusal is the ``FlowConservationError`` it always meant to be.
    """
    g = _Graph(_root(cost_usd=float("nan")))
    g.add_node("c")
    with _pytest.raises(_FlowError) as info:
        g.allocate("root", "c", cost_usd=1)
    assert _math.isnan(info.value.available)
    g2 = _Graph(_root(cost_usd=float("nan")))
    with _pytest.raises(_LintError):
        g2.seal()
    assert _math.isnan(g2.in_flow("root").cost_usd)


def test_numpy_float_operands_behave_like_floats() -> None:
    np = _pytest.importorskip("numpy")
    g = _Graph(_root(cost_usd=np.float64(1.5)))
    g.add_node("c")
    g.allocate("root", "c", cost_usd=np.float64(1.0))
    g.seal()
    g.monitor_for("c").usage.add_api_call(cost=1.2)
    assert g.residual("root").cost_usd == 0.5
    [v] = g.violations()
    assert v.dimension == "cost_usd" and v.deficit == 1.2 - 1.0
    _plain(v.deficit)
    g2 = _Graph(_root(cost_usd=2))
    for n in ("c", "d"):
        g2.add_node(n)
    g2.allocate("root", "c", cost_usd=np.float64(1.0))
    g2.allocate("root", "d", cost_usd=1)
    g2.seal()
    g2.monitor_for("root").usage.add_api_call(cost=np.float64(0.25))
    assert g2.out_flow("root").cost_usd == 2.0 and isinstance(g2.out_flow("root").cost_usd, float)
    assert g2.residual("root").cost_usd == -0.25
    [v2] = g2.violations()
    assert (v2.dimension, v2.deficit) == ("cost_usd", 0.25)


# ---------------------------------------------------------------- fix wave 7
# The binary64 rule validates INPUTS only. Sums and differences of representable
# inputs are arithmetic results: they may exceed 2**53 and must never raise the
# input rule's ValueError, so core behaves as at 418714d on representable inputs.

_B = 2**53


def _raises_only_flow_error(action: object) -> None:
    """The action either succeeds or raises FlowConservationError, never ValueError."""
    with _contextlib.suppress(_FlowError):
        action()  # type: ignore[operator]


def test_over_allocation_by_one_never_raises_the_input_rule() -> None:
    """rr5 probe_core_intsum: grant int 2**53, edges 2**53 then 1."""
    g = _Graph(_root(cost_usd=_B))
    g.add_node("a")
    g.add_node("b")
    g.allocate("root", "a", cost_usd=_B)
    _raises_only_flow_error(lambda: g.allocate("root", "b", cost_usd=1))


def test_root_spend_plus_out_flow_past_2_53_is_judged_not_rejected() -> None:
    """rr5 probe_core_intsum: root consumes int 2**53 and delegates 1."""
    g = _Graph(_root(cost_usd=_B))
    g.add_node("a")
    g.allocate("root", "a", cost_usd=1)
    g.seal()
    g.monitor_for("root").usage.add_api_call(cost=_B)
    _raises_only_flow_error(g.verify)
    for v in g.violations():
        assert v.node_id == "root"


def test_int_edges_summing_to_a_float_grant_are_accepted() -> None:
    """rr5: a float grant of 2**54 split into two int edges of 2**53."""
    g = _Graph(_root(cost_usd=2.0**54))
    for n in ("a", "b", "c"):
        g.add_node(n)
    g.allocate("root", "a", cost_usd=_B)
    g.allocate("root", "b", cost_usd=_B)
    g.allocate("a", "c", cost_usd=_B)
    g.allocate("b", "c", cost_usd=_B)  # fan-in: c's in-flow is the int 2**54
    g.seal()
    assert g.out_flow("root").cost_usd == 2**54
    assert g.in_flow("c").cost_usd == 2**54
    g.monitor_for("c").usage.add_cost(_B)
    g.monitor_for("c").usage.add_cost(_B)  # an accumulated total of 2**54
    g.verify()
    assert g.violations() == []


def test_vector_arithmetic_results_bypass_the_input_rule() -> None:
    from agent_contracts.core.monitor import ResourceUsage
    from agent_contracts.core.resource_vector import ResourceVector

    total = ResourceVector(cost_usd=_B) + ResourceVector(cost_usd=_B)
    assert total.cost_usd == 2**54
    assert (ResourceVector(cost_usd=-_B) - ResourceVector(cost_usd=_B)).cost_usd == -(2**54)
    assert total.to_constraints().cost_usd == 2**54
    usage = ResourceUsage(cost_usd=_B)
    usage.add_cost(_B)
    assert ResourceVector.from_usage(usage).cost_usd == 2**54
    with _pytest.raises(ValueError, match=r"cost_usd .*2\*\*53"):
        ResourceVector(cost_usd=2**54)  # a direct construction is an input


@_pytest.mark.parametrize(
    "call",
    [
        lambda u: u.add_cost(_B + 1),
        lambda u: u.add_api_call(cost=_B + 1),
        lambda u: u.add_compute_time(_B + 1),
        lambda u: u.add_cost(10**400),
        lambda u: u.add_cost(-(_B + 1)),
    ],
    ids=["add_cost", "add_api_call", "add_compute_time", "add_cost_10**400", "add_cost_negative"],
)
def test_usage_inputs_follow_the_binary64_rule(call: object) -> None:
    from agent_contracts.core.monitor import ResourceUsage

    usage = ResourceUsage()
    with _pytest.raises(ValueError, match=r"2\*\*53") as info:
        call(usage)  # type: ignore[operator]
    assert str(_B + 1) not in str(info.value) and str(10**400) not in str(info.value)
    assert usage.cost_usd == 0.0 and usage.compute_seconds == 0.0


@_pytest.mark.parametrize("field", ["cost_usd", "compute_seconds"])
def test_usage_constructor_follows_the_binary64_rule(field: str) -> None:
    from agent_contracts.core.monitor import ResourceUsage

    assert getattr(ResourceUsage(**{field: _B}), field) == _B
    with _pytest.raises(ValueError, match=field + r" .*2\*\*53"):
        ResourceUsage(**{field: _B + 1})


@_pytest.mark.parametrize("value", [-(_B + 1), -(10**400)], ids=["-(2**53+1)", "-10**400"])
def test_constraints_check_the_bound_before_the_sign_and_never_echo(value: int) -> None:
    with _pytest.raises(ValueError, match=r"cost_usd .*2\*\*53") as info:
        _Resources(cost_usd=value)
    assert str(abs(value)) not in str(info.value)


def test_constraints_negativity_message_never_echoes_the_value() -> None:
    with _pytest.raises(ValueError, match="tokens must be non-negative") as info:
        _Resources(tokens=-123456789)
    assert "123456789" not in str(info.value)


# ---------------------------------------------------------------- fix wave 8
_MAXF = 1.7976931348623157e308


def test_over_allocation_to_inf_raises_flow_error_not_overflow() -> None:
    """rr6 min3: 1e308 + 1e308 is inf, over a grant of the largest double."""
    g = _Graph(_root(cost_usd=_MAXF))
    g.add_node("a")
    g.add_node("b")
    g.allocate("root", "a", cost_usd=1e308)
    with _pytest.raises(_FlowError) as info:
        g.allocate("root", "b", cost_usd=1e308)
    assert info.value.out_flow == float("inf")
    assert info.value.requested == float("inf")  # reported as-is, never ceil'd


def test_nan_allocation_raises_flow_error_not_value_error() -> None:
    g = _Graph(_root(cost_usd=1.0))
    g.add_node("a")
    with _pytest.raises(_FlowError) as info:
        g.allocate("root", "a", cost_usd=float("nan"))
    assert _math.isnan(info.value.requested)


def test_from_constraints_of_a_fan_in_node_contract() -> None:
    """rr6 probe_ctx: a node contract's in-flow of int 2**54 is an arithmetic result."""
    from agent_contracts.core.resource_vector import ResourceVector

    g = _Graph(_root(cost_usd=2.0**54))
    for n in ("a", "b", "c"):
        g.add_node(n)
    g.allocate("root", "a", cost_usd=_B)
    g.allocate("root", "b", cost_usd=_B)
    g.allocate("a", "c", cost_usd=_B)
    g.allocate("b", "c", cost_usd=_B)
    g.seal()
    rc = g.contract_for("c").resources
    assert rc.cost_usd == 2**54
    assert ResourceVector.from_constraints(rc).cost_usd == 2**54

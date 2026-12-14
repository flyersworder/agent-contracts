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


def test_large_integer_cost_excess_is_attributed_exactly():
    """Spend-certification fix wave 2, item 3: no float rounding of int costs."""
    big = 2**53
    g = _graph(cost_usd=big + 3)
    g.seal()
    usage = g.monitor_for("root").usage
    usage.cost_usd = 0  # an int zero: 0.0 + int would round
    usage.add_cost(big + 4)
    [v] = g.violations()
    assert (v.node_id, v.dimension, v.deficit) == ("root", "cost_usd", 1)

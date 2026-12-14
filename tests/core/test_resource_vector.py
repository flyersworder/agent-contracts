import pytest

from agent_contracts.core.contract import ResourceConstraints
from agent_contracts.core.monitor import ResourceUsage
from agent_contracts.core.resource_vector import ResourceVector


def test_add_finite_scalars():
    a = ResourceVector(tokens=10, cost_usd=1.0, tool_invocations=2, iterations=1)
    b = ResourceVector(tokens=5, cost_usd=0.5, tool_invocations=3, iterations=4)
    total = a + b
    assert total.tokens == 15
    assert total.cost_usd == 1.5
    assert total.tool_invocations == 5
    assert total.iterations == 5


def test_add_unbounded_absorbs():
    a = ResourceVector(tokens=None)
    b = ResourceVector(tokens=5)
    assert (a + b).tokens is None


def test_subtract_from_unbounded_stays_unbounded():
    a = ResourceVector(tokens=None)
    b = ResourceVector(tokens=5)
    assert (a - b).tokens is None


def test_subtract_unbounded_from_finite_raises():
    a = ResourceVector(tokens=5)
    b = ResourceVector(tokens=None)
    with pytest.raises(ValueError, match="unbounded"):
        a - b


def test_le_anything_under_unbounded():
    assert ResourceVector(tokens=10**9) <= ResourceVector(tokens=None)


def test_le_unbounded_not_under_finite():
    assert not (ResourceVector(tokens=None) <= ResourceVector(tokens=5))


def test_per_tool_add_unions_keys():
    a = ResourceVector(per_tool={"exp": 3})
    b = ResourceVector(per_tool={"exp": 2, "web": 1})
    total = a + b
    assert total.per_tool == {"exp": 5, "web": 1}


def test_per_tool_le_ignores_tools_budget_does_not_constrain():
    used = ResourceVector(per_tool={"exp": 3, "unconstrained": 99})
    budget = ResourceVector(per_tool={"exp": 5})
    assert used <= budget


def test_per_tool_le_detects_overrun():
    used = ResourceVector(per_tool={"exp": 6})
    budget = ResourceVector(per_tool={"exp": 5})
    assert not (used <= budget)


def test_from_constraints_reads_all_dimensions():
    rc = ResourceConstraints(
        tokens=100, cost_usd=2.0, tool_invocations=7, iterations=3, per_tool_limits={"exp": 4}
    )
    v = ResourceVector.from_constraints(rc)
    assert v.tokens == 100
    assert v.cost_usd == 2.0
    assert v.tool_invocations == 7
    assert v.iterations == 3
    assert v.per_tool == {"exp": 4}


def test_from_usage_reads_all_dimensions():
    usage = ResourceUsage(tokens=50, cost_usd=1.0, tool_invocations=2)
    usage.add_tool_invocation("exp")
    usage.add_iteration()
    v = ResourceVector.from_usage(usage)
    assert v.tokens == 50
    assert v.cost_usd == 1.0
    assert v.tool_invocations == 3
    assert v.iterations == 1
    assert v.per_tool == {"exp": 1}


def test_to_constraints_round_trips():
    rc = ResourceConstraints(tokens=100, cost_usd=2.0, per_tool_limits={"exp": 4})
    assert ResourceVector.from_constraints(rc).to_constraints() == rc


def test_is_finite():
    assert ResourceVector(tokens=1, cost_usd=0.0, tool_invocations=0, iterations=0).is_finite()
    assert not ResourceVector(tokens=None).is_finite()


def test_zero_is_all_zeros():
    assert ResourceVector.ZERO.tokens == 0
    assert ResourceVector.ZERO.per_tool == {}


# --------------------------------------------------------------- finding 1
# Cost-axis float tolerance (PR 77 review). Mirrors the 0.3.2 fix already
# applied to `delegation.py`'s tree conservation law.


def test_le_cost_axis_tolerates_float_noise_at_exact_budget():
    used = (
        ResourceVector(cost_usd=0.1) + ResourceVector(cost_usd=0.1) + ResourceVector(cost_usd=0.1)
    )
    budget = ResourceVector(cost_usd=0.3)
    assert used.cost_usd != 0.3  # confirm the float noise this test guards against
    assert used <= budget


def test_le_cost_axis_rejects_genuine_overrun():
    assert not (ResourceVector(cost_usd=0.4) <= ResourceVector(cost_usd=0.3))


def test_le_token_axis_stays_exact_no_tolerance():
    """The integer axes must not inherit the cost-axis tolerance."""
    assert not (ResourceVector(tokens=11) <= ResourceVector(tokens=10))


def test_cost_epsilon_matches_delegation_module():
    """`delegation.py` is intentionally untouched (see CHANGELOG 0.4.0's
    "core/delegation.py is untouched"), so `resource_vector.py` cannot import
    its private `_COST_EPSILON` without coupling the two modules. Each
    module defines its own copy instead; this test pins them equal so the
    tree and flow conservation laws cannot silently drift apart.
    """
    from agent_contracts.core import delegation, resource_vector

    assert resource_vector._COST_EPSILON == delegation._COST_EPSILON


# --------------------------------------------------------------- finding 2
# `per_tool` must be a read-only view, not a shared mutable dict, so that
# `ResourceVector.ZERO` (and any other vector) cannot be poisoned via a
# reference returned to a caller.


def test_per_tool_is_read_only():
    v = ResourceVector(per_tool={"exp": 3})
    with pytest.raises(TypeError):
        v.per_tool["exp"] = 99  # type: ignore[index]


def test_per_tool_defensive_copy_not_aliased_to_caller_dict():
    source = {"exp": 3}
    v = ResourceVector(per_tool=source)
    source["exp"] = 99
    assert v.per_tool["exp"] == 3


# --------------------------------------------------------------- large integer counts
# Spend-certification fix wave, item 1: an int count compared through `b + 0.0`
# is rounded to a float, so 2**53 + 4 <= 2**53 + 3 came out True.


def test_le_large_integer_counts_compare_exactly():
    big = 2**53
    assert not (ResourceVector(tokens=big + 4) <= ResourceVector(tokens=big + 3))
    assert not (
        ResourceVector(tool_invocations=big + 4) <= ResourceVector(tool_invocations=big + 3)
    )
    assert not (ResourceVector(iterations=big + 4) <= ResourceVector(iterations=big + 3))


def test_le_large_integer_counts_equal_is_within():
    big = 2**53
    # 2**53 + 1 rounds DOWN to 2**53 as a float: an exact equal must still hold.
    assert ResourceVector(tokens=big + 1) <= ResourceVector(tokens=big + 1)
    assert ResourceVector(iterations=big + 1) <= ResourceVector(iterations=big + 1)


# --------------------------------------------------------------- representable costs
# Spend-certification fix wave 5: a cost must be exactly representable as a
# binary64 float, a float or an int with abs(x) <= 2**53. Waves 2-4 made mixed
# int/float cost arithmetic exact above 2**53 and kept finding another path that
# rounded; the input rule removes the whole class. Counts stay unbounded ints.

BIG = 2**53


@pytest.mark.parametrize("cost", [BIG, -BIG, float(BIG), 2.0**60, 0, 0.5])
def test_representable_cost_is_accepted(cost):
    assert ResourceVector(cost_usd=cost).cost_usd == cost


@pytest.mark.parametrize("cost", [BIG + 1, -(BIG + 1), BIG + 3, 10 * BIG, 10**400])
def test_unrepresentable_int_cost_is_rejected(cost):
    with pytest.raises(ValueError, match=r"cost_usd .*2\*\*53") as info:
        ResourceVector(cost_usd=cost)
    assert str(cost) not in str(info.value)  # the bound is named, never the value


def test_wave_2_to_4_cost_scenarios_are_rejected_at_input():
    """CX2-3 (int cost 2**53+3 vs +4), CX3-1 single node, and the wave-4 sums."""
    for cost in (BIG + 4, BIG + 3, BIG + 2):
        with pytest.raises(ValueError, match="2\\*\\*53"):
            ResourceVector(cost_usd=cost)


def test_le_float_costs_keep_the_epsilon():
    assert ResourceVector(cost_usd=0.1 + 0.1 + 0.1) <= ResourceVector(cost_usd=0.3)
    assert ResourceVector(cost_usd=1.0 + 5e-10) <= ResourceVector(cost_usd=1)
    assert not (ResourceVector(cost_usd=1.0 + 2e-9) <= ResourceVector(cost_usd=1))


def test_representable_int_costs_compare_and_sum_as_at_418714d():
    assert not (ResourceVector(cost_usd=BIG) <= ResourceVector(cost_usd=BIG - 2))
    assert ResourceVector(cost_usd=BIG) <= ResourceVector(cost_usd=float(BIG))
    total = ResourceVector(cost_usd=1) + ResourceVector(cost_usd=0.1)
    assert type(total.cost_usd) is float and total.cost_usd == 1 + 0.1
    floats = ResourceVector(cost_usd=0.1) + ResourceVector(cost_usd=0.2)
    assert floats.cost_usd == 0.1 + 0.2


def test_zero_vector_keeps_an_int_cost_int():
    """The additive identity must not turn an int cost into a float."""
    total = ResourceVector.ZERO + ResourceVector(cost_usd=7)
    assert total.cost_usd == 7
    assert isinstance(total.cost_usd, int)
    same = ResourceVector(cost_usd=0.5) + ResourceVector.ZERO
    assert same.cost_usd == 0.5 and isinstance(same.cost_usd, float)


def test_mixed_exact_helpers_are_gone():
    """Wave 5 reverts core cost arithmetic to 418714d: no mixed-exact helpers remain."""
    import agent_contracts.core.resource_vector as rv

    for name in ("_exact_add", "_exact_sub", "_is_mixed", "_display"):
        assert not hasattr(rv, name), name


# ---------------------------------------------------------------- fix wave 7
# The input rule's types: ints (numpy ints via operator.index) bounded to 2**53,
# and floats (numpy floats included) whose float() round trip loses nothing.
# Decimal, Fraction, str and bool are refused, naming the field.

from decimal import Decimal  # noqa: E402
from fractions import Fraction  # noqa: E402


@pytest.mark.parametrize("bad", [Decimal("0.5"), Fraction(1, 3), Fraction(2, 1), "0.5", True])
def test_non_binary64_types_are_rejected(bad):
    with pytest.raises(ValueError, match="cost_usd") as info:
        ResourceVector(cost_usd=bad)
    assert repr(bad) not in str(info.value)
    with pytest.raises(ValueError, match="cost_usd"):
        ResourceConstraints(cost_usd=bad)
    with pytest.raises(ValueError, match="compute_seconds"):
        ResourceConstraints(compute_seconds=bad)


def test_numpy_scalars_follow_the_rule():
    np = pytest.importorskip("numpy")
    assert ResourceVector(cost_usd=np.int64(5)).cost_usd == 5
    assert ResourceVector(cost_usd=np.float32(0.5)).cost_usd == 0.5
    assert ResourceVector(cost_usd=np.float64(0.1)).cost_usd == 0.1
    with pytest.raises(ValueError, match=r"cost_usd .*2\*\*53") as info:
        ResourceVector(cost_usd=np.int64(2**53 + 3))
    assert str(2**53 + 3) not in str(info.value)
    with pytest.raises(ValueError, match=r"cost_usd .*2\*\*53"):
        ResourceConstraints(cost_usd=np.int64(2**53 + 3))
    with pytest.raises(ValueError, match="cost_usd"):
        ResourceVector(cost_usd=np.bool_(True))


def test_float32_inputs_become_plain_floats():
    """#143: a float32 cost or time input is stored as a Python float."""
    np = pytest.importorskip("numpy")
    f32 = np.float32(0.1)
    assert type(ResourceVector(cost_usd=f32).cost_usd) is float
    c = ResourceConstraints(cost_usd=f32, compute_seconds=f32)
    assert type(c.cost_usd) is float and type(c.compute_seconds) is float
    u = ResourceUsage(cost_usd=f32, compute_seconds=f32)
    assert type(u.cost_usd) is float and type(u.compute_seconds) is float
    u = ResourceUsage()
    u.add_cost(f32)
    u.add_compute_time(f32)
    u.add_api_call(cost=f32, tokens=1)
    assert type(u.cost_usd) is float and type(u.compute_seconds) is float
    assert u.cost_usd == 2 * float(f32)
    # np.float64 is already a float and keeps its type (unchanged since 0.5.0)
    assert type(ResourceVector(cost_usd=np.float64(0.1)).cost_usd) is np.float64


def test_float32_over_allocation_is_rejected():
    """#143: conservation runs at float64 precision for float32 inputs."""
    np = pytest.importorskip("numpy")
    from agent_contracts import Contract
    from agent_contracts.core.delegation_graph import DelegationGraph, FlowConservationError

    grant = np.float32(2.0**24)
    g = DelegationGraph(Contract(id="r", name="R", resources=ResourceConstraints(cost_usd=grant)))
    g.add_node("a")
    g.add_node("b")
    g.allocate(g.ROOT, "a", cost_usd=grant)
    with pytest.raises(FlowConservationError):
        g.allocate(g.ROOT, "b", cost_usd=np.float32(1.0))

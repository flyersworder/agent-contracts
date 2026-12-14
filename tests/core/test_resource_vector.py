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


# --------------------------------------------------------------- large integer costs
# Spend-certification fix wave 2, item 3: an int cost compared through
# `b + 1e-9` is rounded to a float, so 2**53 + 4 <= 2**53 + 3 came out True.


def test_le_large_integer_costs_compare_exactly():
    big = 2**53
    assert not (ResourceVector(cost_usd=big + 4) <= ResourceVector(cost_usd=big + 3))
    assert ResourceVector(cost_usd=big + 3) <= ResourceVector(cost_usd=big + 3)
    assert ResourceVector(cost_usd=big + 1) <= ResourceVector(cost_usd=big + 1)


def test_le_float_costs_keep_the_epsilon():
    assert ResourceVector(cost_usd=0.1 + 0.1 + 0.1) <= ResourceVector(cost_usd=0.3)
    assert ResourceVector(cost_usd=1.0 + 5e-10) <= ResourceVector(cost_usd=1)
    assert not (ResourceVector(cost_usd=1.0 + 2e-9) <= ResourceVector(cost_usd=1))


def test_zero_vector_keeps_an_int_cost_int():
    """The additive identity must not turn an int cost into a float."""
    big = 2**53
    total = ResourceVector.ZERO + ResourceVector(cost_usd=big + 3)
    assert total.cost_usd == big + 3
    assert isinstance(total.cost_usd, int)


# --------------------------------------------------------------- mixed int/float costs
# Spend-certification fix wave 3, item 1: a mixed comparison or sum is exact.


def test_le_mixed_int_float_cost_is_exact():
    from fractions import Fraction

    big = 2**53
    assert not (ResourceVector(cost_usd=float(big + 4)) <= ResourceVector(cost_usd=big + 3))
    assert ResourceVector(cost_usd=big + 4) <= ResourceVector(cost_usd=float(big + 4))
    assert ResourceVector(cost_usd=Fraction(1, 3)) <= ResourceVector(cost_usd=1)


def test_mixed_vector_sum_is_a_plain_number():
    """Fix wave 4 item 4 (RR3-N1): a public sum never carries a Fraction.

    Exactness is for decisions only; a public value is a float when a float
    took part and an int when every operand was an int.
    """
    from fractions import Fraction

    big = 2**53
    total = ResourceVector(cost_usd=big + 2) + ResourceVector(cost_usd=0.5)
    assert type(total.cost_usd) is float and total.cost_usd == (big + 2) + 0.5
    back = total - ResourceVector(cost_usd=0.5)
    assert type(back.cost_usd) is float
    ints = ResourceVector(cost_usd=big + 2) + ResourceVector(cost_usd=1)
    assert ints.cost_usd == big + 3 and type(ints.cost_usd) is int
    floats = ResourceVector(cost_usd=0.1) + ResourceVector(cost_usd=0.2)
    assert floats.cost_usd == 0.1 + 0.2 and isinstance(floats.cost_usd, float)
    same = ResourceVector(cost_usd=0.5) + ResourceVector.ZERO
    assert same.cost_usd == 0.5 and isinstance(same.cost_usd, float)
    mixed = ResourceVector(cost_usd=1) + ResourceVector(cost_usd=0.1)
    assert not isinstance(mixed.cost_usd, Fraction) and mixed.cost_usd == 1 + 0.1


def test_display_helper_never_raises_on_overflow():
    """Fix wave 4 item 3 (CX4-R2): a huge exact excess displays as a truncated int."""
    from fractions import Fraction

    from agent_contracts.core.resource_vector import _display

    huge = Fraction(10**400) + Fraction(1, 2)
    assert _display(huge, 0.5) == 10**400  # float() overflows: truncate toward zero
    assert _display(Fraction(3, 2), 0.5) == 1.5 and type(_display(Fraction(3, 2), 0.5)) is float
    assert _display(Fraction(6, 2), 1.5) == 3.0 and type(_display(Fraction(6, 2), 1.5)) is float
    assert _display(Fraction(6, 2), 1, 2) == 3 and type(_display(Fraction(6, 2), 1, 2)) is int
    assert _display(7, 1) == 7 and _display(0.25, 0.25) == 0.25

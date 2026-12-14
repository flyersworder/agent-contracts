from __future__ import annotations

import dataclasses

import pytest

from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Coverage,
    DerivedEvidence,
    Grant,
    Limit,
)
from agent_contracts.certification.replay import Excess, replay
from tests.certification.conftest import make_grant, make_record

ROOT = "root"


def grant_with(base: Grant | None = None, **limits: Limit) -> Grant:
    base = base or make_grant()
    merged = dict(base.limits)
    merged.update(limits)
    return dataclasses.replace(base, limits=merged)


def fin(value: float | int) -> Limit:
    return Limit(bound=Bound.FINITE, value=value)


UNB = Limit(bound=Bound.UNBOUNDED)
UNK = Limit(bound=Bound.UNKNOWN)


def test_time_only_grant_with_tokens_checks_nothing_conserved() -> None:
    grant = grant_with(
        tokens=UNB, cost_usd=UNB, tool_invocations=UNB, iterations=UNB, time_s=fin(600)
    )
    rec = make_record(
        grant=grant,
        consumption=Consumption(tokens=10_000, cost_usd=5.0, tool_invocations=99, iterations=50),
    )
    res = replay(rec)
    assert res.excesses == ()
    assert res.checked == frozenset()


def test_tool_cap_40_41() -> None:
    ok = replay(make_record(consumption=Consumption(tool_invocations=40)))
    assert ok.excesses == ()
    assert (ROOT, "tool_invocations") in ok.checked
    bad = replay(make_record(consumption=Consumption(tool_invocations=41)))
    assert len(bad.excesses) == 1
    e = bad.excesses[0]
    assert e == Excess(
        node=ROOT,
        dimension="tool_invocations",
        phase="agent",
        limit=40,
        used=41,
        out_flow=0,
        excess=1,
        tolerance=0.0,
        beyond_tolerance=1,
        floor=False,
    )


def test_named_once() -> None:
    rec = make_record(
        grant=grant_with(tool_invocations=fin(16), **{"tool:search": fin(16)}),
        consumption=Consumption(
            tool_invocations=16, per_tool={"search": 16}, per_tool_coverage=Coverage.EXHAUSTIVE
        ),
    )
    res = replay(rec)
    assert res.excesses == ()
    assert {(ROOT, "tool_invocations"), (ROOT, "tool:search")} <= res.checked


def _mixed(agg_limit: int):  # type: ignore[no-untyped-def]
    return make_record(
        grant=grant_with(tool_invocations=fin(agg_limit)),
        consumption=Consumption(
            tool_invocations=16,
            per_tool={"search": 10, "write": 6},
            per_tool_coverage=Coverage.PARTIAL,
            lower_bound=frozenset({"tool:write"}),
        ),
    )


def test_mixed_coverage_charging() -> None:
    assert replay(_mixed(16)).excesses == ()
    res = replay(_mixed(15))
    assert [(e.dimension, e.excess) for e in res.excesses] == [("tool_invocations", 1)]


def test_partial_absent_tool_unverifiable() -> None:
    cons = Consumption(
        tool_invocations=3, per_tool={"search": 3}, per_tool_coverage=Coverage.PARTIAL
    )
    rec = make_record(grant=grant_with(**{"tool:write": fin(5)}), consumption=cons)
    res = replay(rec)
    assert (ROOT, "tool:write") in res.unverifiable
    assert res.excesses == ()
    rec2 = make_record(grant=grant_with(**{"tool:search": fin(2)}), consumption=cons)
    res2 = replay(rec2)
    assert [e.dimension for e in res2.excesses] == ["tool:search"]


def test_exhaustive_absent_tool_is_zero() -> None:
    cons = Consumption(
        tool_invocations=3, per_tool={"search": 3}, per_tool_coverage=Coverage.EXHAUSTIVE
    )
    res = replay(make_record(grant=grant_with(**{"tool:write": fin(5)}), consumption=cons))
    assert (ROOT, "tool:write") in res.checked
    assert res.excesses == ()


def test_unknown_limit_unverifiable() -> None:
    res = replay(make_record(grant=grant_with(tokens=UNK)))
    assert (ROOT, "tokens") in res.unverifiable
    assert (ROOT, "tokens") not in res.checked


def test_finite_limit_missing_consumption_unverifiable() -> None:
    res = replay(make_record(consumption=Consumption(tokens=None, tool_invocations=1)))
    assert (ROOT, "tokens") in res.unverifiable
    assert res.excesses == ()


def test_floor_proves_violation() -> None:
    over = replay(
        make_record(
            consumption=Consumption(
                tool_invocations=41, lower_bound=frozenset({"tool_invocations"})
            )
        )
    )
    assert [(e.dimension, e.floor, e.used, e.excess) for e in over.excesses] == [
        ("tool_invocations", True, 41, 1)
    ]
    under = replay(
        make_record(
            consumption=Consumption(
                tool_invocations=39, lower_bound=frozenset({"tool_invocations"})
            )
        )
    )
    assert under.excesses == ()
    assert (ROOT, "tool_invocations") in under.unverifiable


def test_named_floor_with_unknown_aggregate() -> None:
    rec = make_record(
        grant=grant_with(**{"tool:write": fin(5)}),
        consumption=Consumption(
            tool_invocations=None,
            per_tool={"write": 6},
            per_tool_coverage=Coverage.PARTIAL,
            lower_bound=frozenset({"tool:write"}),
        ),
    )
    res = replay(rec)
    assert [(e.dimension, e.floor, e.limit, e.used) for e in res.excesses] == [
        ("tool:write", True, 5, 6)
    ]
    assert (ROOT, "tool_invocations") in res.unverifiable


def _derived(**kw: object) -> Consumption:
    ev: dict[str, object] = {
        "method": "m",
        "calibration": "c",
        "population": "p",
        "evidence": "e",
        "checked": True,
    }
    ev.update(kw)
    return Consumption(tokens=5000, derived={"tokens": DerivedEvidence(**ev)})  # type: ignore[arg-type]


def test_derived_needs_complete_evidence() -> None:
    assert (ROOT, "tokens") in replay(make_record(consumption=_derived(checked=False))).unverifiable
    assert (ROOT, "tokens") in replay(make_record(consumption=_derived(population=""))).unverifiable
    res = replay(make_record(consumption=_derived()))
    assert (ROOT, "tokens") in res.checked
    assert [e.dimension for e in res.excesses] == ["tokens"]


def test_skip_marks_unverifiable() -> None:
    rec = make_record(consumption=Consumption(tokens=5000))
    res = replay(rec, skip=frozenset({(None, "tokens")}))
    assert res.excesses == ()
    assert res.unverifiable[(ROOT, "tokens")] == "ingestion issue"
    res2 = replay(rec, skip=frozenset({(ROOT, "tokens")}))
    assert (ROOT, "tokens") in res2.unverifiable
    res3 = replay(rec, skip=frozenset({("other", "tokens")}))
    assert [e.dimension for e in res3.excesses] == ["tokens"]


def test_cost_epsilon() -> None:
    g = grant_with(cost_usd=fin(1.0))
    assert (
        replay(make_record(grant=g, consumption=Consumption(cost_usd=1.0 + 5e-10))).excesses == ()
    )
    over = replay(make_record(grant=g, consumption=Consumption(cost_usd=1.0 + 2e-9)))
    assert [e.dimension for e in over.excesses] == ["cost_usd"]
    fl = frozenset({"cost_usd"})
    under = replay(
        make_record(grant=g, consumption=Consumption(cost_usd=1.0 + 5e-10, lower_bound=fl))
    )
    assert under.excesses == ()
    assert (ROOT, "cost_usd") in under.unverifiable
    fover = replay(
        make_record(grant=g, consumption=Consumption(cost_usd=1.0 + 2e-9, lower_bound=fl))
    )
    assert [(e.dimension, e.floor) for e in fover.excesses] == [("cost_usd", True)]


def test_derived_incomplete_on_tool_is_unverifiable_and_uncharged() -> None:
    bad = DerivedEvidence(method="m", calibration="", population="", evidence="", checked=False)
    cons = Consumption(
        tool_invocations=5,
        per_tool={"x": 5},
        per_tool_coverage=Coverage.EXHAUSTIVE,
        derived={"tool:x": bad},
    )
    rec = make_record(
        grant=grant_with(tool_invocations=fin(5), **{"tool:x": fin(10)}), consumption=cons
    )
    res = replay(rec)
    assert (ROOT, "tool:x") in res.unverifiable
    assert (ROOT, "tool:x") not in res.checked
    assert (ROOT, "tool_invocations") in res.checked
    assert res.excesses == ()
    # its calls remain in the aggregate (charged anonymously): cap 4 on 5 still fails
    res2 = replay(make_record(grant=grant_with(tool_invocations=fin(4)), consumption=cons))
    assert [(e.dimension, e.used) for e in res2.excesses] == [("tool_invocations", 5)]


def test_skip_keeps_proven_floor() -> None:
    rec = make_record(consumption=Consumption(tokens=5000, lower_bound=frozenset({"tokens"})))
    res = replay(rec, skip=frozenset({(None, "tokens")}))
    assert [(e.dimension, e.floor) for e in res.excesses] == [("tokens", True)]
    low = make_record(consumption=Consumption(tokens=500, lower_bound=frozenset({"tokens"})))
    res2 = replay(low, skip=frozenset({(None, "tokens")}))
    assert res2.excesses == ()
    assert res2.unverifiable[(ROOT, "tokens")] == "ingestion issue"


def test_skip_on_tool_floor() -> None:
    cons = Consumption(
        per_tool={"w": 6}, per_tool_coverage=Coverage.PARTIAL, lower_bound=frozenset({"tool:w"})
    )
    rec = make_record(grant=grant_with(**{"tool:w": fin(5)}), consumption=cons)
    res = replay(rec, skip=frozenset({(None, "tool:w")}))
    assert [(e.dimension, e.floor) for e in res.excesses] == [("tool:w", True)]


def test_implicit_aggregate_floor() -> None:
    cons = Consumption(
        tool_invocations=None, per_tool={"a": 30, "b": 11}, per_tool_coverage=Coverage.PARTIAL
    )
    res = replay(make_record(consumption=cons))
    assert [(e.dimension, e.floor, e.used) for e in res.excesses] == [
        ("tool_invocations", True, 41)
    ]
    ok = Consumption(tool_invocations=None, per_tool={"a": 3}, per_tool_coverage=Coverage.PARTIAL)
    res2 = replay(make_record(consumption=ok))
    assert res2.unverifiable[(ROOT, "tool_invocations")] == "not recorded"


def test_iterations_cap() -> None:
    g = grant_with(iterations=fin(5))
    res = replay(make_record(grant=g, consumption=Consumption(iterations=6)))
    assert [(e.dimension, e.limit, e.used) for e in res.excesses] == [("iterations", 5, 6)]
    assert replay(make_record(grant=g, consumption=Consumption(iterations=5))).excesses == ()


def test_not_applicable_dimension_ignored() -> None:
    na = Limit(bound=Bound.NOT_APPLICABLE)
    res = replay(make_record(grant=grant_with(tokens=na), consumption=Consumption(tokens=10**9)))
    assert res.excesses == ()
    assert all(d != "tokens" for _, d in res.checked)
    assert all(d != "tokens" for _, d in res.unverifiable)


_BAD = DerivedEvidence(method="m", calibration="", population="", evidence="", checked=False)
_P = Coverage.PARTIAL
_SK_A = frozenset({(None, "tool:a")})


def _agg(res: object) -> list[tuple[str, int | float, bool]]:
    return [(e.dimension, e.used, e.floor) for e in res.excesses]  # type: ignore[attr-defined]


def test_a1_skipped_tool_does_not_feed_implicit_floor() -> None:
    cons = Consumption(per_tool={"a": 30, "b": 20}, per_tool_coverage=_P)
    g = grant_with(**{"tool:a": fin(100)})
    res = replay(make_record(grant=g, consumption=cons), skip=_SK_A)
    assert res.excesses == ()
    assert res.unverifiable[(ROOT, "tool_invocations")] == "not recorded"
    assert res.unverifiable[(ROOT, "tool:a")] == "ingestion issue"


def test_a2_skipped_tool_without_limit() -> None:
    cons = Consumption(per_tool={"a": 30, "b": 20}, per_tool_coverage=_P)
    res = replay(make_record(consumption=cons), skip=_SK_A)
    assert res.excesses == ()
    assert res.unverifiable[(ROOT, "tool_invocations")] == "not recorded"


def test_a6_aggregate_and_tool_skipped() -> None:
    cons = Consumption(per_tool={"a": 30, "b": 20}, per_tool_coverage=_P)
    g = grant_with(**{"tool:a": fin(100)})
    skip = frozenset({(None, "tool:a"), (None, "tool_invocations")})
    res = replay(make_record(grant=g, consumption=cons), skip=skip)
    assert res.excesses == ()
    assert res.unverifiable[(ROOT, "tool_invocations")] == "ingestion issue"


def test_d2_skip_does_not_bypass_derived_gate_on_floor() -> None:
    cons = Consumption(tokens=10**9, lower_bound=frozenset({"tokens"}), derived={"tokens": _BAD})
    res = replay(make_record(consumption=cons), skip=frozenset({(None, "tokens")}))
    assert res.excesses == ()
    assert (ROOT, "tokens") in res.unverifiable


def test_d3_incomplete_derived_tool_floor_unusable() -> None:
    cons = Consumption(
        per_tool={"a": 50},
        per_tool_coverage=_P,
        lower_bound=frozenset({"tool:a"}),
        derived={"tool:a": _BAD},
    )
    g = grant_with(**{"tool:a": fin(5)})
    for skip in (frozenset(), _SK_A):
        res = replay(make_record(grant=g, consumption=cons), skip=skip)
        assert res.excesses == ()
        assert (ROOT, "tool:a") in res.unverifiable


def test_f_aggregate_floor_and_larger_named_sum() -> None:
    cons = Consumption(
        tool_invocations=10,
        per_tool={"a": 50},
        per_tool_coverage=_P,
        lower_bound=frozenset({"tool_invocations"}),
    )
    assert _agg(replay(make_record(consumption=cons))) == [("tool_invocations", 50, True)]


def test_g_skipped_exact_aggregate_uses_trusted_named_sum() -> None:
    cons = Consumption(tool_invocations=50, per_tool={"a": 45}, per_tool_coverage=_P)
    res = replay(make_record(consumption=cons), skip=frozenset({(None, "tool_invocations")}))
    assert _agg(res) == [("tool_invocations", 45, True)]


def test_e_incomplete_aggregate_uses_usable_named_sum() -> None:
    cons = Consumption(per_tool={"a": 50}, per_tool_coverage=_P, derived={"tool_invocations": _BAD})
    assert _agg(replay(make_record(consumption=cons))) == [("tool_invocations", 50, True)]


def test_skipped_named_tool_leaves_exact_aggregate_authoritative() -> None:
    cons = Consumption(tool_invocations=12, per_tool={"a": 8, "b": 3}, per_tool_coverage=_P)
    g12 = grant_with(tool_invocations=fin(12), **{"tool:a": fin(5)})
    ok = replay(make_record(grant=g12, consumption=cons), skip=_SK_A)
    assert ok.excesses == ()
    assert (ROOT, "tool_invocations") in ok.checked
    g11 = grant_with(tool_invocations=fin(11), **{"tool:a": fin(5)})
    bad = replay(make_record(grant=g11, consumption=cons), skip=_SK_A)
    assert [(e.dimension, e.used, e.floor) for e in bad.excesses] == [
        ("tool_invocations", 12, False)
    ]


# ---------------------------------------------------------------- fix wave, item 1
# Large integer counts are compared int against int: `b + 0.0` rounds 2**53 + 3 up.

BIG = 2**53


def test_large_count_one_over_is_violated() -> None:
    rec = make_record(
        grant=make_grant(tokens=BIG + 3),
        consumption=Consumption(tokens=BIG + 4, elapsed_s=1.0),
    )
    res = replay(rec)
    assert [(e.dimension, e.excess, e.floor) for e in res.excesses] == [("tokens", 1, False)]


def test_large_count_at_the_grant_is_within() -> None:
    rec = make_record(
        grant=make_grant(tokens=BIG + 1),
        consumption=Consumption(tokens=BIG + 1, elapsed_s=1.0),
    )
    res = replay(rec)
    assert res.excesses == ()
    assert (ROOT, "tokens") in res.checked


def test_large_count_floor_one_over_is_violated() -> None:
    rec = make_record(
        grant=make_grant(tokens=BIG + 3),
        consumption=Consumption(tokens=BIG + 4, lower_bound=frozenset({"tokens"}), elapsed_s=1.0),
    )
    res = replay(rec)
    assert [(e.dimension, e.excess, e.floor) for e in res.excesses] == [("tokens", 1, True)]


def test_large_count_floor_at_the_grant_is_unverifiable_not_violated() -> None:
    rec = make_record(
        grant=make_grant(tokens=BIG + 1),
        consumption=Consumption(tokens=BIG + 1, lower_bound=frozenset({"tokens"}), elapsed_s=1.0),
    )
    res = replay(rec)
    assert res.excesses == ()
    assert res.unverifiable[(ROOT, "tokens")] == "lower bound within the limit"


@pytest.mark.parametrize(
    ("grant", "spend"),
    [
        (BIG + 3, BIG + 4),  # CX2-3: int grant and int spend above 2**53
        (BIG + 3, float(BIG + 4)),  # CX3-1 single node: int grant, float spend
        (float(BIG + 4), BIG + 4),  # an int spend above 2**53 under a float grant
    ],
)
def test_unrepresentable_cost_scenarios_are_rejected(grant: object, spend: object) -> None:
    """Fix wave 5: a cost above 2**53 as an int is rejected at input, never judged."""
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53") as info:
        make_record(grant=grant_with(cost_usd=fin(grant)), consumption=Consumption(cost_usd=spend))
    assert str(BIG + 3) not in str(info.value) and str(BIG + 4) not in str(info.value)


def test_representable_int_cost_compares_as_a_float() -> None:
    g = grant_with(cost_usd=fin(BIG - 2))
    over = replay(make_record(grant=g, consumption=Consumption(cost_usd=BIG)))
    assert [(e.dimension, e.excess) for e in over.excesses] == [("cost_usd", 2)]
    at = replay(make_record(grant=g, consumption=Consumption(cost_usd=float(BIG - 2))))
    assert at.excesses == ()


def test_huge_counts_replay_in_bulk() -> None:
    """Fix wave 3 item 6 (CX3-8): replay is O(nodes + named tools), not O(count)."""
    import time

    big = 2**53 + 4
    rec = make_record(
        consumption=Consumption(
            tokens=1,
            cost_usd=0.1,
            iterations=big,
            tool_invocations=big,
            per_tool={"w": big - 1},
            per_tool_coverage=Coverage.PARTIAL,
            elapsed_s=1.0,
        ),
    )
    start = time.perf_counter()
    res = replay(rec)
    assert time.perf_counter() - start < 1.0
    assert {e.dimension: e.used for e in res.excesses} == {
        "iterations": big,
        "tool_invocations": big,
    }


def test_display_helper_never_raises_on_overflow() -> None:
    """Fix wave 4 item 3, kept in wave 5 on the certification helper."""
    from fractions import Fraction

    from agent_contracts.certification.replay import _display

    huge = Fraction(10**400) + Fraction(1, 2)
    assert _display(huge, 0.5) == 10**400  # float() overflows: truncate toward zero
    assert _display(Fraction(3, 2), 0.5) == 1.5 and type(_display(Fraction(3, 2), 0.5)) is float
    assert _display(Fraction(6, 2), 1.5) == 3.0 and type(_display(Fraction(6, 2), 1.5)) is float
    assert _display(Fraction(6, 2), 1, 2) == 3 and type(_display(Fraction(6, 2), 1, 2)) is int
    assert _display(7, 1) == 7 and _display(0.25, 0.25) == 0.25

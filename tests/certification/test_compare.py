from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from typing import TYPE_CHECKING, Any

import pytest

from agent_contracts.certification import (
    CertificationConfig,
    Consumption,
    Derivation,
    IngestionResult,
    Stop,
    StopStatus,
    compare_arms,
)
from tests.certification.conftest import make_grant, make_record

if TYPE_CHECKING:
    from agent_contracts.certification.model import Grant


def cfg(**kw: object) -> CertificationConfig:
    base: dict[str, object] = {"attempt": "last", "missing": "exclude"}
    base.update(kw)
    return CertificationConfig(**base)  # type: ignore[arg-type]


def ing(*records: Any) -> IngestionResult:
    return IngestionResult(
        records=records, issues=(), source_counts={"s": len(records)}, adapters={"test": "1"}
    )


AGENT_STOP = Stop(dimension="time_s", phase="agent", source_event="e")


def rec(arm: str, task: str, score: float | None, repeat: str = "0", **kw: Any) -> Any:
    kw.setdefault("run_id", f"{arm}-{task}-{repeat}-{kw.get('attempt', 1)}")
    return make_record(arm=arm, task_id=task, repeat=repeat, score=score, **kw)


def stopped(arm: str, task: str, score: float | None, repeat: str = "0", **kw: Any) -> Any:
    return rec(arm, task, score, repeat, stops=(AGENT_STOP,), **kw)


# ---------------------------------------------------------------- validation


def test_one_comparison_only() -> None:
    data = ing(rec("a", "t", 1.0), make_record(arm="b", comparison="other", run_id="x"))
    with pytest.raises(ValueError, match="arms present"):
        compare_arms(data, cfg())


def test_reference_must_exist() -> None:
    with pytest.raises(ValueError, match=r"arms present: \['a', 'b'\]"):
        compare_arms(ing(rec("a", "t", 1.0), rec("b", "t", 1.0)), cfg(reference="zzz"))


def test_one_arm_rejected() -> None:
    with pytest.raises(ValueError, match=r"arms present: \['a'\]"):
        compare_arms(ing(rec("a", "t", 1.0)), cfg())


def test_empty_population() -> None:
    data = ing(rec("a", "t", 1.0), rec("b", "t", None))
    rep = compare_arms(data, cfg(missing="complete_case"))
    assert "no eligible tasks" in " ".join(rep.notes)
    assert rep.c1["a"]["certified"] == 1
    assert rep.c3 == () and rep.c5["original"].scores == {}


# ---------------------------------------------------------------- C1 / C2


def test_c1_selected_only() -> None:
    bad = rec("a", "t", 1.0, attempt=1, consumption=Consumption(tokens=5000, elapsed_s=1.0))
    good = rec("a", "t", 1.0, attempt=2)
    rep = compare_arms(ing(bad, good, rec("b", "t", 1.0)), cfg(attempt="last"))
    assert rep.c1["a"]["violated"] == 0 and rep.c1["a"]["certified"] == 1
    assert len(rep.certification.certificates) == 3
    assert any(c.verdict.value == "violated" for c in rep.certification.certificates)


def test_c1_label_breakdown() -> None:
    over = Consumption(tokens=5000, cost_usd=0.1, tool_invocations=1, iterations=1, elapsed_s=1.0)
    stops = (Stop(dimension="tokens", phase="agent", source_event="e"),)
    data = ing(
        rec("a", "t1", 1.0, consumption=over),
        rec("a", "t2", 1.0, consumption=over, stops=stops),
        rec("a", "t3", 1.0, consumption=over, stop_status=StopStatus.NOT_REPORTED),
        rec("b", "t1", 1.0),
    )
    row = compare_arms(data, cfg()).c1["a"]
    assert row["violated"] == 3
    assert (row["no stop recorded"], row["stopped late"], row["stop status unknown"]) == (1, 1, 1)


def test_c2_agent_only() -> None:
    verifier = Stop(dimension="time_s", phase="verifier", source_event="v")
    data = ing(
        rec("a", "t1", 1.0, stops=(verifier,)),
        stopped("a", "t2", 0.0),
        rec("a", "t3", 1.0, stop_status=StopStatus.NOT_REPORTED),
        rec("b", "t1", 1.0),
    )
    rep = compare_arms(data, cfg(reference="b"))
    assert rep.stops_by_phase["a"] == {"agent": 1, "setup": 0, "verifier": 1}
    sr = rep.c2["a"]
    assert (sr.n_selected, sr.n_observed, sr.n_not_reported, sr.n_agent_stopped) == (3, 2, 1, 1)
    assert sr.rate == pytest.approx(0.5) and sr.accuracy_on_stopped == pytest.approx(0.0)
    assert rep.c2["b"].rate == pytest.approx(0.0) and rep.c2["b"].accuracy_on_stopped is None
    # the verifier-only run is stopped for no C3/C4 purpose
    only_verifier = compare_arms(
        ing(rec("a", "t1", 0.0, stops=(verifier,)), rec("b", "t1", 1.0)), cfg(reference="b")
    )
    assert only_verifier.c2["a"].n_agent_stopped == 0
    assert only_verifier.c3[0].reversal == "none"
    assert only_verifier.c4[0].stopped_tasks == 0  # type: ignore[index]


# ---------------------------------------------------------------- C3


def _bound_fixture(n_stopped: int) -> Any:
    rows = [rec("a", f"t{i}", 1.0 if i < 8 else 0.0) for i in range(10)]
    for i in range(10):
        solved = i < 6
        if not solved and i - 6 < n_stopped:
            rows.append(stopped("b", f"t{i}", 0.0))
        else:
            rows.append(rec("b", f"t{i}", 1.0 if solved else 0.0))
    return ing(*rows)


def test_c3_bound() -> None:
    (pb,) = compare_arms(_bound_fixture(3), cfg()).c3
    assert (pb.higher, pb.lower) == ("a", "b")
    assert pb.gap == pytest.approx(0.2)
    assert pb.bound_gap == pytest.approx(-0.1) and pb.reversal == "strict"
    (pb,) = compare_arms(_bound_fixture(2), cfg()).c3
    assert pb.bound_gap == pytest.approx(0.0) and pb.reversal == "tie"
    (pb,) = compare_arms(_bound_fixture(1), cfg()).c3
    assert pb.bound_gap == pytest.approx(0.1) and pb.reversal == "none"


@pytest.mark.parametrize("policy", ["as_failure", "exclude", "complete_case"])
def test_unscored_stopped_violated_is_inert(policy: str) -> None:
    def build(poke: bool) -> IngestionResult:
        extra: dict[str, Any] = {}
        if poke:
            extra = {
                "stops": (AGENT_STOP,),
                "grant": make_grant(tokens=1),
            }
        rows = [
            rec("a", "t1", 1.0),
            rec("a", "t2", 1.0),
            rec("a", "t3", 1.0),
            rec("b", "t1", 1.0),
            stopped("b", "t2", 0.0),
            rec("b", "t3", None, **extra),
        ]
        return ing(*rows)

    config = cfg(missing=policy)
    before, after = compare_arms(build(False), config), compare_arms(build(True), config)
    assert before.c3 == after.c3
    assert before.c5 == after.c5
    assert before.c1["b"] != after.c1["b"]  # diagnostics do move


# ---------------------------------------------------------------- C4


def test_c4_signed() -> None:
    rows = []
    for i in range(18):
        t = f"t{i}"
        if i < 10:  # reference wins, comparator stopped
            rows += [rec("ref", t, 1.0), stopped("cmp", t, 0.0)]
        else:  # reference loses 8 others, comparator not stopped
            rows += [rec("ref", t, 0.0), rec("cmp", t, 1.0)]
    # 10 wins on stopped tasks, 8 losses elsewhere: net 2
    (c,) = compare_arms(ing(*rows), cfg(reference="ref")).c4  # type: ignore[misc]
    assert c.net_on_stopped == 10 and c.net_total == 2
    assert c.ratio == pytest.approx(5.0) and isinstance(c.ratio, Fraction)
    assert c.note is not None and ">100%" in c.note
    assert (c.shared_tasks, c.stopped_tasks) == (18, 10)
    assert c.lead_pp_stopped == pytest.approx(100.0)
    assert c.lead_pp_total == pytest.approx(100 * 2 / 18)

    flipped = []
    for i in range(18):
        t = f"t{i}"
        if i < 10:
            flipped += [rec("ref", t, 1.0), stopped("cmp", t, 0.0)]
        else:
            flipped += [rec("ref", t, 0.0), rec("cmp", t, 1.0)]
    flipped += [rec("ref", "x", 0.0), rec("cmp", "x", 1.0)]
    flipped += [rec("ref", "y", 0.0), rec("cmp", "y", 1.0)]
    (c,) = compare_arms(ing(*flipped), cfg(reference="ref")).c4  # type: ignore[misc]
    assert c.net_total == 0 and c.ratio is None and c.note is not None


def test_c4_none_without_reference() -> None:
    assert compare_arms(ing(rec("a", "t", 1.0), rec("b", "t", 0.0)), cfg()).c4 is None


@pytest.mark.parametrize("policy", ["exclude", "as_failure", "complete_case"])
def test_c4_unequal_repeats_and_no_shared_tasks(policy: str) -> None:
    rows = [
        rec("ref", "t1", 1.0, "0"),
        rec("ref", "t1", 0.0, "1"),
        stopped("cmp", "t1", 0.0, "0"),
        rec("ref", "only_ref", 1.0),
        rec("cmp", "only_cmp", 1.0),
    ]
    (c,) = compare_arms(ing(*rows), cfg(reference="ref", missing=policy)).c4  # type: ignore[misc]
    assert c.shared_tasks == 1 and c.net_total == Fraction(1, 2)
    assert c.net_on_stopped == Fraction(1, 2) and c.ratio == 1

    disjoint = [rec("ref", "x", 1.0), rec("cmp", "y", 1.0)]
    (c,) = compare_arms(ing(*disjoint), cfg(reference="ref", missing=policy)).c4  # type: ignore[misc]
    assert c.shared_tasks == 0 and c.ratio is None and c.note is not None
    assert "undefined" in c.note and "not positive" not in c.note
    assert c.lead_pp_total is None and c.lead_pp_stopped is None


def test_c4_pair_intersection_ignores_third_arm() -> None:
    rows = [
        rec("ref", "t1", 1.0),
        rec("ref", "t2", 1.0),
        rec("cmp", "t1", 0.0),
        rec("cmp", "t2", 0.0),
        rec("third", "t1", 1.0),  # no t2 for the third arm
    ]
    for policy in ("exclude", "as_failure", "complete_case"):
        cs = compare_arms(ing(*rows), cfg(reference="ref", missing=policy)).c4
        by_other = {c.other: c for c in cs}  # type: ignore[union-attr]
        assert by_other["cmp"].shared_tasks == 2
        assert by_other["third"].shared_tasks == 1


# ---------------------------------------------------------------- C5


def _nine_x_grant(time_s: float) -> Grant:
    return replace(make_grant(time_s=time_s), derivation=Derivation(adapter="t@1", formula="f"))


def _timed(arm: str, task: str, score: float, elapsed: float, **kw: Any) -> Any:
    return rec(
        arm,
        task,
        score,
        consumption=Consumption(
            tokens=1, cost_usd=0.0, tool_invocations=1, iterations=1, elapsed_s=elapsed
        ),
        **kw,
    )


def test_c5_standard() -> None:
    std, nine = make_grant(time_s=900), make_grant(time_s=8100)
    rows = []
    for i in range(4):  # 9x arm: all solved, two beyond the standard 900 s + 60 s
        elapsed = 1000.0 if i < 2 else 500.0
        rows.append(_timed("nine", f"t{i}", 1.0, elapsed, grant=nine, standard_grant=std))
    for i in range(4):  # standard arm: 3/4 solved
        rows.append(_timed("std", f"t{i}", 1.0 if i < 3 else 0.0, 500.0, grant=std))
    rows.append(rec("std", "t9", None))  # unscored: never counted by C5
    rep = compare_arms(ing(*rows), cfg(time_tolerance_s=60.0))
    c5 = rep.c5
    assert c5["original"].scores == {"nine": 1.0, "std": 0.75}
    assert c5["applied"].scores["nine"] == pytest.approx(1.0)  # 9x grant: no violation
    assert c5["standard"].scores == {"nine": pytest.approx(0.5), "std": pytest.approx(0.75)}
    assert c5["standard"].ranks == {"nine": 2, "std": 1}
    assert c5["standard"].reversals == (("nine", "std"),) and c5["standard"].ties == ()
    assert c5["standard"].n_rescored == {"nine": 2, "std": 0}
    assert c5["standard"].n_unknown_standard == {"nine": 0, "std": 4}  # std arm: no standard grant
    assert c5["original"].ranks == {"nine": 1, "std": 2}


def test_c5_applied_ties_and_counts() -> None:
    over = Consumption(tokens=5000, cost_usd=0.1, tool_invocations=1, iterations=1, elapsed_s=1.0)
    std = make_grant()
    rows = [
        rec("a", "t1", 1.0, consumption=over, standard_grant=std),  # violates applied + standard
        rec("a", "t2", 1.0),
        rec("b", "t1", 1.0),
        rec("b", "t2", 0.0),
        rec(
            "b",
            "t3",
            1.0,
            standard_grant=std,
            consumption=Consumption(tokens=5, cost_usd=0.0, tool_invocations=1, iterations=1),
        ),
        rec("a", "t3", 1.0, standard_grant=std),
    ]
    rep = compare_arms(ing(*rows), cfg())
    applied = rep.c5["applied"]
    assert applied.scores["a"] == pytest.approx(2 / 3)
    assert applied.scores["b"] == pytest.approx(2 / 3)
    assert applied.ranks == {"a": 1, "b": 1} and applied.ties == (("a", "b"),)
    assert applied.reversals == () and applied.n_rescored["a"] == 1
    # b's t3 has no elapsed_s: time is not measured against the finite standard limit
    assert rep.c5["standard"].n_missing_measurement["b"] == 1


# ---------------------------------------------------------------- C6


def test_c6_paired_mismatch() -> None:
    rows = []
    for i, (va, vb) in enumerate([("x", "y"), ("y", "x"), ("x", "y"), ("y", "x")]):
        rows.append(rec("A", f"t{i}", 1.0, provenance={"provider_tag": va}))
        rows.append(rec("B", f"t{i}", 1.0, provenance={"provider_tag": vb}))
    rows.append(rec("A", "t9", 1.0))
    rep = compare_arms(ing(*rows), cfg(provenance_fields=("provider_tag",)))
    p = rep.c6["provider_tag"]
    assert dict(p.marginal["A"]) == {"x": 2, "y": 2, "<missing>": 1}
    assert dict(p.marginal["B"]) == {"x": 2, "y": 2}
    assert p.paired_mismatch_share[("A", "B")] == pytest.approx(1.0)


# ---------------------------------------------------------------- C7


def test_c7_counts() -> None:
    rows = [
        rec("a", "t1", 1.0, consumption=Consumption(tokens=100, elapsed_s=10.0)),
        rec("a", "t2", 1.0, consumption=Consumption(tokens=300, elapsed_s=20.0)),
        rec(
            "a",
            "t3",
            1.0,
            consumption=Consumption(tokens=900, elapsed_s=30.0, lower_bound=frozenset({"tokens"})),
        ),
        rec("a", "t4", 1.0, consumption=Consumption(elapsed_s=40.0)),
        rec("b", "t1", 1.0),
    ]
    rows[0] = replace(rows[0], grant=make_grant(tokens=1000))
    rows[3] = replace(rows[3], grant=make_grant(tokens=0))
    stat = compare_arms(ing(*rows), cfg()).c7["a"]["tokens"]
    assert stat.n_recorded == 2 and stat.median == pytest.approx(200.0)
    assert stat.n_floor == 1
    assert stat.n_eligible == 3  # the zero limit is not eligible
    assert stat.n_used == 2  # eligible and exact
    assert stat.median_utilisation == pytest.approx(0.2)
    assert compare_arms(ing(*rows), cfg()).c7["a"]["time_s"].n_recorded == 4


# ---------------------------------------------------------------- late stops


def test_late_stop_summary() -> None:
    def late(arm: str, task: str, dim: str, over: Any, adapter: str, floor: bool = False) -> Any:
        grant = replace(
            make_grant(), derivation=Derivation(adapter=adapter, formula="f", inputs={"m": 1})
        )
        if dim == "time_s":
            cons = Consumption(
                tokens=1, cost_usd=0.0, tool_invocations=1, iterations=1, elapsed_s=600 + over
            )
            if floor:
                cons = replace(cons, lower_bound=frozenset({"time_s"}))
        else:
            cons = Consumption(
                tokens=1000 + over, cost_usd=0.0, tool_invocations=1, iterations=1, elapsed_s=1.0
            )
        return rec(
            arm,
            task,
            0.0,
            grant=grant,
            consumption=cons,
            stops=(Stop(dimension=dim, phase="agent", source_event="e"),),
        )

    rows = [
        late("a", "t1", "time_s", 10, "h@1"),
        late("a", "t2", "time_s", 30, "h@1"),
        late("a", "t3", "tokens", 5, "h@1"),
        late("b", "t1", "time_s", 90, "k@1", floor=True),
        late("b", "t2", "time_s", 70, "k@1", floor=True),
    ]
    summary = compare_arms(ing(*rows), cfg()).late_stops
    (h_key,) = [k for k in summary if k.startswith("h@1")]
    (k_key,) = [k for k in summary if k.startswith("k@1")]
    assert summary[h_key]["time_s"].count == 2
    assert summary[h_key]["time_s"].median_excess == pytest.approx(20.0)
    assert summary[h_key]["time_s"].max_excess == pytest.approx(30.0)
    assert summary[h_key]["tokens"].count == 1
    assert summary[h_key]["tokens"].median_excess == pytest.approx(5.0)
    assert summary[k_key]["time_s"].n_floor == 2
    assert summary[k_key]["time_s"].median_excess is None
    assert summary[k_key]["time_s"].max_excess is None


# ---------------------------------------------------------------- fix round 1


def test_c4_manifest_absent_cell_counts_as_counted() -> None:
    # a manifest-absent cell is a counted cell (as_failure scores it 0), so the task is shared
    rows = [rec("ref", "t1", 1.0), rec("cmp", "t2", 1.0)]
    manifest = frozenset({("ref", "t1", "0"), ("cmp", "t1", "0"), ("cmp", "t2", "0")})
    (c,) = compare_arms(
        ing(*rows), cfg(reference="ref", missing="as_failure", manifest=manifest)
    ).c4  # type: ignore[misc]
    assert c.shared_tasks == 1 and c.net_total == 1


def test_c4_note_when_ratio_negative() -> None:
    rows = [
        rec("ref", "t1", 0.0),
        stopped("cmp", "t1", 1.0),  # reference loses on the stopped task
        rec("ref", "t2", 1.0),
        rec("cmp", "t2", 0.0),
        rec("ref", "t3", 1.0),
        rec("cmp", "t3", 0.0),
    ]
    (c,) = compare_arms(ing(*rows), cfg(reference="ref")).c4  # type: ignore[misc]
    assert c.net_total == 1 and c.net_on_stopped == -1 and c.ratio == -1
    assert c.note is not None and "negative" in c.note


def test_c3_tie_emits_both_directions() -> None:
    rows = [rec("a", "t1", 1.0), stopped("a", "t2", 0.0), rec("b", "t1", 1.0)]
    rows += [stopped("b", "t2", 0.0)]
    rep = compare_arms(ing(*rows), cfg())
    assert {(p.higher, p.lower) for p in rep.c3} == {("a", "b"), ("b", "a")}
    # on a tie any flip is a strict reversal in the direction it is applied
    assert all(p.gap == 0.0 and p.reversal == "strict" for p in rep.c3)
    assert any("baseline tie" in n and "'a'" in n and "'b'" in n for n in rep.notes)
    # renaming the arms changes nothing but the names
    swapped = [replace(r, arm={"a": "z", "b": "y"}[r.arm], run_id="r" + r.run_id) for r in rows]
    other = compare_arms(ing(*swapped), cfg())
    assert [(p.reversal, p.bound_gap) for p in other.c3] == [
        (p.reversal, p.bound_gap) for p in rep.c3
    ]


def test_c3_decided_on_fractions_not_floats() -> None:
    # arm a: task scores 1/10 and 1/5, mean exactly 3/20 (float: (0.1 + 0.2) / 2 is 0.15000000000000002)
    rows = [rec("a", "t0", 1.0 if rp == 0 else 0.0, str(rp)) for rp in range(10)]
    rows += [rec("a", "t1", 1.0 if rp == 0 else 0.0, str(rp)) for rp in range(5)]
    # arm b: one task, 20 repeats, none solved, 3 agent-stopped: flipped it is exactly 3/20
    rows += [(stopped if rp < 3 else rec)("b", "u", 0.0, str(rp)) for rp in range(20)]
    (pb,) = compare_arms(ing(*rows), cfg()).c3
    assert (pb.higher, pb.lower) == ("a", "b")
    assert pb.bound_gap == 0.0 and pb.reversal == "tie"


def test_late_stop_key_is_order_independent() -> None:
    def late(arm: str, task: str, inputs: dict[str, Any], version: str | None = None) -> Any:
        grant = replace(
            make_grant(),
            derivation=Derivation(
                adapter="h@1", formula="f", inputs=inputs, harness_version=version
            ),
        )
        cons = Consumption(
            tokens=1, cost_usd=0.0, tool_invocations=1, iterations=1, elapsed_s=610.0
        )
        return rec(arm, task, 0.0, grant=grant, consumption=cons, stops=(AGENT_STOP,))

    rows = [
        late("a", "t1", {"cfg": {"x": 1, "y": 2}}),
        late("a", "t2", {"cfg": {"y": 2, "x": 1}}),  # same inputs, other insertion order
        late("a", "t3", {"cfg": {"x": 1, "y": 3}}),  # differs only in inputs
        late("b", "t1", {"cfg": {"x": 1, "y": 2}}, version="v2"),  # differs only in version
    ]
    summary = compare_arms(ing(*rows), cfg()).late_stops
    assert len(summary) == 3
    assert sorted(g["time_s"].count for g in summary.values()) == [1, 1, 2]


def test_c6_mismatch_is_per_task() -> None:
    rows = []
    for rp, (va, vb) in enumerate([("x", "x"), ("x", "y")]):  # task t1: differs on one repeat
        rows.append(rec("A", "t1", 1.0, str(rp), provenance={"p": va}))
        rows.append(rec("B", "t1", 1.0, str(rp), provenance={"p": vb}))
    for rp in range(2):  # task t2: identical
        rows.append(rec("A", "t2", 1.0, str(rp), provenance={"p": "x"}))
        rows.append(rec("B", "t2", 1.0, str(rp), provenance={"p": "x"}))
    rep = compare_arms(ing(*rows), cfg(provenance_fields=("p",)))
    assert rep.c6["p"].paired_mismatch_share[("A", "B")] == pytest.approx(0.5)


def test_c5_standard_grant_that_bounds_nothing_is_inert() -> None:
    from agent_contracts.certification.model import Bound, Grant, Limit

    open_grant = Grant(
        limits={
            k: Limit(bound=Bound.UNBOUNDED)
            for k in ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s")
        },
        derivation=Derivation(adapter="t@1", formula="f"),
    )
    rows = [
        rec("a", "t1", 1.0, standard_grant=open_grant),
        rec("a", "t2", 1.0, standard_grant=open_grant),
        rec("b", "t1", 0.0),
        rec("b", "t2", 0.0),
    ]
    std = compare_arms(ing(*rows), cfg()).c5["standard"]
    assert std.scores["a"] == 1.0
    assert std.n_rescored["a"] == 0
    assert std.n_missing_measurement["a"] == 0


def test_arm_without_counted_tasks_is_named_in_notes() -> None:
    rows = [rec("a", "t1", 1.0), rec("b", "t1", 0.0), rec("c", "t1", None)]
    rep = compare_arms(ing(*rows), cfg())
    assert any("'c'" in n and "no counted task" in n for n in rep.notes)
    assert all("c" not in (p.higher, p.lower) for p in rep.c3)
    assert "c" not in rep.c5["original"].scores


def test_huge_int_spend_never_overflows_a_reported_statistic() -> None:
    """Fix wave 4 item 3 audit: float() on an int beyond float range raised in C7."""
    import dataclasses

    from agent_contracts.certification import (
        CertificationConfig,
        IngestionResult,
        compare_arms,
        to_json,
        to_markdown,
    )
    from tests.certification.conftest import make_grant, make_record
    from tests.certification.test_checks import full

    a = make_record(grant=make_grant(tokens=1), consumption=full(tokens=10**400))
    b = dataclasses.replace(a, run_id="run-2", arm="other")
    data = IngestionResult(records=(a, b), issues=(), source_counts={}, adapters={})
    config = CertificationConfig(attempt="last", missing="exclude", reference=a.arm)
    report = compare_arms(data, config)
    assert to_markdown(report) and to_json(report)


def test_c7_median_of_an_even_count_of_huge_ints() -> None:
    """Fix wave 5 (RR4 minor): the median of two 10**400 counts is computed exactly."""
    import dataclasses

    from agent_contracts.certification import (
        CertificationConfig,
        IngestionResult,
        compare_arms,
        to_json,
        to_markdown,
    )
    from tests.certification.conftest import make_grant, make_record
    from tests.certification.test_checks import full

    a = make_record(grant=make_grant(tokens=1), consumption=full(tokens=10**400))
    a2 = dataclasses.replace(a, run_id="run-3", task_id=a.task_id + "x")
    c = dataclasses.replace(a2, run_id="run-4", task_id=a.task_id + "y", consumption=full(tokens=5))
    b = dataclasses.replace(a, run_id="run-2", arm="other")
    config = CertificationConfig(attempt="last", missing="exclude", reference=a.arm)
    for recs, expected in (([a, a2, b], 10**400), ([a, c, b], (10**400 + 5) // 2)):
        data = IngestionResult(records=tuple(recs), issues=(), source_counts={}, adapters={})
        report = compare_arms(data, config)
        assert report.c7[a.arm]["tokens"].median == expected
        assert to_markdown(report) and to_json(report)


def test_c7_median_of_small_values_is_unchanged() -> None:
    from agent_contracts.certification.compare import _median

    assert _median([1, 2]) == 1.5 and type(_median([1, 2])) is float
    assert _median([0.1, 0.2, 0.4]) == 0.2
    assert _median([0.1, 0.2]) == (0.1 + 0.2) / 2
    assert _median([3]) == 3.0 and type(_median([3])) is float
    assert _median([]) is None

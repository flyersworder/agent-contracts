from __future__ import annotations

import dataclasses
import math
import random
import sys

import pytest

from agent_contracts.certification.checks import (
    Label,
    Verdict,
    certify_run,
    describe_stop,
    label,
    matching_stop,
    run_label,
)
from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Derivation,
    DerivedEvidence,
    Grant,
    IngestionIssue,
    Limit,
    Stop,
    StopStatus,
)
from agent_contracts.certification.replay import Excess
from tests.certification.conftest import make_grant, make_record

SEEDS = range(25)


def full(**kw: object) -> Consumption:
    base: dict[str, object] = {
        "tokens": 500,
        "cost_usd": 0.5,
        "tool_invocations": 10,
        "iterations": 3,
        "elapsed_s": 100.0,
    }
    base.update(kw)
    return Consumption(**base)  # type: ignore[arg-type]


def timed(elapsed: float | None, **kw: object) -> object:
    return make_record(consumption=full(elapsed_s=elapsed), **kw)


def findings(cert, check: str):  # type: ignore[no-untyped-def]
    return [f for f in cert.findings if f.check == check]


def test_within_time_certified() -> None:
    assert certify_run(make_record()).verdict is Verdict.CERTIFIED


def test_tolerance_boundary() -> None:
    ok = certify_run(timed(660.0), time_tolerance_s=60.0)  # type: ignore[arg-type]
    assert ok.verdict is Verdict.CERTIFIED
    bad = certify_run(timed(660.5), time_tolerance_s=60.0)  # type: ignore[arg-type]
    assert bad.verdict is Verdict.VIOLATED
    (e,) = bad.excesses
    assert e.excess == 60.5
    assert e.beyond_tolerance == 0.5


def test_bad_tolerance_rejected() -> None:
    for bad in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            certify_run(make_record(), time_tolerance_s=bad)


def test_raw_and_beyond_tolerance() -> None:
    cert = certify_run(timed(690.0), time_tolerance_s=60.0)  # type: ignore[arg-type]
    (e,) = cert.excesses
    assert e.excess == 90
    assert e.beyond_tolerance == 30
    (f,) = findings(cert, "R2")
    assert "90" in f.evidence and "30" in f.evidence
    assert "exceeds the grant as derived by test@1" in f.evidence


def test_matching_timeout_stopped_late() -> None:
    rec = timed(  # type: ignore[arg-type]
        690.0,
        stops=(Stop(dimension="time_s", phase="agent", source_event="AgentTimeoutError"),),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    assert cert.label is Label.STOPPED_LATE
    (f,) = findings(cert, "R2")
    assert f.label is Label.STOPPED_LATE
    assert "matching agent timeout recorded" in f.evidence
    assert "exceeded the grant by 90 s" in f.evidence
    assert "overran" not in f.evidence
    assert f.source_event == "AgentTimeoutError"


def test_time_floor() -> None:
    low = timed(590.0)
    low = dataclasses.replace(
        low, consumption=Consumption(elapsed_s=590.0, lower_bound=frozenset({"time_s"}))
    )
    assert certify_run(low).verdict is Verdict.UNVERIFIABLE
    high = dataclasses.replace(
        low, consumption=Consumption(elapsed_s=700.0, lower_bound=frozenset({"time_s"}))
    )
    cert = certify_run(high)
    assert cert.verdict is Verdict.VIOLATED
    assert cert.excesses[0].floor is True
    assert "by at least 100" in findings(cert, "R2")[0].evidence


def test_time_floor_within_tolerance_unverifiable() -> None:
    rec = make_record(consumption=Consumption(elapsed_s=640.0, lower_bound=frozenset({"time_s"})))
    assert certify_run(rec, time_tolerance_s=60.0).verdict is Verdict.UNVERIFIABLE


def test_two_excesses_run_label() -> None:
    rec = make_record(
        consumption=Consumption(tokens=2000, tool_invocations=41, elapsed_s=1.0),
        stops=(Stop(dimension="tokens", phase="agent", source_event="TokenStop"),),
    )
    cert = certify_run(rec)
    by_dim = {f.dimension: f for f in findings(cert, "R1")}
    assert by_dim["tokens"].label is Label.STOPPED_LATE
    assert by_dim["tool_invocations"].label is Label.NO_STOP
    assert all(f.severity == "violation" for f in by_dim.values())
    assert cert.label is Label.NO_STOP
    assert "matching agent token stop recorded" in by_dim["tokens"].evidence
    assert "no stop recorded" in by_dim["tool_invocations"].evidence


def test_verifier_timeout_does_not_match() -> None:
    rec = make_record(
        consumption=Consumption(tool_invocations=41, elapsed_s=1.0),
        stops=(Stop(dimension="tool_invocations", phase="verifier", source_event="x"),),
    )
    assert certify_run(rec).label is Label.NO_STOP
    wrong_node = make_record(
        consumption=Consumption(tool_invocations=41, elapsed_s=1.0),
        stops=(Stop(dimension="tool_invocations", phase="agent", node="child", source_event="x"),),
    )
    assert certify_run(wrong_node).label is Label.NO_STOP


def test_unknown_dimension_stop_never_matches() -> None:
    rec = make_record(
        consumption=Consumption(tool_invocations=41, elapsed_s=1.0),
        stops=(Stop(dimension="unknown", phase="agent", source_event="x"),),
    )
    assert certify_run(rec).label is Label.NO_STOP


def test_not_reported_unknown() -> None:
    rec = make_record(
        consumption=Consumption(tool_invocations=41, elapsed_s=1.0),
        stop_status=StopStatus.NOT_REPORTED,
    )
    cert = certify_run(rec)
    assert cert.label is Label.UNKNOWN
    assert "the source does not report stops" in cert.findings[0].evidence


def test_run_label_precedence() -> None:
    assert run_label([Label.STOPPED_LATE, Label.UNKNOWN]) is Label.UNKNOWN
    assert run_label([Label.UNKNOWN, Label.NO_STOP]) is Label.NO_STOP
    assert run_label([Label.STOPPED_LATE]) is Label.STOPPED_LATE
    assert run_label([]) is None


def test_describe_stop_and_label() -> None:
    assert describe_stop(Stop(dimension="time_s", phase="agent", source_event="e")) == (
        "agent timeout"
    )
    assert describe_stop(Stop(dimension="tokens", phase="agent", source_event="e")) == (
        "agent token stop"
    )
    assert describe_stop(Stop(dimension="tool_invocations", phase="agent", source_event="e")) == (
        "agent tool-call stop"
    )
    assert describe_stop(Stop(dimension="iterations", phase="setup", source_event="e")) == (
        "setup stop"
    )
    rec = make_record()
    ex = Excess(
        node="root",
        dimension="tokens",
        phase="agent",
        limit=1,
        used=2,
        out_flow=0,
        excess=1,
        tolerance=0.0,
        beyond_tolerance=1,
        floor=False,
    )
    assert matching_stop(rec, ex) is None
    assert label(rec, ex) is Label.NO_STOP


def unbounded_grant() -> Grant:
    return Grant(
        limits={
            "tokens": Limit(bound=Bound.UNBOUNDED),
            "cost_usd": Limit(bound=Bound.UNBOUNDED),
            "tool_invocations": Limit(bound=Bound.NOT_APPLICABLE),
            "iterations": Limit(bound=Bound.UNBOUNDED),
            "time_s": Limit(bound=Bound.UNBOUNDED),
        },
        derivation=Derivation(adapter="test@1", formula="f"),
    )


def test_nothing_to_certify() -> None:
    cert = certify_run(make_record(grant=unbounded_grant()))
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert "nothing to certify" in cert.unverifiable.values()
    assert any("nothing to certify" in f.evidence for f in cert.findings)


def test_violation_beats_unverifiable() -> None:
    rec = make_record(consumption=Consumption(tool_invocations=41))  # elapsed missing
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    assert ("root", "time_s") in cert.unverifiable


def test_missing_elapsed_unverifiable() -> None:
    cert = certify_run(make_record(consumption=Consumption(tokens=5)))
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.unverifiable[("root", "time_s")] == "not recorded"


def test_time_limit_unknown() -> None:
    limits = dict(make_grant().limits)
    limits["time_s"] = Limit(bound=Bound.UNKNOWN)
    rec = make_record(grant=dataclasses.replace(make_grant(), limits=limits))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.unverifiable[("root", "time_s")] == "limit unknown"


def issue(rec, **kw):  # type: ignore[no-untyped-def]
    return IngestionIssue(source="src", message="bad row", key=rec.key, **kw)


def test_issue_makes_dimension_unverifiable() -> None:
    rec = make_record()
    cert = certify_run(rec, issues=[issue(rec, dimensions=frozenset({"tokens"}))])
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.unverifiable[("root", "tokens")] == "ingestion issue"
    assert any("bad row" in f.evidence for f in findings(cert, "R5"))
    assert len(cert.issues) == 1


def test_issue_for_other_key_ignored() -> None:
    rec = make_record()
    other = IngestionIssue(source="s", message="m", key=dataclasses.replace(rec, arm="zz").key)
    cert = certify_run(rec, issues=[other])
    assert cert.verdict is Verdict.CERTIFIED
    assert cert.issues == ()


def test_issue_does_not_hide_independent_violation() -> None:
    rec = make_record(consumption=Consumption(tokens=10, tool_invocations=41, elapsed_s=1.0))
    cert = certify_run(rec, issues=[issue(rec, dimensions=frozenset({"tokens"}))])
    assert cert.verdict is Verdict.VIOLATED


def test_issue_does_not_hide_proven_floor() -> None:
    rec = make_record(
        consumption=Consumption(
            tool_invocations=41, lower_bound=frozenset({"tool_invocations"}), elapsed_s=1.0
        )
    )
    cert = certify_run(rec, issues=[issue(rec, dimensions=frozenset({"tool_invocations"}))])
    assert cert.verdict is Verdict.VIOLATED
    assert cert.excesses[0].floor is True


def test_issue_on_time_skips_exact_but_floor_proves() -> None:
    rec = timed(900.0)
    cert = certify_run(rec, issues=[issue(rec, dimensions=frozenset({"time_s"}))])  # type: ignore[attr-defined]
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.unverifiable[("root", "time_s")] == "ingestion issue"
    flo = make_record(consumption=Consumption(elapsed_s=900.0, lower_bound=frozenset({"time_s"})))
    cert2 = certify_run(flo, issues=[issue(flo, dimensions=frozenset({"time_s"}))])
    assert cert2.verdict is Verdict.VIOLATED
    assert cert2.excesses[0].floor is True


def test_incomplete_derived_time_unverifiable() -> None:
    bad = DerivedEvidence(method="m", calibration="", population="p", evidence="e", checked=True)
    rec = make_record(
        consumption=Consumption(elapsed_s=900.0, derived={"time_s": bad}),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.unverifiable[("root", "time_s")] == "derived without complete evidence"


def test_whole_run_issue() -> None:
    rec = make_record()
    cert = certify_run(rec, issues=[issue(rec)])
    assert cert.verdict is Verdict.UNVERIFIABLE
    for dim in ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s"):
        assert cert.unverifiable[("root", dim)] == "ingestion issue"


def test_requested_vs_executed_info() -> None:
    rec = make_record(consumption=full(tool_invocations=16, requested_tool_calls=205))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.CERTIFIED
    (f,) = findings(cert, "R6")
    assert f.severity == "info"
    assert "205" in f.evidence and "16" in f.evidence and "40" in f.evidence


def standard_pair(applied: dict[str, float], applied_inputs: dict[str, object] | None = None):  # type: ignore[no-untyped-def]
    g = make_grant(**applied)
    g = dataclasses.replace(
        g, derivation=Derivation(adapter="test@1", formula="f", inputs=applied_inputs or {})
    )
    return g


def test_r7_effective_equality() -> None:
    std = make_grant()
    applied = dataclasses.replace(
        std, derivation=Derivation(adapter="other@2", formula="g", inputs={"x": 1})
    )
    cert = certify_run(make_record(grant=applied, standard_grant=std))
    assert findings(cert, "R7") == []
    applied2 = make_grant(time_s=900)
    std2 = make_grant(time_s=100)
    cert2 = certify_run(make_record(grant=applied2, standard_grant=std2))
    (f,) = findings(cert2, "R7")
    assert f.severity == "info"
    assert "time_s" in f.evidence and "900" in f.evidence and "100" in f.evidence


def test_r7_lists_inputs() -> None:
    applied = standard_pair({"time_s": 900}, {"agent_timeout_multiplier": 9})
    std = standard_pair({"time_s": 100}, {"agent_timeout_multiplier": 1})
    cert = certify_run(make_record(grant=applied, standard_grant=std))
    (f,) = findings(cert, "R7")
    assert "agent_timeout_multiplier 9 vs 1" in f.evidence


def test_r3_unknown_standard() -> None:
    rec = make_record(consumption=Consumption(tool_invocations=41, elapsed_s=1.0))
    (f,) = findings(certify_run(rec), "R1")
    assert "of unknown standing" in f.evidence
    assert "grant is standard" not in f.evidence
    assert f.r7_fired is False


def test_r3_standard_grant() -> None:
    rec = make_record(
        consumption=Consumption(tool_invocations=41, elapsed_s=1.0), standard_grant=make_grant()
    )
    (f,) = findings(certify_run(rec), "R1")
    assert "grant is standard" in f.evidence


def test_r3_evidence() -> None:
    applied = standard_pair({"tool_invocations": 40}, {"m": 9})
    std = standard_pair({"tool_invocations": 400}, {"m": 1})
    rec = make_record(
        grant=applied,
        standard_grant=std,
        consumption=Consumption(tool_invocations=41, elapsed_s=1.0),
    )
    cert = certify_run(rec)
    (f,) = findings(cert, "R1")
    assert f.r7_fired is True
    assert "non-standard (R7)" in f.evidence
    assert f.derivation_inputs == rec.grant.derivation.inputs
    assert f.label is Label.NO_STOP


def test_floor_wording() -> None:
    rec = make_record(
        consumption=Consumption(
            tool_invocations=41, lower_bound=frozenset({"tool_invocations"}), elapsed_s=1.0
        )
    )
    (f,) = findings(certify_run(rec), "R1")
    assert "by at least 1" in f.evidence
    assert "by 1 " not in f.evidence


def test_derived_disclosed() -> None:
    ev = DerivedEvidence(
        method="count-tokens", calibration="cal-7", population="pop", evidence="ev", checked=True
    )
    rec = make_record(consumption=full(derived={"tokens": ev}))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.CERTIFIED
    (f,) = findings(cert, "derived")
    assert f.severity == "info"
    assert "count-tokens" in f.evidence and "cal-7" in f.evidence
    assert f.dimension == "tokens"


def test_certificate_keeps_record() -> None:
    r = make_record()
    cert = certify_run(r)
    assert cert.record is r
    assert cert.findings == ()
    assert cert.label is None


@pytest.mark.parametrize("seed", SEEDS)
def test_seeded_mutation(seed: int) -> None:
    rng = random.Random(seed)
    tol = rng.choice([0.0, 30.0, 60.0])
    dim = rng.choice(["tokens", "cost_usd", "tool_invocations", "iterations", "time_s"])
    base = {
        "tokens": 1000,
        "cost_usd": 1.0,
        "tool_invocations": 40,
        "iterations": 10,
        "elapsed_s": 100.0,
    }
    key = "elapsed_s" if dim == "time_s" else dim

    def build(v: float) -> object:
        vals = dict(base)
        vals[key] = v
        return make_record(consumption=Consumption(**vals))

    limit = make_grant().limits[dim].value
    assert limit is not None
    at = limit + tol if dim == "time_s" else limit
    over = {"cost_usd": limit + 2e-9, "time_s": limit + tol + 0.5}.get(dim, limit + 1)
    assert certify_run(build(at), time_tolerance_s=tol).verdict is Verdict.CERTIFIED  # type: ignore[arg-type]
    assert certify_run(build(over), time_tolerance_s=tol).verdict is Verdict.VIOLATED  # type: ignore[arg-type]


def test_boundary_sum_predicate_certified() -> None:
    rec = make_record(grant=make_grant(time_s=0.1), consumption=full(elapsed_s=0.1 + 0.2))
    assert certify_run(rec, time_tolerance_s=0.2).verdict is Verdict.CERTIFIED


def test_boundary_nextafter_violated() -> None:
    rec = make_record(
        grant=make_grant(time_s=24.04),
        consumption=full(elapsed_s=math.nextafter(24.04 + 84.0, math.inf)),
    )
    assert certify_run(rec, time_tolerance_s=84.0).verdict is Verdict.VIOLATED


def test_r6_floor_says_at_least() -> None:
    rec = make_record(
        consumption=full(
            tool_invocations=16,
            requested_tool_calls=205,
            lower_bound=frozenset({"tool_invocations"}),
        )
    )
    (f,) = findings(certify_run(rec), "R6")
    assert "at least 16 executed" in f.evidence


def test_r7_absent_tool_key_equals_unbounded() -> None:
    def grant(extra: dict[str, Limit]) -> Grant:
        g = make_grant()
        return dataclasses.replace(g, limits={**g.limits, **extra})

    applied = grant({"tool:web": Limit(bound=Bound.UNBOUNDED)})
    cert = certify_run(make_record(grant=applied, standard_grant=make_grant()))
    assert findings(cert, "R7") == []
    finite = grant({"tool:web": Limit(bound=Bound.FINITE, value=3)})
    cert2 = certify_run(make_record(grant=finite, standard_grant=make_grant()))
    assert len(findings(cert2, "R7")) == 1


def test_time_reason_ingestion_issue_first() -> None:
    bad = DerivedEvidence(method="m", calibration="", population="p", evidence="e", checked=True)
    rec = make_record(consumption=full(elapsed_s=None, derived={"time_s": bad}))
    cert = certify_run(rec, issues=[issue(rec, dimensions=frozenset({"time_s"}))])
    assert cert.unverifiable[("root", "time_s")] == "ingestion issue"
    cert2 = certify_run(rec)
    assert cert2.unverifiable[("root", "time_s")] == "derived without complete evidence"


def test_issue_on_unbounded_dimension_has_a_reason() -> None:
    limits = dict(make_grant().limits)
    limits["tokens"] = Limit(bound=Bound.UNBOUNDED)
    rec = make_record(grant=dataclasses.replace(make_grant(), limits=limits))
    cert = certify_run(rec, issues=[issue(rec, dimensions=frozenset({"tokens"}))])
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.unverifiable[("root", "tokens")] == "ingestion issue"


@pytest.mark.parametrize(("grant", "elapsed"), [(2**53 + 3, 2**53 + 4), (2**53 + 3, 1.0)])
def test_unrepresentable_time_scenario_is_rejected(grant: int, elapsed: object) -> None:
    """CX3-2 as of wave 5: an int time grant above 2**53 is rejected at input."""
    with pytest.raises(ValueError, match=r"time_s.*2\*\*53"):
        make_record(grant=make_grant(time_s=grant), consumption=full(elapsed_s=elapsed))


def test_unrepresentable_elapsed_is_rejected() -> None:
    with pytest.raises(ValueError, match=r"elapsed_s.*2\*\*53") as info:
        full(elapsed_s=2**53 + 1)
    assert str(2**53 + 1) not in str(info.value)
    assert full(elapsed_s=2**53).elapsed_s == 2**53


def test_time_tolerance_keeps_an_exact_comparison() -> None:
    """The time comparison stays exact when an int takes part (within 2**53)."""
    big = 2**53
    within = make_record(grant=make_grant(time_s=big - 4), consumption=full(elapsed_s=big))
    cert = certify_run(within, time_tolerance_s=4.0)
    assert cert.verdict is Verdict.CERTIFIED
    over = make_record(grant=make_grant(time_s=big - 4), consumption=full(elapsed_s=big))
    cert = certify_run(over, time_tolerance_s=3.5)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "time_s"]
    assert (ex.excess, ex.beyond_tolerance) == (4, 0.5)


def test_time_arithmetic_never_overflows() -> None:
    """CX4-R2 as of wave 5: the int 10**308 grant is rejected at input; a float works."""
    with pytest.raises(ValueError, match=r"time_s.*2\*\*53"):
        make_record(grant=make_grant(time_s=10**308), consumption=full(elapsed_s=0))
    rec = make_record(grant=make_grant(time_s=1e308), consumption=full(elapsed_s=0))
    assert certify_run(rec, time_tolerance_s=1e308).verdict is Verdict.CERTIFIED
    top = sys.float_info.max  # the largest elapsed time a record accepts
    huge = make_record(grant=make_grant(time_s=1), consumption=full(elapsed_s=top))
    cert = certify_run(huge, time_tolerance_s=0.5)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "time_s"]
    assert ex.excess == top and type(ex.excess) is float
    with pytest.raises(ValueError, match=r"time_tolerance_s.*2\*\*53"):
        certify_run(huge, time_tolerance_s=2**53 + 1)
    from agent_contracts.certification import (
        CertificationConfig,
        IngestionResult,
        certify_runs,
        to_json,
        to_markdown,
    )

    data = IngestionResult(records=(huge,), issues=(), source_counts={}, adapters={})
    config = CertificationConfig(attempt="last", missing="exclude", time_tolerance_s=0.5)
    report = certify_runs(data, config)
    assert to_markdown(report) and to_json(report)

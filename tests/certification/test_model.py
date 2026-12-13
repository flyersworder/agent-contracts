from __future__ import annotations

import dataclasses

import pytest

from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Coverage,
    Derivation,
    DerivedEvidence,
    Grant,
    IngestionError,
    IngestionIssue,
    IngestionResult,
    Limit,
    RecordKey,
    Stop,
    StopStatus,
    as_count,
    is_count,
)
from tests.certification.conftest import make_grant, make_record


def _limits(**over: Limit) -> dict[str, Limit]:
    base = {
        k: Limit(bound=Bound.UNBOUNDED)
        for k in ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s")
    }
    base.update(over)
    return base


D = Derivation(adapter="t@1", formula="f")


def test_grant_requires_every_scalar_key() -> None:
    with pytest.raises(ValueError) as e:
        Grant(limits={"tokens": Limit(bound=Bound.UNBOUNDED)}, derivation=D)
    for k in ("cost_usd", "tool_invocations", "iterations", "time_s"):
        assert k in str(e.value)


def test_grant_rejects_unknown_key() -> None:
    with pytest.raises(ValueError):
        Grant(limits=_limits(wallclock=Limit(bound=Bound.UNBOUNDED)), derivation=D)
    g = Grant(limits=_limits(**{"tool:search": Limit(bound=Bound.UNBOUNDED)}), derivation=D)
    assert "tool:search" in g.limits


def test_limit_value_iff_finite() -> None:
    with pytest.raises(ValueError):
        Limit(bound=Bound.FINITE)
    with pytest.raises(ValueError):
        Limit(bound=Bound.UNBOUNDED, value=3)
    with pytest.raises(ValueError):
        Limit(bound=Bound.FINITE, value=-1)
    with pytest.raises(ValueError):
        Limit(bound=Bound.FINITE, value=float("nan"))


@pytest.mark.parametrize("bad", [5.0, True])
@pytest.mark.parametrize("dim", ["tokens", "tool:search"])
def test_count_limits_are_ints(dim: str, bad: object) -> None:
    with pytest.raises(ValueError):
        Grant(limits=_limits(**{dim: Limit(bound=Bound.FINITE, value=bad)}), derivation=D)  # type: ignore[arg-type]


def test_count_limits_accept_ints_and_float_dims() -> None:
    Grant(limits=_limits(cost_usd=Limit(bound=Bound.FINITE, value=0.5)), derivation=D)
    Grant(limits=_limits(tokens=Limit(bound=Bound.FINITE, value=0)), derivation=D)


def test_mappings_frozen_deeply() -> None:
    inputs = {"agent": {"x": "1"}}
    prov = {"a": "b"}
    r = make_record(
        provenance=prov,
        grant=dataclasses.replace(
            make_grant(),
            derivation=Derivation(
                adapter="t@1",
                formula="f",
                inputs=inputs,  # type: ignore[arg-type]
            ),
        ),
    )
    with pytest.raises(TypeError):
        r.provenance["x"] = "y"  # type: ignore[index]
    inputs["agent"]["x"] = "changed"
    assert r.grant.derivation.inputs["agent"]["x"] == "1"  # type: ignore[index]
    with pytest.raises(TypeError):
        r.grant.derivation.inputs["agent"]["x"] = "z"  # type: ignore[index]
    prov["a"] = "changed"
    assert r.provenance["a"] == "b"


def test_not_reported_forbids_stops() -> None:
    with pytest.raises(ValueError):
        make_record(
            stop_status=StopStatus.NOT_REPORTED,
            stops=(Stop(dimension="time_s", phase="agent", source_event="x"),),
        )
    make_record(stop_status=StopStatus.NOT_REPORTED)


def test_stop_keyword_only() -> None:
    with pytest.raises(TypeError):
        Stop("time_s", "agent")  # type: ignore[misc]
    assert Stop(dimension="time_s", phase="agent", source_event="e").node == "root"


def test_exhaustive_coverage_sums() -> None:
    with pytest.raises(ValueError):
        Consumption(tool_invocations=4, per_tool={"a": 3}, per_tool_coverage=Coverage.EXHAUSTIVE)
    Consumption(tool_invocations=4, per_tool={"a": 3}, per_tool_coverage=Coverage.PARTIAL)
    Consumption(tool_invocations=3, per_tool={"a": 3}, per_tool_coverage=Coverage.EXHAUSTIVE)
    for cov in Coverage:
        with pytest.raises(ValueError):
            Consumption(tool_invocations=2, per_tool={"a": 3}, per_tool_coverage=cov)


def test_floor_caps_coverage() -> None:
    with pytest.raises(ValueError):
        Consumption(
            tool_invocations=3,
            per_tool={"a": 3},
            per_tool_coverage=Coverage.EXHAUSTIVE,
            lower_bound=frozenset({"tool:a"}),
        )
    with pytest.raises(ValueError):
        Consumption(
            tool_invocations=2,
            per_tool={"a": 3},
            per_tool_coverage=Coverage.PARTIAL,
            lower_bound=frozenset({"tool:a"}),
        )


def test_as_count() -> None:
    assert as_count(7211.0, field="tokens") == 7211
    assert isinstance(as_count(7211.0, field="tokens"), int)
    assert as_count(0, field="tokens") == 0
    assert as_count(None, field="tokens") is None
    for bad in (1.5, True, -1, float("inf"), float("nan"), "3"):
        with pytest.raises(IngestionError, match="tokens"):
            as_count(bad, field="tokens")


def test_score_and_elapsed_validated() -> None:
    with pytest.raises(ValueError):
        make_record(score=float("nan"))
    with pytest.raises(ValueError):
        Consumption(elapsed_s=-1)
    with pytest.raises(ValueError):
        Consumption(tokens=1.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Consumption(iterations=True)


def test_derived_evidence_complete() -> None:
    ok = DerivedEvidence(method="m", calibration="c", population="p", evidence="e", checked=True)
    assert ok.complete()
    assert not dataclasses.replace(ok, calibration="").complete()
    assert not dataclasses.replace(ok, checked=False).complete()


def test_record_key_and_ingestion_types() -> None:
    r = make_record()
    assert r.key == RecordKey("cmp", "a", "t1", "0", 1)
    issue = IngestionIssue(source="s", message="m")
    assert issue.key is None and issue.dimensions == frozenset() and issue.node is None
    res = IngestionResult(
        records=(r,), issues=(issue,), source_counts={"files": 1}, adapters={"harbor": "1"}
    )
    assert res.recommended_time_tolerance_s == 0.0 and res.notes == ()
    with pytest.raises(TypeError):
        res.source_counts["x"] = 1  # type: ignore[index]
    with pytest.raises(ValueError):
        IngestionResult(
            records=(), issues=(), source_counts={}, adapters={}, recommended_time_tolerance_s=-1
        )


def test_is_count() -> None:
    assert is_count("tokens") and is_count("tool:x") and is_count("iterations")
    assert not is_count("cost_usd") and not is_count("time_s")

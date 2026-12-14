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


def test_exhaustive_rejected_with_any_floor() -> None:
    with pytest.raises(ValueError, match="PARTIAL"):
        Consumption(
            tool_invocations=41,
            per_tool={"search": 3},
            lower_bound=frozenset({"tool_invocations"}),
            per_tool_coverage=Coverage.EXHAUSTIVE,
        )
    Consumption(
        tool_invocations=41,
        per_tool={"search": 3},
        lower_bound=frozenset({"tool_invocations"}),
        per_tool_coverage=Coverage.PARTIAL,
    )


def test_plain_string_enums_coerced() -> None:
    stop = Stop(dimension="time_s", phase="agent", source_event="e")
    with pytest.raises(ValueError):
        make_record(stop_status="not_reported", stops=(stop,))
    assert make_record(stop_status="observed").stop_status is StopStatus.OBSERVED
    with pytest.raises(ValueError):
        Limit(bound="finite")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Limit(bound="bogus")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Consumption(per_tool_coverage="bogus")  # type: ignore[arg-type]
    c = Consumption(tool_invocations=1, per_tool={"a": 1}, per_tool_coverage="exhaustive")  # type: ignore[arg-type]
    assert c.per_tool_coverage is Coverage.EXHAUSTIVE


@pytest.mark.parametrize("bad", ["", "tool:a"])
def test_per_tool_keys_bare(bad: str) -> None:
    with pytest.raises(ValueError):
        Consumption(per_tool={bad: 1}, per_tool_coverage=Coverage.PARTIAL)


def test_source_counts_validated() -> None:
    for bad in (True, -1, 1.5):
        with pytest.raises(ValueError):
            IngestionResult(records=(), issues=(), source_counts={"f": bad}, adapters={})  # type: ignore[dict-item]


def test_floor_needs_a_value() -> None:
    with pytest.raises(ValueError):
        Consumption(lower_bound=frozenset({"tokens"}))
    with pytest.raises(ValueError):
        Consumption(lower_bound=frozenset({"time_s"}))
    with pytest.raises(ValueError):
        Consumption(
            per_tool={"b": 1},
            per_tool_coverage=Coverage.PARTIAL,
            lower_bound=frozenset({"tool:a"}),
        )
    Consumption(tokens=5, lower_bound=frozenset({"tokens"}))


def test_absent_coverage_forbids_per_tool() -> None:
    with pytest.raises(ValueError):
        Consumption(per_tool={"a": 1}, per_tool_coverage=Coverage.ABSENT)


def test_score_nonnegative_and_numeric() -> None:
    with pytest.raises(ValueError):
        make_record(score=-0.1)
    with pytest.raises(ValueError):
        make_record(score="1.0")
    assert make_record(score=0.0).score == 0.0


def test_limit_overflow_is_value_error() -> None:
    with pytest.raises(ValueError):
        Limit(bound=Bound.FINITE, value=10**400)


# ---------------------------------------------------------------- fix wave item 9
# The model rejects what the loader would reject, so every record that can be
# built can be written and loaded back.


@pytest.mark.parametrize(
    "over",
    [
        {"run_id": None},
        {"comparison": 1},
        {"arm": b"a"},
        {"task_id": 7},
        {"source": None},
        {"provenance": {"seed": 3}},
        {"provenance": {3: "seed"}},
    ],
)
def test_record_identity_and_provenance_are_strings(over: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        make_record(**over)


def test_stop_strings() -> None:
    with pytest.raises(ValueError):
        Stop(dimension="tokens", phase="agent", source_event=None)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Stop(dimension="tokens", phase="agent", source_event="cap", node=1)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "over",
    [
        {"adapter": None},
        {"formula": 1},
        {"harness_version": 1},
        {"benchmark_revision": b"x"},
    ],
)
def test_derivation_strings(over: dict[str, object]) -> None:
    fields: dict[str, object] = {"adapter": "t@1", "formula": "f", **over}
    with pytest.raises(ValueError):
        Derivation(**fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "over",
    [
        {"source": None},
        {"message": 1},
        {"dimensions": {"token"}},
        {"dimensions": {"*"}},
        {"node": 1},
    ],
)
def test_issue_fields_validated(over: dict[str, object]) -> None:
    fields: dict[str, object] = {"source": "s", "message": "m", **over}
    with pytest.raises(ValueError):
        IngestionIssue(**fields)  # type: ignore[arg-type]


def test_issue_accepts_every_dimension_form() -> None:
    iss = IngestionIssue(
        source="s", message="m", dimensions={"tokens", "time_s", "tool:x", "tool:*"}, node="a"
    )
    assert iss.dimensions == frozenset({"tokens", "time_s", "tool:x", "tool:*"})


def test_derived_evidence_fields_typed() -> None:
    """Same rule as item 9: the loader reads strings and a boolean ``checked``."""
    with pytest.raises(ValueError):
        DerivedEvidence(method=1, calibration="c", population="p", evidence="e", checked=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        DerivedEvidence(method="m", calibration="c", population="p", evidence="e", checked=1)  # type: ignore[arg-type]


# ---------------------------------------------------------------- fix wave 5
# Cost and time values must be exactly representable as binary64: a float, or
# an int with abs(value) <= 2**53. Counts stay unbounded ints.

_BIG = 2**53


@pytest.mark.parametrize("dim", ["cost_usd", "time_s"])
def test_grant_cost_and_time_limits_must_be_representable(dim: str) -> None:
    assert make_grant(**{dim: _BIG}).limits[dim].value == _BIG
    with pytest.raises(ValueError, match=dim + r".*2\*\*53") as info:
        make_grant(**{dim: _BIG + 1})
    assert str(_BIG + 1) not in str(info.value)


def test_count_limits_stay_unbounded() -> None:
    assert make_grant(tokens=_BIG + 1).limits["tokens"].value == _BIG + 1
    assert Consumption(tokens=_BIG + 1).tokens == _BIG + 1


@pytest.mark.parametrize("field", ["cost_usd", "elapsed_s"])
def test_consumption_cost_and_time_must_be_representable(field: str) -> None:
    assert getattr(Consumption(**{field: _BIG}), field) == _BIG
    with pytest.raises(ValueError, match=field + r".*2\*\*53") as info:
        Consumption(**{field: _BIG + 1})
    assert str(_BIG + 1) not in str(info.value)


def test_run_total_must_be_representable() -> None:
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53"):
        make_record(consumption=Consumption(cost_usd=_BIG + 1))


def test_recommended_tolerance_must_be_representable() -> None:
    assert IngestionResult(
        records=(), issues=(), source_counts={}, adapters={}, recommended_time_tolerance_s=_BIG
    )
    with pytest.raises(ValueError, match=r"recommended_time_tolerance_s.*2\*\*53"):
        IngestionResult(
            records=(),
            issues=(),
            source_counts={},
            adapters={},
            recommended_time_tolerance_s=_BIG + 1,
        )


def test_config_time_tolerance_must_be_representable() -> None:
    from agent_contracts.certification import CertificationConfig

    CertificationConfig(attempt="last", missing="exclude", time_tolerance_s=_BIG)
    with pytest.raises(ValueError, match=r"time_tolerance_s.*2\*\*53"):
        CertificationConfig(attempt="last", missing="exclude", time_tolerance_s=_BIG + 1)


def test_huge_cost_limit_never_echoes_its_value() -> None:
    with pytest.raises(ValueError) as info:
        make_grant(cost_usd=10**400)
    assert str(10**400) not in str(info.value)

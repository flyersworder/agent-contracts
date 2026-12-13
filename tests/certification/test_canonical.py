from __future__ import annotations

from types import MappingProxyType

import pytest

from agent_contracts.certification.canonical import canonical, records_digest
from agent_contracts.certification.model import Consumption, Coverage
from tests.certification.conftest import make_record


def test_canonical_order_independent() -> None:
    a = make_record(task_id="t1", provenance={"x": "1", "y": "2"})
    b = make_record(task_id="t2", provenance={"y": "2", "x": "1"})
    assert records_digest([a, b]) == records_digest([b, a])
    b2 = make_record(task_id="t2", provenance={"x": "1", "y": "2"})
    assert records_digest([a, b]) == records_digest([a, b2])
    changed = make_record(
        task_id="t2",
        provenance={"x": "1", "y": "2"},
        consumption=Consumption(tokens=501, cost_usd=0.5, tool_invocations=10, iterations=3),
    )
    assert records_digest([a, b]) != records_digest([a, changed])


def test_frozensets_sorted_and_proxies_serialise() -> None:
    assert canonical(frozenset({"b", "a", "c"})) == ["a", "b", "c"]
    assert canonical(MappingProxyType({"k": MappingProxyType({"z": 1, "a": 2.5})})) == {
        "k": {"a": "2.5", "z": 1}
    }
    assert canonical(Coverage.EXHAUSTIVE) == "exhaustive"
    rec = make_record()
    assert records_digest([rec])


def test_unknown_type_raises() -> None:
    with pytest.raises(TypeError):
        canonical(object())
    with pytest.raises(ValueError, match="graph"):
        make_record(graph=object())  # graph is typed now: rejected at construction


def test_digest_order_independent_with_repeated_keys() -> None:
    a = make_record(score=1.0)
    b = make_record(score=0.0)
    assert a.key == b.key
    assert records_digest([a, b]) == records_digest([b, a])


def test_string_keyed_mapping_stays_a_dict() -> None:
    assert canonical({"b": 1, "a": 2}) == {"a": 2, "b": 1}


def test_non_string_keys_encode_as_a_sorted_entry_list() -> None:
    from agent_contracts.certification.canonical import decode_keyed

    value = {("b", "x"): 1.5, ("a", "tokens"): [1, 2]}
    enc = canonical(value)
    assert enc == [
        {"key": ["a", "tokens"], "value": [1, 2]},
        {"key": ["b", "x"], "value": "1.5"},
    ]
    assert decode_keyed(enc) == {("a", "tokens"): [1, 2], ("b", "x"): "1.5"}
    # a mixed mapping is non-string-keyed too, and the order does not depend on insertion
    assert canonical({2: "b", 1: "a"}) == canonical({1: "a", 2: "b"})
    assert decode_keyed(canonical({2: "b", 1: "a"})) == {1: "a", 2: "b"}


def test_decode_keyed_is_recursive_and_leaves_other_shapes() -> None:
    from agent_contracts.certification.canonical import decode_keyed

    nested = canonical({"outer": {("a", "b"): {("c", "d"): 1}}})
    assert decode_keyed(nested) == {"outer": {("a", "b"): {("c", "d"): 1}}}
    assert decode_keyed([1, 2]) == [1, 2]
    assert decode_keyed({"key": 1, "value": 2}) == {"key": 1, "value": 2}


def test_fraction_is_rendered_exactly() -> None:
    from fractions import Fraction

    assert canonical(Fraction(1, 3)) == "1/3"
    assert canonical(Fraction(2)) == "2/1"


def test_record_digests_unchanged_by_the_keyed_form() -> None:
    """The list form appears only where canonical() used to raise, so digests are stable."""
    records = [
        make_record(task_id="t1", provenance={"x": "1"}),
        make_record(task_id="t2", score=None, consumption=Consumption(tokens=7, elapsed_s=1.5)),
    ]
    for r in records:
        assert _no_keyed(canonical(r))
    # pinned from the code before the keyed form existed
    assert records_digest(records) == (
        "2a298b239e1ba0723ff8df703cfd5f8e51bee0db3973e5f13723d8707a2c4856"
    )


def _no_keyed(value: object) -> bool:
    if isinstance(value, dict):
        return all(_no_keyed(v) for v in value.values())
    if isinstance(value, list):
        return not any(isinstance(v, dict) and set(v) == {"key", "value"} for v in value) and all(
            _no_keyed(v) for v in value
        )
    return True


def test_colliding_canonical_keys_raise() -> None:
    from enum import Enum

    class E(Enum):
        X = "k"

    with pytest.raises(TypeError, match="same canonical form"):
        canonical({E.X: 1, "k": 2})


# ---------------------------------------------------------------- fix wave item 8


def test_inputs_digest_covers_issues() -> None:
    from agent_contracts.certification.canonical import inputs_digest
    from agent_contracts.certification.model import IngestionIssue

    a = make_record(task_id="t1")
    b = make_record(task_id="t2")
    attributed = IngestionIssue(source="s", message="m", key=a.key, dimensions={"tokens"})
    loose = IngestionIssue(source="s", message="unparsed line")
    both = inputs_digest([a, b], [attributed, loose])
    assert both == inputs_digest([b, a], [loose, attributed])  # order-independent
    assert both != inputs_digest([a, b], [attributed])  # unattributable ones count
    assert both != inputs_digest([a, b], [loose])
    assert inputs_digest([a, b], []) != records_digest([a, b])  # a distinct identity
    assert records_digest([a, b]) == records_digest([b, a])  # records-only meaning kept


def test_report_digest_changes_when_an_issue_is_removed() -> None:
    from agent_contracts.certification.canonical import inputs_digest
    from agent_contracts.certification.model import IngestionIssue, IngestionResult
    from agent_contracts.certification.population import CertificationConfig, certify_runs

    rec = make_record()
    iss = IngestionIssue(source="s", message="m", key=rec.key, dimensions={"tokens"})
    cfg = CertificationConfig(attempt="last", missing="exclude")
    with_issue = certify_runs(
        IngestionResult(records=(rec,), issues=(iss,), source_counts={}, adapters={}), cfg
    )
    without = certify_runs(
        IngestionResult(records=(rec,), issues=(), source_counts={}, adapters={}), cfg
    )
    assert with_issue.digest != without.digest
    assert with_issue.digest == inputs_digest([rec], [iss])

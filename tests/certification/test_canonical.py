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
    with pytest.raises(TypeError):
        records_digest([make_record(graph=object())])


def test_digest_order_independent_with_repeated_keys() -> None:
    a = make_record(score=1.0)
    b = make_record(score=0.0)
    assert a.key == b.key
    assert records_digest([a, b]) == records_digest([b, a])

"""The record-format doc's example loads and certifies as the loader test pins."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from agent_contracts.certification import (
    CertificationConfig,
    IngestionError,
    Verdict,
    certify_runs,
    load_records,
)
from tests.certification.test_records_io import HAND_WRITTEN

DOC = Path(__file__).resolve().parents[2] / "docs" / "spend-certification-record-format.md"


def _example() -> str:
    blocks = re.findall(r"```jsonl\n(.*?)```", DOC.read_text(), flags=re.S)
    assert len(blocks) == 1
    return blocks[0]


def test_doc_example_is_the_pinned_fixture(tmp_path: Path) -> None:
    assert _example() == HAND_WRITTEN
    path = tmp_path / "doc.jsonl"
    path.write_text(_example())
    loaded = load_records(path)
    assert len(loaded.records) == 1 and len(loaded.issues) == 1
    report = certify_runs(loaded, CertificationConfig(attempt="last", missing="as_failure"))
    (cert,) = report.certificates
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert dict(cert.unverifiable) == {("root", "tool_invocations"): "ingestion issue"}
    assert {c[1] for c in cert.checked} == {"tokens", "cost_usd", "iterations", "time_s"}


def _base() -> dict:
    return json.loads(HAND_WRITTEN.splitlines()[1])["record"]


def _set(path: str, value: object):
    def mutate(rec: dict) -> None:
        *head, last = path.split(".")
        node = rec
        for part in head:
            node = node[part]
        node[last] = value

    return mutate


def _graph(**kw) -> object:
    def mutate(rec: dict) -> None:
        g = {"nodes": ["a"], "edges": [["root", "a", {"tokens": 1}]], "consumption": {}}
        g.update(kw)
        rec["graph"] = g

    return mutate


def _cons(**kw) -> object:
    def mutate(rec: dict) -> None:
        rec["consumption"].update(kw)

    return mutate


BREAKS = {
    "per_tool_absent_coverage": _cons(per_tool={"bash": 1}),
    "per_tool_prefixed_key": _cons(per_tool={"tool:bash": 1}, per_tool_coverage="partial"),
    "exhaustive_sum_mismatch": _cons(per_tool={"bash": 2}, per_tool_coverage="exhaustive"),
    "exhaustive_with_floor": _cons(
        per_tool={"bash": 7}, per_tool_coverage="exhaustive", lower_bound=["tokens"]
    ),
    "per_tool_above_aggregate": _cons(per_tool={"bash": 9}, per_tool_coverage="partial"),
    "floor_without_value": _cons(tokens=None, lower_bound=["tokens"]),
    "floor_tool_without_per_tool": _cons(lower_bound=["tool:bash"]),
    "floor_unknown_dimension": _cons(lower_bound=["nope"]),
    "not_reported_with_stops": lambda r: r.update(
        stop_status="not_reported",
        stops=[{"dimension": "tokens", "phase": "agent", "source_event": "e"}],
    ),
    "count_limit_float": _set("grant.limits.tokens", {"bound": "finite", "value": 1000.0}),
    "finite_limit_without_value": _set("grant.limits.tokens", {"bound": "finite"}),
    "unbounded_with_value": _set("grant.limits.tokens", {"bound": "unbounded", "value": 1}),
    "unknown_limit_key": lambda r: r["grant"]["limits"].update({"bogus": {"bound": "unbounded"}}),
    "missing_scalar_limit": lambda r: r["grant"]["limits"].pop("iterations"),
    "bad_phase": _set("grant.phase", {"tokens": "nowhere"}),
    "stop_bad_phase": lambda r: r.update(
        stops=[{"dimension": "tokens", "phase": "x", "source_event": "e"}]
    ),
    "stop_bad_dimension": lambda r: r.update(
        stops=[{"dimension": "x", "phase": "agent", "source_event": "e"}]
    ),
    "negative_count": _cons(tokens=-1),
    "fractional_count": _cons(tokens=1.5),
    "boolean_count": _cons(tokens=True),
    "negative_cost": _cons(cost_usd=-0.1),
    "attempt_zero": _set("attempt", 0),
    "repeat_not_string": _set("repeat", 0),
    "derived_unknown_dimension": _cons(
        derived={
            "nope": {
                "method": "m",
                "calibration": "c",
                "population": "p",
                "evidence": "e",
                "checked": True,
            }
        }
    ),
    "graph_time_allocation": _graph(edges=[["root", "a", {"time_s": 1.0}]]),
    "graph_float_token_allocation": _graph(edges=[["root", "a", {"tokens": 1.5}]]),
    "graph_root_listed": _graph(nodes=["root"]),
    "graph_duplicate_nodes": _graph(nodes=["a", "a"]),
    "graph_unknown_endpoint": _graph(edges=[["root", "zz", {"tokens": 1}]]),
    "graph_unknown_consumption_node": _graph(consumption={"zz": {}}),
    "graph_unknown_node_limits_node": _graph(node_limits={"zz": {"tokens": 1}}),
    "graph_empty_history_event": _graph(history=[""]),
}


@pytest.mark.parametrize("name", sorted(BREAKS))
def test_constraint_is_enforced(name: str, tmp_path: Path) -> None:
    rec = _base()
    BREAKS[name](rec)
    lines = HAND_WRITTEN.splitlines()
    lines[1] = json.dumps({"kind": "record", "record": rec})
    path = tmp_path / "bad.jsonl"
    path.write_text("\n".join(lines[:2]) + "\n")
    with pytest.raises(IngestionError):
        load_records(path)


def test_base_record_loads(tmp_path: Path) -> None:
    path = tmp_path / "ok.jsonl"
    path.write_text(HAND_WRITTEN)
    load_records(path)

"""Static multi-node delegation graphs (Task 11; spec tests 5 and 11)."""

from __future__ import annotations

import dataclasses
import json
import math
from typing import TYPE_CHECKING, Any

import pytest

from agent_contracts.certification import (
    GraphSpec,
    IngestionResult,
    graph_issues,
    issue_from_dict,
    load_records,
    record_from_dict,
    record_to_dict,
    records_digest,
    write_records,
)
from agent_contracts.certification.checks import Verdict, certify_run
from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Coverage,
    DerivedEvidence,
    Grant,
    IngestionIssue,
    Limit,
    Stop,
    StopStatus,
)
from agent_contracts.certification.population import CertificationConfig, certify_runs
from agent_contracts.certification.render import to_json, to_markdown
from agent_contracts.certification.replay import OUT_FLOW_FLOOR_REASON, Excess, replay
from tests.certification.conftest import make_grant, make_record

if TYPE_CHECKING:
    from pathlib import Path

ROOT = "root"
NA = Limit(bound=Bound.NOT_APPLICABLE)
UNB = Limit(bound=Bound.UNBOUNDED)
UNK = Limit(bound=Bound.UNKNOWN)


def grant_with(**limits: Limit) -> Grant:
    base = make_grant()
    merged = dict(base.limits)
    merged.update(limits)
    return dataclasses.replace(base, limits=merged)


def alloc(**kw: Any) -> dict[str, Any]:
    """An edge allocation stating every conserved scalar; keywords override."""
    out: dict[str, Any] = {"tokens": 100, "cost_usd": 0.4, "tool_invocations": 10, "iterations": 4}
    out.update(kw)
    return {k: v for k, v in out.items() if v is not None}


def spent(**kw: Any) -> Consumption:
    """Fully recorded consumption, zero unless stated, per-tool EXHAUSTIVE."""
    fields: dict[str, Any] = {
        "tokens": 0,
        "cost_usd": 0.0,
        "tool_invocations": 0,
        "iterations": 0,
        "per_tool_coverage": Coverage.EXHAUSTIVE,
    }
    fields.update(kw)
    return Consumption(**fields)


def graph_record(
    *,
    nodes: tuple[str, ...] = ("a",),
    edges: tuple[tuple[str, str, dict[str, Any]], ...] = ((ROOT, "a", alloc()),),
    consumption: dict[str, Consumption] | None = None,
    grant: Grant | None = None,
    total: Consumption | None = None,
    node_limits: dict[str, dict[str, Any]] | None = None,
    history: tuple[str, ...] = (),
    **overrides: Any,
) -> Any:
    if consumption is None:
        consumption = {ROOT: spent(), **{n: spent() for n in nodes}}
    spec = GraphSpec(
        nodes=nodes,
        edges=edges,
        consumption=consumption,
        node_limits=node_limits or {},
        history=history,
    )
    return make_record(
        grant=grant or make_grant(),
        consumption=total if total is not None else Consumption(elapsed_s=100.0),
        graph=spec,
        **overrides,
    )


def keys(excesses: tuple[Excess, ...]) -> set[tuple[str, str]]:
    return {(e.node, e.dimension) for e in excesses}


# ---------------------------------------------------------------- spec test 5


def test_undeclared_named_tool_at_child() -> None:
    rec = graph_record(
        nodes=("child",),
        edges=((ROOT, "child", alloc(tool_invocations=5)),),
        consumption={
            ROOT: spent(),
            "child": spent(tool_invocations=5, per_tool={"write": 5}),
        },
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if (e.node, e.dimension) == ("child", "tool:write")]
    assert ex.limit is None
    assert ex.used == 5
    assert ex.excess == 5
    assert ("child", "tool_invocations") in cert.checked


def test_names_removed_never_certifies() -> None:
    rec = graph_record(
        nodes=("child",),
        edges=((ROOT, "child", alloc(tool_invocations=5)),),
        consumption={
            ROOT: spent(),
            "child": spent(tool_invocations=5, per_tool_coverage=Coverage.ABSENT),
        },
    )
    cert = certify_run(rec)
    assert ("child", "tool:*") in cert.unverifiable
    assert cert.verdict is not Verdict.CERTIFIED
    assert cert.verdict is Verdict.UNVERIFIABLE


# ---------------------------------------------------------------- flows


def test_out_flow_in_excess() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=(
            (ROOT, "a", alloc(tokens=100)),
            ("a", "b", alloc(tokens=60, cost_usd=0.2, tool_invocations=5, iterations=2)),
        ),
        consumption={ROOT: spent(), "a": spent(tokens=50), "b": spent()},
    )
    res = replay(rec)
    assert res.excesses == (
        Excess(
            node="a",
            dimension="tokens",
            phase="agent",
            limit=100,
            used=50,
            out_flow=60,
            excess=10,
            tolerance=0.0,
            beyond_tolerance=10,
            floor=False,
        ),
    )


def test_floor_with_out_flow_proves_excess() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=(
            (ROOT, "a", alloc(tokens=100)),
            ("a", "b", alloc(tokens=60, cost_usd=0.2, tool_invocations=5, iterations=2)),
        ),
        consumption={
            ROOT: spent(),
            "a": spent(tokens=45, lower_bound=frozenset({"tokens"}), per_tool_coverage="partial"),
            "b": spent(),
        },
    )
    [ex] = replay(rec).excesses
    assert (ex.node, ex.dimension, ex.used, ex.out_flow, ex.excess, ex.floor) == (
        "a",
        "tokens",
        45,
        60,
        5,
        True,
    )


def test_floor_plus_out_flow_decides_exactly_past_2_53() -> None:
    """A floor of 2**53-1 plus an out-flow of 2.0 is 2**53+1, one over a 2.0**53 cap.

    Every operand is representable; only their float SUM rounds (to the cap,
    ties-to-even), which hid the excess before the decision was made exact.
    """
    cap = 2.0**53
    rec = graph_record(
        grant=make_grant(cost_usd=cap),
        nodes=("a", "b"),
        edges=(
            (ROOT, "a", alloc(cost_usd=cap)),
            ("a", "b", alloc(tokens=60, cost_usd=2.0, tool_invocations=5, iterations=2)),
        ),
        consumption={
            ROOT: spent(),
            "a": spent(
                cost_usd=2**53 - 1, lower_bound=frozenset({"cost_usd"}), per_tool_coverage="partial"
            ),
            "b": spent(),
        },
    )
    [ex] = [e for e in replay(rec).excesses if e.dimension == "cost_usd"]
    assert (ex.node, ex.used, ex.out_flow, ex.floor) == ("a", 2**53 - 1, 2.0, True)
    assert ex.excess == 1
    assert ex.beyond_tolerance == 1
    assert type(ex.excess) is float  # a float operand: a plain public value
    assert certify_run(rec).verdict is Verdict.VIOLATED


def test_all_float_floor_plus_out_flow_keeps_the_float_path() -> None:
    """Two floats are summed and compared as floats, bit for bit as before."""
    rec = graph_record(
        grant=make_grant(cost_usd=1.0),
        nodes=("a", "b"),
        edges=(
            (ROOT, "a", alloc(cost_usd=1.0)),
            ("a", "b", alloc(tokens=60, cost_usd=0.7, tool_invocations=5, iterations=2)),
        ),
        consumption={
            ROOT: spent(),
            "a": spent(
                cost_usd=0.4, lower_bound=frozenset({"cost_usd"}), per_tool_coverage="partial"
            ),
            "b": spent(),
        },
    )
    [ex] = [e for e in replay(rec).excesses if e.dimension == "cost_usd"]
    assert ex.excess == 0.4 + 0.7 - 1.0  # the float expression, not Fraction's 0.1
    assert type(ex.excess) is float


def test_root_local_consumption_and_out_flow() -> None:
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=Bound.FINITE, value=150)),
        consumption={ROOT: spent(tokens=60), "a": spent(tokens=10)},
    )
    [ex] = replay(rec).excesses
    assert (ex.node, ex.dimension, ex.used, ex.out_flow, ex.limit, ex.excess) == (
        ROOT,
        "tokens",
        60,
        100,
        150,
        10,
    )


def test_same_dimension_two_nodes() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={ROOT: spent(), "a": spent(tokens=10), "b": spent(tokens=None)},
    )
    cert = certify_run(rec)
    assert ("a", "tokens") in cert.checked
    assert cert.unverifiable[("b", "tokens")] == "not recorded"
    assert ("b", "tokens") not in cert.checked


def test_not_applicable_not_charged() -> None:
    rec = graph_record(
        grant=grant_with(iterations=NA),
        edges=((ROOT, "a", alloc(iterations=None)),),
        consumption={ROOT: spent(iterations=None), "a": spent(iterations=None)},
    )
    assert graph_issues(rec) == ()
    cert = certify_run(rec)
    every = set(cert.checked) | set(cert.unverifiable)
    assert not any(dim == "iterations" for _, dim in every)
    assert cert.verdict is Verdict.CERTIFIED


def test_not_applicable_dimension_ignored_even_when_spent() -> None:
    rec = graph_record(
        grant=grant_with(iterations=NA),
        edges=((ROOT, "a", alloc(iterations=None)),),
        consumption={ROOT: spent(iterations=99), "a": spent(iterations=99)},
    )
    assert certify_run(rec).verdict is Verdict.CERTIFIED


def test_unknown_root_dimension_unverifiable_at_every_node() -> None:
    rec = graph_record(grant=grant_with(cost_usd=UNK), edges=((ROOT, "a", alloc()),))
    cert = certify_run(rec)
    assert cert.unverifiable[(ROOT, "cost_usd")] == "limit unknown"
    assert cert.unverifiable[("a", "cost_usd")] == "limit unknown"
    assert cert.verdict is Verdict.UNVERIFIABLE


def test_unbounded_root_finite_edge() -> None:
    cost = graph_record(
        grant=grant_with(cost_usd=UNB),
        nodes=("child",),
        edges=((ROOT, "child", alloc(cost_usd=2.0)),),
        consumption={ROOT: spent(), "child": spent(cost_usd=3.0)},
    )
    cert = certify_run(cost)
    assert keys(cert.excesses) == {("child", "cost_usd")}
    assert cert.excesses[0].excess == pytest.approx(1.0)
    assert cert.excesses[0].limit == 2.0

    scout = graph_record(
        grant=grant_with(tool_invocations=UNB),
        nodes=("scout",),
        edges=((ROOT, "scout", alloc(tool_invocations=5, **{"tool:intervene": 10})),),
        consumption={
            ROOT: spent(),
            "scout": spent(tool_invocations=6, per_tool={"intervene": 6}),
        },
    )
    cert = certify_run(scout)
    assert keys(cert.excesses) == {("scout", "tool_invocations")}
    assert cert.excesses[0].excess == 1


def test_zero_edge_allocation_is_a_real_zero_grant() -> None:
    rec = graph_record(
        edges=((ROOT, "a", alloc(iterations=0)),),
        consumption={ROOT: spent(), "a": spent(iterations=1)},
    )
    cert = certify_run(rec)
    assert keys(cert.excesses) == {("a", "iterations")}


def test_edge_missing_scalar_is_issue() -> None:
    rec = graph_record(edges=((ROOT, "a", alloc(iterations=None)),))
    [issue] = graph_issues(rec)  # the target only: the source keeps its own floor proof
    assert (issue.node, issue.dimensions, issue.key) == ("a", frozenset({"iterations"}), rec.key)
    cert = certify_run(rec)
    assert cert.unverifiable[("a", "iterations")] == "ingestion issue"
    assert cert.unverifiable[(ROOT, "iterations")] == OUT_FLOW_FLOOR_REASON
    assert cert.verdict is Verdict.UNVERIFIABLE
    # The explicit 0 placed for the omitted key is never judged, even by replay alone.
    spending = graph_record(
        edges=((ROOT, "a", alloc(iterations=None)),),
        consumption={ROOT: spent(), "a": spent(iterations=3)},
    )
    res = replay(spending)
    assert res.excesses == ()
    assert res.unverifiable[("a", "iterations")] == "ingestion issue"


def test_node_scoped_issue() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={ROOT: spent(), "a": spent(tokens=150), "b": spent(tokens=150)},
    )
    issue = IngestionIssue(
        source="s", message="tokens doubtful", key=rec.key, dimensions={"tokens"}, node="a"
    )
    cert = certify_run(rec, issues=[issue])
    assert keys(cert.excesses) == {("b", "tokens")}
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"
    assert cert.verdict is Verdict.VIOLATED


def test_unscoped_issue_targets_every_node() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={ROOT: spent(), "a": spent(tokens=150), "b": spent(tokens=150)},
    )
    issue = IngestionIssue(source="s", message="m", key=rec.key, dimensions={"tokens"})
    cert = certify_run(rec, issues=[issue])
    assert cert.excesses == ()
    for node in (ROOT, "a", "b"):
        assert cert.unverifiable[(node, "tokens")] == "ingestion issue"


def test_node_limit_disagreement_is_issue() -> None:
    rec = graph_record(node_limits={"a": {"tokens": 99, "cost_usd": 0.4}})
    issues = graph_issues(rec)
    assert len(issues) == 1
    assert (issues[0].node, issues[0].dimensions) == ("a", frozenset({"tokens"}))
    cert = certify_run(rec)
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"
    assert ("a", "cost_usd") in cert.checked


def test_node_limit_agreement_is_not_an_issue() -> None:
    rec = graph_record(node_limits={"a": {"tokens": 100, "cost_usd": 0.4 + 1e-12}})
    assert graph_issues(rec) == ()


def test_run_total_mismatch_is_issue() -> None:
    consumption = {ROOT: spent(tokens=5), "a": spent(tokens=10)}
    ok = graph_record(consumption=consumption, total=spent(tokens=15))
    assert graph_issues(ok) == ()
    bad = graph_record(consumption=consumption, total=spent(tokens=16, cost_usd=1e-12))
    [issue] = graph_issues(bad)
    assert issue.node is None
    assert issue.dimensions == frozenset({"tokens"})
    cert = certify_run(bad)
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"
    assert cert.verdict is Verdict.UNVERIFIABLE


def test_missing_node_consumption_is_issue() -> None:
    rec = graph_record(consumption={ROOT: spent()})
    [issue] = graph_issues(rec)
    assert issue.node == "a"
    # Scoped to the conserved dimensions (fix wave item 5): never time.
    assert issue.dimensions == frozenset(
        {"tokens", "cost_usd", "tool_invocations", "iterations", "tool:*"}
    )
    cert = certify_run(rec)
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"
    assert cert.verdict is Verdict.UNVERIFIABLE


def test_history_unverifiable() -> None:
    rec = graph_record(history=("release",))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert "dynamic graph history not supported in v1" in set(cert.unverifiable.values())
    assert cert.unverifiable[("a", "tokens")] == "dynamic graph history not supported in v1"


def test_two_nodes_both_over() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={ROOT: spent(), "a": spent(tokens=101), "b": spent(iterations=5)},
    )
    cert = certify_run(rec)
    assert keys(cert.excesses) == {("a", "tokens"), ("b", "iterations")}
    assert cert.verdict is Verdict.VIOLATED


def test_stop_on_only_one_node_labels_per_node() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={ROOT: spent(), "a": spent(tokens=101), "b": spent(tokens=101)},
        stops=(Stop(dimension="tokens", phase="agent", node="a", source_event="cap"),),
        stop_status=StopStatus.OBSERVED,
    )
    cert = certify_run(rec)
    labels = {(f.node, f.label.value) for f in cert.findings if f.label is not None}
    assert labels == {("a", "stopped late"), ("b", "no stop recorded")}
    assert cert.label is not None and cert.label.value == "no stop recorded"


def test_over_allocation_is_a_per_run_issue() -> None:
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=Bound.FINITE, value=50)),
        edges=((ROOT, "a", alloc(tokens=100)),),
    )
    [issue] = graph_issues(rec)
    assert issue.node is None and "time_s" not in issue.dimensions
    assert issue.dimensions >= {"tokens", "cost_usd", "tool_invocations", "iterations", "tool:*"}
    assert "malformed" in issue.message
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.excesses == ()


def test_cycle_is_a_per_run_issue() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), ("a", "b", alloc(tokens=10)), ("b", "a", alloc(tokens=5))),
    )
    issues = graph_issues(rec)
    assert any("cycle" in i.message for i in issues)
    assert certify_run(rec).verdict is Verdict.UNVERIFIABLE


def test_direct_certify_run_matches_certify_runs() -> None:
    rec = graph_record(node_limits={"a": {"tokens": 99}})
    direct = certify_run(rec)
    data = IngestionResult(
        records=(rec,), issues=graph_issues(rec), source_counts={"f": 1}, adapters={"t": "1"}
    )
    via = certify_runs(
        data, CertificationConfig(attempt="last", missing="complete_case")
    ).certificates[0]
    assert via.verdict is direct.verdict
    assert via.unverifiable == direct.unverifiable
    assert via.issues == direct.issues  # graph issues are not duplicated


# ---------------------------------------------------------------- construction


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"nodes": ("root",)}, "root"),
        ({"nodes": ("a", "a")}, "duplicate"),
        ({"edges": ((ROOT, "zz", alloc()),)}, "endpoint"),
        ({"edges": ((ROOT, "a", {"bogus": 1}),)}, "allocation key"),
        ({"edges": ((ROOT, "a", {"time_s": 1}),)}, "allocation key"),
        ({"edges": ((ROOT, "a", {"tokens": True}),)}, "tokens"),
        ({"edges": ((ROOT, "a", {"tokens": -1}),)}, "tokens"),
        ({"edges": ((ROOT, "a", {"cost_usd": math.inf}),)}, "cost_usd"),
        ({"edges": ((ROOT, "a", {"cost_usd": math.nan}),)}, "cost_usd"),
        ({"edges": ((ROOT, "a", {"tokens": 5.0}),)}, "tokens"),
        ({"edges": ((ROOT, "a", {"tool:x": 1.5}),)}, "tool:x"),
        ({"consumption": {"zz": Consumption()}}, "unknown node"),
        ({"node_limits": {"zz": {"tokens": 1}}}, "unknown node"),
        ({"node_limits": {"a": {"tokens": 1.5}}}, "tokens"),
    ],
)
def test_construction_validation(kwargs: dict[str, Any], match: str) -> None:
    base: dict[str, Any] = {
        "nodes": ("a",),
        "edges": ((ROOT, "a", alloc()),),
        "consumption": {ROOT: spent(), "a": spent()},
    }
    base.update(kwargs)
    with pytest.raises(ValueError, match=match):
        GraphSpec(**base)


def test_record_rejects_a_non_graph() -> None:
    with pytest.raises(ValueError, match="graph"):
        make_record(graph=object())


def test_graph_record_serialises() -> None:
    allocation = alloc()
    limits = {"tokens": 100}
    node_limits = {"a": limits}
    edges = [(ROOT, "a", allocation)]
    nodes = ["a"]
    consumption = {ROOT: spent(), "a": spent()}
    spec = GraphSpec(
        nodes=tuple(nodes),
        edges=tuple(edges),
        consumption=consumption,
        node_limits=node_limits,
    )
    rec = make_record(graph=spec, consumption=Consumption(elapsed_s=100.0))
    before = records_digest([rec])
    snapshot = json.dumps(record_to_dict(rec), sort_keys=True)
    allocation["tokens"] = 999
    allocation["tool:new"] = 1
    limits["tokens"] = 1
    node_limits["b"] = {}
    consumption["b"] = spent()
    nodes.append("b")
    edges.append(("a", "b", alloc()))
    assert records_digest([rec]) == before
    assert json.dumps(record_to_dict(rec), sort_keys=True) == snapshot
    assert spec.edges[0][2]["tokens"] == 100
    with pytest.raises(TypeError):
        spec.edges[0][2]["tokens"] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        spec.consumption["x"] = spent()  # type: ignore[index]


def test_edge_and_node_order_do_not_change_the_digest() -> None:
    edges = ((ROOT, "a", alloc()), (ROOT, "b", alloc()), ("a", "c", alloc(tokens=10)))
    consumption = {ROOT: spent(), "a": spent(), "b": spent(), "c": spent()}
    one = graph_record(nodes=("a", "b", "c"), edges=edges, consumption=consumption)
    two = graph_record(nodes=("c", "b", "a"), edges=edges[::-1], consumption=consumption)
    assert one == two
    assert records_digest([one]) == records_digest([two])


def test_jsonl_graph_record(tmp_path: Path) -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=(
            (ROOT, "a", alloc(**{"tool:write": 3})),
            ("a", "b", alloc(tokens=60, cost_usd=0.2, tool_invocations=5, iterations=2)),
        ),
        consumption={
            ROOT: spent(),
            "a": spent(tokens=50, tool_invocations=4, per_tool={"write": 4}),
            "b": spent(cost_usd=0.1),
        },
        node_limits={"a": {"tokens": 100, "cost_usd": 0.4}},
        history=(),
    )
    path = tmp_path / "g.jsonl"
    write_records(path, [rec], adapter="test@1", adapter_version="1")
    loaded = load_records(path)
    assert loaded.records == (rec,)
    assert records_digest(loaded.records) == records_digest([rec])
    assert certify_run(loaded.records[0]).verdict is certify_run(rec).verdict
    assert certify_run(rec).verdict is Verdict.VIOLATED
    assert record_from_dict(record_to_dict(rec)) == rec
    edges = record_to_dict(rec)["graph"]["edges"]  # type: ignore[index]
    [edge] = [e for e in edges if e[0] == ROOT]
    assert edge[2]["tokens"] == 100 and edge[2]["cost_usd"] == repr(0.4)


def test_jsonl_graph_decoding_is_strict() -> None:
    rec = graph_record()
    data = record_to_dict(rec)
    bad = json.loads(json.dumps(data))
    bad["graph"]["edges"][0][2]["tokens"] = 1.5  # the only edge: root -> a
    with pytest.raises(Exception, match=r"record\.graph\.edges\[0\]"):
        record_from_dict(bad)
    bad = json.loads(json.dumps(data))
    bad["graph"]["mystery"] = 1
    with pytest.raises(Exception, match=r"record\.graph.*mystery"):
        record_from_dict(bad)
    bad = json.loads(json.dumps(data))
    del bad["graph"]["consumption"]
    with pytest.raises(Exception, match=r"record\.graph.*consumption"):
        record_from_dict(bad)
    bad = json.loads(json.dumps(data))
    bad["graph"]["consumption"]["a"]["tokens"] = -1
    with pytest.raises(Exception, match=r"record\.graph\.consumption\.a\.tokens"):
        record_from_dict(bad)
    bad = json.loads(json.dumps(data))
    bad["graph"]["edges"][0] = ["root", "a"]
    with pytest.raises(Exception, match=r"record\.graph\.edges\[0\]"):
        record_from_dict(bad)


# ---------------------------------------------------------------- rendering


def test_two_node_record_renders_its_nodes() -> None:
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={ROOT: spent(), "a": spent(tokens=150), "b": spent(tokens=None)},
    )
    data = IngestionResult(records=(rec,), issues=(), source_counts={"f": 1}, adapters={"t": "1"})
    report = certify_runs(data, CertificationConfig(attempt="last", missing="complete_case"))
    text = to_markdown(report)
    assert "node a: used 150, limit 100, raw excess 50" in text
    assert "recorded tokens at node a exceeds the grant as derived" in text
    assert "b / tokens: not recorded" in text
    payload = json.loads(to_json(report))
    cert = payload["certificates"][0]
    assert {"key": ["b", "tokens"], "value": "not recorded"} in cert["unverifiable"]
    assert cert["findings"][0]["excess"]["node"] == "a"


def test_random_exact_graphs_match_an_independent_oracle() -> None:
    """Fully recorded graphs: excesses are exactly where own + out-flow > in-flow."""
    import random

    rng = random.Random(11)
    for _ in range(300):
        nodes = tuple(f"n{i}" for i in range(rng.randint(1, 4)))
        order = (ROOT, *nodes)
        edges: list[tuple[str, str, dict[str, Any]]] = []
        for j, target in enumerate(nodes, start=1):
            for source in rng.sample(order[:j], rng.randint(1, j)):
                a: dict[str, Any] = {
                    "tokens": rng.randint(0, 50),
                    "cost_usd": rng.choice([0.0, 0.25, 0.5]),
                    "tool_invocations": rng.randint(0, 6),
                    "iterations": rng.randint(1, 3),
                }
                if rng.random() < 0.5:
                    a["tool:x"] = rng.randint(0, 3)
                edges.append((source, target, a))
        consumption = {
            n: spent(
                tokens=rng.randint(0, 60),
                cost_usd=rng.choice([0.0, 0.25, 0.5]),
                tool_invocations=(x := rng.randint(0, 3)),
                iterations=rng.randint(0, 3),
                per_tool={"x": x},
            )
            for n in order
        }
        grant = grant_with(
            tokens=Limit(bound=Bound.FINITE, value=10_000),
            cost_usd=Limit(bound=Bound.FINITE, value=100.0),
            tool_invocations=Limit(bound=Bound.FINITE, value=1000),
            iterations=Limit(bound=Bound.FINITE, value=1000),
        )
        rec = graph_record(nodes=nodes, edges=tuple(edges), consumption=consumption, grant=grant)
        if graph_issues(rec):
            continue  # over-allocated by construction: a malformed-record issue, checked above
        expected: set[tuple[str, str]] = set()
        for n in nodes:
            ins = [e[2] for e in edges if e[1] == n]
            outs = [e[2] for e in edges if e[0] == n]
            for dim in ("tokens", "cost_usd", "tool_invocations", "iterations", "tool:x"):
                own = (
                    consumption[n].per_tool["x"]
                    if dim == "tool:x"
                    else getattr(consumption[n], dim)
                )
                out = sum(o.get(dim, 0) for o in outs)
                declared = any(dim in i for i in ins)
                cap = sum(i.get(dim, 0) for i in ins)
                tol = 1e-9 if dim == "cost_usd" else 0
                if own + out > cap + tol or (dim == "tool:x" and not declared and own + out > 0):
                    expected.add((n, dim))
        assert keys(replay(rec).excesses) == expected


def test_aggregate_proven_by_named_calls_is_reported_once() -> None:
    """Named calls are charged by name; the unrecorded aggregate is proven by their sum."""
    rec = graph_record(
        edges=((ROOT, "a", alloc(tool_invocations=5, **{"tool:write": 10})),),
        consumption={
            ROOT: spent(),
            "a": spent(tool_invocations=None, per_tool={"write": 6}, per_tool_coverage="partial"),
        },
    )
    res = replay(rec)
    agg = [e for e in res.excesses if e.dimension == "tool_invocations"]
    assert len(agg) == 1 and agg[0].floor is True and agg[0].used == 6
    assert ("a", "tool:write") in res.checked


def test_unknown_root_tool_is_not_judged_at_a_child() -> None:
    rec = graph_record(
        grant=grant_with(**{"tool:x": UNK}),
        consumption={ROOT: spent(), "a": spent(tool_invocations=3, per_tool={"x": 3})},
    )
    res = replay(rec)
    assert res.excesses == ()
    assert res.unverifiable[("a", "tool:x")] == "limit unknown"
    assert res.unverifiable[(ROOT, "tool:x")] == "limit unknown"


def test_run_total_with_floors() -> None:
    nodes = {ROOT: spent(tokens=6, lower_bound=frozenset({"tokens"}), per_tool_coverage="partial")}
    over = graph_record(consumption={**nodes, "a": spent(tokens=5)}, total=spent(tokens=10))
    assert [i.dimensions for i in graph_issues(over)] == [frozenset({"tokens"})]
    within = graph_record(consumption={**nodes, "a": spent(tokens=4)}, total=spent(tokens=10))
    assert graph_issues(within) == ()
    floor_total = spent(tokens=20, lower_bound=frozenset({"tokens"}), per_tool_coverage="partial")
    exact = {ROOT: spent(tokens=5), "a": spent(tokens=10)}
    assert len(graph_issues(graph_record(consumption=exact, total=floor_total))) == 1
    ok_floor = spent(tokens=12, lower_bound=frozenset({"tokens"}), per_tool_coverage="partial")
    assert graph_issues(graph_record(consumption=exact, total=ok_floor)) == ()


def test_run_total_per_tool() -> None:
    parts = {ROOT: spent(tool_invocations=1, per_tool={"w": 1}), "a": spent()}
    ok = graph_record(consumption=parts, total=spent(tool_invocations=1, per_tool={"w": 1}))
    assert graph_issues(ok) == ()
    bad = graph_record(consumption=parts, total=spent(tool_invocations=2, per_tool={"w": 2}))
    dims = {d for i in graph_issues(bad) for d in i.dimensions}
    assert dims == {"tool_invocations", "tool:w"}


def test_node_limit_edge_cases() -> None:
    rec = graph_record(
        grant=grant_with(iterations=NA),
        edges=((ROOT, "a", alloc(iterations=None)),),
        consumption={ROOT: spent(iterations=None), "a": spent(iterations=None)},
        node_limits={"a": {"iterations": 7, "tool:never": 0}, ROOT: {"tokens": 1000}},
    )
    assert graph_issues(rec) == ()  # NA is never validated; an ungranted tool is zero
    unbounded_root = graph_record(grant=grant_with(tokens=UNB), node_limits={ROOT: {"tokens": 5}})
    [issue] = graph_issues(unbounded_root)
    assert (issue.node, issue.dimensions) == (ROOT, frozenset({"tokens"}))
    assert "unbounded" in issue.message


# ---------------------------------------------------------------- fix round 1

INCOMPLETE = DerivedEvidence(
    method="m", calibration="c", population="p", evidence="", checked=False
)


def test_missing_scalar_source_root_keeps_its_proven_excess() -> None:
    """Root grant 1000 tokens, root->a omits tokens, root-local 2000: proven regardless."""
    rec = graph_record(
        edges=((ROOT, "a", alloc(tokens=None)),),
        consumption={ROOT: spent(tokens=2000), "a": spent()},
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "tokens"]
    assert (ex.node, ex.used, ex.out_flow, ex.limit, ex.excess, ex.floor) == (
        ROOT,
        2000,
        0,
        1000,
        1000,
        True,
    )


def test_missing_scalar_source_node_keeps_its_proven_excess() -> None:
    """a in-flow 100, a->b omits tokens, a consumes 150: proven floor excess at a."""
    onward = alloc(tokens=None, cost_usd=0.1, tool_invocations=1, iterations=1)
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), ("a", "b", onward)),
        consumption={ROOT: spent(), "a": spent(tokens=150), "b": spent()},
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if (e.node, e.dimension) == ("a", "tokens")]
    assert (ex.used, ex.out_flow, ex.limit, ex.excess, ex.floor) == (150, 0, 100, 50, True)
    assert cert.unverifiable[("b", "tokens")] == "ingestion issue"
    within = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), ("a", "b", onward)),
        consumption={ROOT: spent(), "a": spent(tokens=50), "b": spent()},
    )
    cert = certify_run(within)
    assert cert.unverifiable[("a", "tokens")] == OUT_FLOW_FLOOR_REASON
    assert ("a", "tokens") not in cert.checked
    assert cert.verdict is Verdict.UNVERIFIABLE


def test_missing_scalar_into_a_delegating_node_is_malformed() -> None:
    """The placeholder 0 leaves a nothing to delegate onward: allocate() rejects the graph."""
    rec = graph_record(
        nodes=("a", "b"),
        edges=(
            (ROOT, "a", alloc(tokens=None)),
            ("a", "b", alloc(tokens=10, cost_usd=0.1, tool_invocations=1, iterations=1)),
        ),
    )
    issues = graph_issues(rec)
    assert any(i.node is None and "malformed" in i.message for i in issues)
    assert certify_run(rec).verdict is Verdict.UNVERIFIABLE


def test_run_total_ignores_incomplete_derived_values() -> None:
    """An unusable run total must not knock out an exact proven excess."""
    total = Consumption(tokens=999, elapsed_s=100.0, derived={"tokens": INCOMPLETE})
    rec = graph_record(consumption={ROOT: spent(), "a": spent(tokens=150)}, total=total)
    assert graph_issues(rec) == ()
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    assert keys(cert.excesses) == {("a", "tokens")}
    part = graph_record(
        consumption={ROOT: spent(), "a": spent(tokens=50, derived={"tokens": INCOMPLETE})},
        total=spent(tokens=10),
    )
    assert graph_issues(part) == ()  # an unusable part creates no spurious mismatch


def test_not_applicable_tools_are_not_judged_at_any_node() -> None:
    grant = grant_with(tool_invocations=NA)
    named = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tool_invocations=None)),),
        consumption={ROOT: spent(), "a": spent(tool_invocations=2, per_tool={"w": 2})},
    )
    cert = certify_run(named)
    assert cert.excesses == ()
    assert not any(d.startswith("tool:") for _, d in set(cert.checked) | set(cert.unverifiable))
    assert cert.verdict is Verdict.CERTIFIED
    anonymous = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tool_invocations=None)),),
        consumption={
            ROOT: spent(),
            "a": spent(tool_invocations=2, per_tool_coverage=Coverage.ABSENT),
        },
    )
    cert = certify_run(anonymous)
    assert ("a", "tool:*") not in cert.unverifiable
    assert cert.verdict is Verdict.CERTIFIED


def test_root_declared_tool_stays_applicable_under_na_aggregate() -> None:
    grant = grant_with(tool_invocations=NA, **{"tool:w": Limit(bound=Bound.FINITE, value=5)})
    named = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tool_invocations=None)),),
        consumption={ROOT: spent(), "a": spent(tool_invocations=2, per_tool={"w": 2})},
    )
    cert = certify_run(named)
    [ex] = cert.excesses
    assert (ex.node, ex.dimension, ex.limit, ex.used) == ("a", "tool:w", None, 2)
    anonymous = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tool_invocations=None, **{"tool:w": 3})),),
        consumption={
            ROOT: spent(),
            "a": spent(tool_invocations=2, per_tool_coverage=Coverage.ABSENT),
        },
    )
    cert = certify_run(anonymous)
    assert ("a", "tool:*") in cert.unverifiable
    assert cert.verdict is Verdict.UNVERIFIABLE


def test_undeclared_tool_judged_when_root_declares_any_tool() -> None:
    """Any root tool:<name> activates the per-tool regime everywhere (spec line 310)."""
    grant = grant_with(tool_invocations=NA, **{"tool:w": Limit(bound=Bound.FINITE, value=5)})
    rec = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tool_invocations=None, **{"tool:w": 3})),),
        consumption={ROOT: spent(), "a": spent(tool_invocations=2, per_tool={"x": 2})},
    )
    cert = certify_run(rec)
    [ex] = cert.excesses
    assert (ex.node, ex.dimension, ex.used) == ("a", "tool:x", 2)
    assert ex.limit is None
    assert cert.verdict is Verdict.VIOLATED
    assert not any(d == "tool_invocations" for _, d in set(cert.checked) | set(cert.unverifiable))


# ---------------------------------------------------------------- fix wave (items 1-7)


def test_large_count_node_excess_is_exact() -> None:
    """Item 1: a child's int count is compared int against int."""
    big = 2**53
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=Bound.FINITE, value=big + 10)),
        edges=((ROOT, "a", alloc(tokens=big + 3)),),
        consumption={ROOT: spent(), "a": spent(tokens=big + 4)},
    )
    cert = certify_run(rec)
    assert [(e.node, e.dimension, e.excess) for e in cert.excesses] == [("a", "tokens", 1)]
    at = graph_record(
        grant=grant_with(tokens=Limit(bound=Bound.FINITE, value=big + 10)),
        edges=((ROOT, "a", alloc(tokens=big + 1)),),
        consumption={ROOT: spent(), "a": spent(tokens=big + 1)},
    )
    assert certify_run(at).excesses == ()


def _cx2(total_cost: float | None = 3e-9, root_cost: float | None = 0.0, **child: Any) -> Any:
    """Root grant $1e-9, $2e-9 delegated to a child that spends $3e-9."""
    grant = grant_with(cost_usd=Limit(bound=Bound.FINITE, value=1e-9))
    return graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(cost_usd=2e-9)),),
        consumption={ROOT: spent(cost_usd=root_cost), "a": spent(cost_usd=3e-9, **child)},
        total=Consumption(cost_usd=total_cost, elapsed_s=100.0),
    )


def test_cost_epsilon_is_applied_once_at_the_run_boundary() -> None:
    """Item 2: per-node epsilons must not accumulate past the run's grant."""
    rec = _cx2()
    assert graph_issues(rec) == ()
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "cost_usd"]
    assert (ex.node, ex.used, ex.out_flow, ex.limit, ex.floor) == (ROOT, 3e-9, 0, 1e-9, False)


def test_run_boundary_cost_uses_the_node_sum_when_the_total_is_missing() -> None:
    rec = _cx2(total_cost=None)
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "cost_usd"]
    assert (ex.node, ex.used, ex.out_flow) == (ROOT, 3e-9, 0)


def test_run_boundary_cost_not_reported_twice() -> None:
    """A node-level cost excess already proves the run: no second root excess."""
    grant = grant_with(cost_usd=Limit(bound=Bound.FINITE, value=1.0))
    rec = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(cost_usd=0.4)),),
        consumption={ROOT: spent(), "a": spent(cost_usd=2.0)},
        total=Consumption(cost_usd=2.0, elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert [(e.node, e.dimension) for e in cert.excesses if e.dimension == "cost_usd"] == [
        ("a", "cost_usd")
    ]


def test_run_boundary_cost_within_epsilon_certifies() -> None:
    grant = grant_with(cost_usd=Limit(bound=Bound.FINITE, value=0.3))
    rec = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(cost_usd=0.2)),),
        consumption={ROOT: spent(cost_usd=0.1), "a": spent(cost_usd=0.1 + 0.1)},
        total=Consumption(cost_usd=0.1 + 0.1 + 0.1, elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.CERTIFIED


def test_missing_inbound_allocation_never_proves_a_floor_excess() -> None:
    """Item 4: an edge omitting tokens leaves the child's token cap unknown."""
    grant = grant_with(tokens=Limit(bound=Bound.FINITE, value=100))
    rec = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tokens=None)),),
        consumption={
            ROOT: spent(),
            "a": spent(
                tokens=1, lower_bound=frozenset({"tokens"}), per_tool_coverage=Coverage.PARTIAL
            ),
        },
        total=Consumption(elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not any(e.node == "a" and e.dimension == "tokens" for e in cert.excesses)
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"


def test_missing_inbound_allocation_on_one_of_two_in_edges_is_unknown() -> None:
    """One in-edge states 5 tokens, the other omits tokens: a floor of 6 proves nothing."""
    floor6 = spent(tokens=6, lower_bound=frozenset({"tokens"}), per_tool_coverage=Coverage.PARTIAL)
    rec = graph_record(
        nodes=("a", "b", "c"),
        edges=(
            (ROOT, "a", alloc(tokens=10)),
            (ROOT, "b", alloc(tokens=10)),
            ("a", "c", alloc(tokens=5, cost_usd=0.1, tool_invocations=1, iterations=1)),
            ("b", "c", alloc(tokens=None, cost_usd=0.1, tool_invocations=1, iterations=1)),
        ),
        consumption={ROOT: spent(), "a": spent(), "b": spent(), "c": floor6},
    )
    cert = certify_run(rec)
    assert not any(e.node == "c" and e.dimension == "tokens" for e in cert.excesses)
    assert cert.unverifiable[("c", "tokens")] == "ingestion issue"


def test_malformed_graph_does_not_hide_a_time_excess() -> None:
    """Item 5: graph issues are scoped to the conserved dimensions, never time."""
    grant = grant_with(
        tokens=Limit(bound=Bound.FINITE, value=5), time_s=Limit(bound=Bound.FINITE, value=10.0)
    )
    rec = graph_record(
        grant=grant,
        edges=((ROOT, "a", alloc(tokens=6)),),
        total=Consumption(elapsed_s=20.0),
    )
    [issue] = graph_issues(rec)
    assert "malformed" in issue.message
    assert "time_s" not in issue.dimensions and "tokens" in issue.dimensions
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    assert [(e.node, e.dimension, e.excess) for e in cert.excesses] == [(ROOT, "time_s", 10.0)]
    assert cert.unverifiable[(ROOT, "tokens")] == "malformed delegation graph"


def test_missing_consumption_entry_does_not_hide_a_time_excess() -> None:
    grant = grant_with(time_s=Limit(bound=Bound.FINITE, value=10.0))
    rec = graph_record(
        grant=grant,
        consumption={"a": spent()},
        total=Consumption(elapsed_s=20.0),
    )
    issues = graph_issues(rec)
    assert any("no consumption entry" in i.message for i in issues)
    assert all("time_s" not in i.dimensions and i.dimensions for i in issues)
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    assert any(e.dimension == "time_s" for e in cert.excesses)


def test_issue_naming_an_unknown_node_is_fatal() -> None:
    """Item 6, part 1."""
    from agent_contracts.certification import IngestionError

    rec = graph_record()
    bad = IngestionIssue(source="s", message="m", key=rec.key, dimensions={"tokens"}, node="zz")
    with pytest.raises(IngestionError, match="node"):
        certify_run(rec, issues=[bad])
    data = IngestionResult(records=(rec,), issues=(bad,), source_counts={}, adapters={})
    with pytest.raises(IngestionError, match="node"):
        certify_runs(data, CertificationConfig(attempt="last", missing="exclude"))
    single = make_record()
    worker = IngestionIssue(source="s", message="m", key=single.key, node="worker")
    with pytest.raises(IngestionError, match="node"):
        certify_run(single, issues=[worker])


def test_node_scoped_time_issue_skips_the_run_time_check() -> None:
    """Item 6, part 2: a time issue at any node marks the run clock corrupt."""
    grant = grant_with(time_s=Limit(bound=Bound.FINITE, value=10.0))
    rec = graph_record(grant=grant, total=Consumption(elapsed_s=50.0))
    iss = IngestionIssue(
        source="s", message="clock corrupt", key=rec.key, dimensions={"time_s"}, node="a"
    )
    cert = certify_run(rec, issues=[iss])
    assert not any(e.dimension == "time_s" for e in cert.excesses)
    assert cert.unverifiable[(ROOT, "time_s")] == "ingestion issue"
    assert cert.verdict is Verdict.UNVERIFIABLE
    single = make_record(consumption=Consumption(tokens=5, elapsed_s=5000.0))
    at_root = IngestionIssue(
        source="s", message="clock corrupt", key=single.key, dimensions={"time_s"}, node=ROOT
    )
    assert certify_run(single, issues=[at_root]).verdict is Verdict.UNVERIFIABLE


def test_unattributed_flow_violation_is_unverifiable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Item 7: an "unknown" FlowViolation is never dropped."""
    from agent_contracts.core.delegation_graph import DelegationGraph, FlowViolation

    def fake(self: DelegationGraph) -> list[FlowViolation]:
        return [FlowViolation("a", "unknown", None, 0, 0, 0)]

    monkeypatch.setattr(DelegationGraph, "violations", fake)
    rec = graph_record()
    res = replay(rec)
    assert res.unverifiable[("a", "unknown")] == "unattributed flow violation"
    assert certify_run(rec).verdict is Verdict.UNVERIFIABLE


def test_report_digest_survives_a_json_rebuild_with_derived_graph_issues() -> None:
    """Fix wave item 8: derived graph issues ride in the JSON; the digest must agree."""
    rec = graph_record(node_limits={"a": {"tokens": 99}})
    assert graph_issues(rec)
    cfg = CertificationConfig(attempt="last", missing="exclude")
    report = certify_runs(
        IngestionResult(records=(rec,), issues=(), source_counts={}, adapters={}), cfg
    )
    payload = json.loads(to_json(report))
    records = [record_from_dict(c["record"]) for c in payload["certificates"]]
    issues = [issue_from_dict(i) for c in payload["certificates"] for i in c["issues"]]
    again = certify_runs(
        IngestionResult(
            records=tuple(records), issues=tuple(issues), source_counts={}, adapters={}
        ),
        cfg,
    )
    assert again.digest == report.digest == payload["digest"]


# ---------------------------------------------------------------- fix wave 2 (items 1-7)

FIN = Bound.FINITE


def test_run_boundary_takes_the_node_sum_over_a_weaker_total_floor() -> None:
    """Wave 2 item 1 (CX2-1): a total floor of $0 must not hide the node sum."""
    rec = graph_record(
        grant=grant_with(cost_usd=Limit(bound=FIN, value=1.0)),
        edges=((ROOT, "a", alloc(cost_usd=1.0)),),
        consumption={ROOT: spent(cost_usd=0.00000000075), "a": spent(cost_usd=1.00000000075)},
        total=Consumption(cost_usd=0.0, lower_bound=frozenset({"cost_usd"}), elapsed_s=100.0),
    )
    assert graph_issues(rec) == ()
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "cost_usd"]
    assert (ex.node, ex.out_flow, ex.floor) == (ROOT, 0, False)
    assert ex.used == 0.00000000075 + 1.00000000075


def test_run_boundary_takes_a_total_floor_over_a_weaker_node_sum() -> None:
    """The stronger bound proves; when it is a floor, the excess is a floor."""
    rec = graph_record(
        grant=grant_with(cost_usd=Limit(bound=FIN, value=1.0)),
        edges=((ROOT, "a", alloc(cost_usd=1.0)),),
        consumption={ROOT: spent(cost_usd=0.0), "a": spent(cost_usd=None)},
        total=Consumption(cost_usd=2.0, lower_bound=frozenset({"cost_usd"}), elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "cost_usd"]
    assert (ex.node, ex.used, ex.floor) == (ROOT, 2.0, True)


def _cx2_tools(child: Consumption) -> Any:
    """Aggregate NA, root ``tool:shell = 0``, a child funded with tokens only."""
    grant = grant_with(
        cost_usd=NA, iterations=NA, tool_invocations=NA, **{"tool:shell": Limit(bound=FIN, value=0)}
    )
    return graph_record(
        grant=grant,
        edges=((ROOT, "a", {"tokens": 100}),),
        consumption={
            ROOT: Consumption(tokens=0, per_tool_coverage=Coverage.EXHAUSTIVE),
            "a": child,
        },
        total=Consumption(elapsed_s=100.0),
    )


def test_zero_tool_floor_is_not_evidence_of_no_tool_use() -> None:
    """Wave 2 item 2 (CX2-2): a floor of 0 says nothing about the child's tools."""
    rec = _cx2_tools(
        Consumption(
            tokens=10,
            tool_invocations=0,
            lower_bound=frozenset({"tool_invocations"}),
            per_tool_coverage=Coverage.ABSENT,
        )
    )
    assert graph_issues(rec) == ()
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert ("a", "tool:*") in cert.unverifiable


def test_usable_exact_zero_tool_count_is_evidence_of_no_tool_use() -> None:
    rec = _cx2_tools(Consumption(tokens=10, tool_invocations=0, per_tool_coverage=Coverage.ABSENT))
    assert certify_run(rec).verdict is Verdict.CERTIFIED


def test_unusable_exact_zero_tool_count_is_not_evidence_of_no_tool_use() -> None:
    incomplete = _cx2_tools(
        Consumption(
            tokens=10,
            tool_invocations=0,
            per_tool_coverage=Coverage.ABSENT,
            derived={"tool_invocations": INCOMPLETE},
        )
    )
    assert ("a", "tool:*") in certify_run(incomplete).unverifiable
    flagged = _cx2_tools(
        Consumption(tokens=10, tool_invocations=0, per_tool_coverage=Coverage.ABSENT)
    )
    issue = IngestionIssue(
        source="s",
        message="tool count corrupt",
        key=flagged.key,
        dimensions=frozenset({"tool_invocations"}),
        node="a",
    )
    assert ("a", "tool:*") in certify_run(flagged, issues=[issue]).unverifiable


def test_zero_tool_floor_on_a_single_node_is_not_evidence_either() -> None:
    """The single-node path with the CX2-2 shape: the root tool stays unverifiable."""
    grant = grant_with(
        cost_usd=NA, iterations=NA, tool_invocations=NA, **{"tool:shell": Limit(bound=FIN, value=0)}
    )
    rec = make_record(
        grant=grant,
        consumption=Consumption(
            tokens=10,
            tool_invocations=0,
            lower_bound=frozenset({"tool_invocations"}),
            per_tool_coverage=Coverage.ABSENT,
            elapsed_s=100.0,
        ),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert ("root", "tool:shell") in cert.unverifiable


def test_large_int_cost_child_scenario_is_rejected() -> None:
    """Wave 2 item 3 as of wave 5: an int cost above 2**53 is rejected at input."""
    big = 2**53
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53"):
        graph_record(
            grant=grant_with(cost_usd=Limit(bound=FIN, value=big + 10)),
            edges=((ROOT, "a", alloc(cost_usd=big + 3)),),
            consumption={ROOT: spent(cost_usd=0), "a": spent(cost_usd=big + 4)},
            total=Consumption(cost_usd=big + 4, elapsed_s=100.0),
        )


def test_total_mismatch_keeps_a_node_excess_unverifiable() -> None:
    """Wave 2 item 4 (CX2-4, declined): contradictory telemetry stays UNVERIFIABLE."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=1)),
        edges=((ROOT, "a", alloc(tokens=1)),),
        consumption={ROOT: spent(tokens=0), "a": spent(tokens=2)},
        total=Consumption(tokens=1, elapsed_s=100.0),
    )
    assert any(i.node is None and "run total tokens" in i.message for i in graph_issues(rec))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not any(e.dimension == "tokens" for e in cert.excesses)
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"


def test_node_issue_makes_the_run_total_unusable_at_the_boundary() -> None:
    """Wave 2 item 5 (RR-2): a flagged node's dim voids the total; its value adds nothing."""
    rec = _cx2()
    issue = IngestionIssue(
        source="s",
        message="a's cost is corrupt",
        key=rec.key,
        dimensions=frozenset({"cost_usd"}),
        node="a",
    )
    cert = certify_run(rec, issues=[issue])
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not any(e.dimension == "cost_usd" for e in cert.excesses)


def test_node_issue_leaves_a_proving_node_sum_floor() -> None:
    """With the total voided, the unflagged nodes' sum still proves, as a floor."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=100)),
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc(tokens=None)), (ROOT, "b", alloc(tokens=50))),
        consumption={ROOT: spent(tokens=0), "a": spent(tokens=500), "b": spent(tokens=10)},
        total=Consumption(tokens=510, elapsed_s=100.0),
    )
    issue = IngestionIssue(
        source="s",
        message="b's tokens corrupt",
        key=rec.key,
        dimensions=frozenset({"tokens"}),
        node="b",
    )
    cert = certify_run(rec, issues=[issue])
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "tokens"]
    assert (ex.node, ex.used, ex.floor) == (ROOT, 500, True)


def test_missing_count_allocation_does_not_hide_a_run_level_excess() -> None:
    """Wave 2 item 6 (RR-4): run-boundary evidence does not depend on edges."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=100)),
        edges=((ROOT, "a", alloc(tokens=None)),),
        consumption={ROOT: spent(), "a": spent(tokens=500)},
        total=Consumption(tokens=500, elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "tokens"]
    assert (ex.node, ex.used, ex.out_flow, ex.limit, ex.floor) == (ROOT, 500, 0, 100, False)


# ---------------------------------------------------------------- fix wave 2 (item 8)


def _report(rec: Any) -> Any:
    return certify_runs(
        IngestionResult(records=(rec,), issues=(), source_counts={}, adapters={}),
        CertificationConfig(attempt="last", missing="exclude"),
    )


def test_run_boundary_excess_is_marked_as_run_scope() -> None:
    """Wave 2 item 8 (RR-3): the boundary excess is a run total, not the root's own."""
    [ex] = [e for e in certify_run(_cx2()).excesses if e.dimension == "cost_usd"]
    assert ex.scope == "run"
    node = graph_record(consumption={ROOT: spent(), "a": spent(tokens=150)})
    assert [e.scope for e in certify_run(node).excesses] == ["node"]


def test_node_scope_is_absent_from_the_canonical_form() -> None:
    """A node excess canonicalises as before (the golden corpus pins it); a run one says so."""
    from agent_contracts.certification.canonical import canonical

    node = graph_record(consumption={ROOT: spent(), "a": spent(tokens=150)})
    [nx] = certify_run(node).excesses
    assert "scope" not in canonical(nx)  # type: ignore[operator]
    [rx] = [e for e in certify_run(_cx2()).excesses if e.dimension == "cost_usd"]
    assert canonical(rx)["scope"] == "run"  # type: ignore[index]


def test_run_boundary_excess_renders_as_the_run_total() -> None:
    rec = _cx2(total_cost=None, root_cost=None)
    text = to_markdown(_report(rec))
    assert "run total cost\\_usd exceeds the root grant" in text
    assert "by at least 2e\\-09" in text
    assert "recorded cost\\_usd at node root exceeds" not in text
    # Root-local cost is still not recorded, and R5 still says so.
    assert "cost\\_usd at node root cannot be certified: not recorded" in text
    payload = json.loads(to_json(_report(rec)))
    [finding] = [
        f
        for c in payload["certificates"]
        for f in c["findings"]
        if f["check"] == "R1" and f["dimension"] == "cost_usd"
    ]
    assert finding["excess"]["scope"] == "run"
    exact = to_markdown(_report(_cx2()))
    assert "run total cost\\_usd exceeds the root grant as derived by test@1 by 2e\\-09" in exact


# ---------------------------------------------------------------- fix wave 3 (items 1-6)

BIG = 2**53


@pytest.mark.parametrize(
    ("grant", "edge", "root_spend", "child_spend"),
    [
        (BIG + 3, BIG + 3, 1.0, BIG + 3),  # CX3-1 graph variant
        (BIG + 2, BIG + 2, 0.5, BIG + 2),
        (BIG + 2, None, 0.5, BIG + 2),  # wave 3: run-boundary sum past 2**53
        (10 * BIG, BIG + 3, 0, BIG + 4),  # RR4 fan-in
    ],
)
def test_wave_3_4_cost_graph_scenarios_are_rejected(
    grant: int, edge: int | None, root_spend: float, child_spend: int
) -> None:
    """Fix wave 5: every 2**53 mixed-cost graph scenario is rejected at input."""
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53"):
        graph_record(
            grant=grant_with(cost_usd=Limit(bound=FIN, value=grant)),
            edges=((ROOT, "a", alloc(cost_usd=edge)),),
            consumption={ROOT: spent(cost_usd=root_spend), "a": spent(cost_usd=child_spend)},
            total=Consumption(elapsed_s=100.0),
        )


def test_rr4_fan_out_scenario_is_rejected() -> None:
    """RR4 fan-out: an int grant 2**53+2 split into 2**53+1 and 2.0."""
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53"):
        graph_record(
            nodes=("a", "b"),
            grant=grant_with(cost_usd=Limit(bound=FIN, value=BIG + 2)),
            edges=((ROOT, "a", alloc(cost_usd=BIG + 1)), (ROOT, "b", alloc(cost_usd=2.0))),
            consumption={ROOT: spent(cost_usd=0), "a": spent(cost_usd=0), "b": spent(cost_usd=0.0)},
            total=Consumption(cost_usd=0, elapsed_s=100.0),
        )


@pytest.mark.parametrize("where", ["edge", "node_limits"])
def test_graph_cost_entries_require_representable_values(where: str) -> None:
    """Fix wave 5 entry points: GraphSpec edge allocations and node_limits."""

    def build(value: int) -> object:
        edge = value if where == "edge" else 1
        limits = {"a": {"cost_usd": value}} if where == "node_limits" else {}
        return graph_record(
            grant=grant_with(cost_usd=Limit(bound=FIN, value=BIG)),
            edges=((ROOT, "a", alloc(cost_usd=edge)),),
            consumption={ROOT: spent(cost_usd=0), "a": spent(cost_usd=0)},
            node_limits=limits,
            total=Consumption(elapsed_s=100.0),
        )

    build(BIG)
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53") as info:
        build(BIG + 1)
    assert str(BIG + 1) not in str(info.value)


def test_run_boundary_survives_a_malformed_graph() -> None:
    """Wave 3 item 4a (CX3-4): an invalid 11-token edge under a 10-token grant."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=10)),
        edges=((ROOT, "a", alloc(tokens=11)),),
        consumption={ROOT: spent(tokens=0), "a": spent(tokens=12)},
        total=Consumption(tokens=12, elapsed_s=100.0),
    )
    assert any("malformed" in i.message for i in graph_issues(rec))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "tokens"]
    assert (ex.node, ex.scope, ex.used, ex.floor) == (ROOT, "run", 12, False)


def test_absent_node_entry_does_not_disqualify_the_run_total() -> None:
    """Wave 3 item 4b (CX3-4): missing telemetry is not contradictory telemetry."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=10)),
        edges=((ROOT, "a", alloc(tokens=10)),),
        consumption={ROOT: spent(tokens=0)},
        total=Consumption(tokens=12, elapsed_s=100.0),
    )
    assert any("no consumption entry" in i.message for i in graph_issues(rec))
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.dimension == "tokens"]
    assert (ex.node, ex.scope, ex.used, ex.floor) == (ROOT, "run", 12, False)


def test_contradictory_total_still_disqualifies_the_boundary() -> None:
    """A total below the node sum is still contradictory (wave 2 item 4, declined)."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=10)),
        edges=((ROOT, "a", alloc(tokens=10)),),
        consumption={ROOT: spent(tokens=0), "a": spent(tokens=12)},
        total=Consumption(tokens=5, elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not any(e.dimension == "tokens" for e in cert.excesses)


def test_floor_never_proves_against_a_disputed_inbound_cap() -> None:
    """Wave 3 item 5 (CX3-5): edge says 1, node_limits says 2, the child's floor is 2."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=10)),
        edges=((ROOT, "a", alloc(tokens=1)),),
        consumption={
            ROOT: spent(tokens=0),
            "a": spent(
                tokens=2, lower_bound=frozenset({"tokens"}), per_tool_coverage=Coverage.PARTIAL
            ),
        },
        node_limits={"a": {"tokens": 2}},
        total=Consumption(elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not any(e.dimension == "tokens" for e in cert.excesses)
    assert cert.unverifiable[("a", "tokens")] == "ingestion issue"


def test_disputed_root_cap_disqualifies_the_run_boundary() -> None:
    """RR2 minor 1: a root node_limits disagreement disputes the boundary cap itself."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=100)),
        edges=((ROOT, "a", alloc(tokens=50)),),
        consumption={ROOT: spent(tokens=250), "a": spent(tokens=50)},
        node_limits={ROOT: {"tokens": 500}},
        total=Consumption(tokens=300, elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not any(e.dimension == "tokens" for e in cert.excesses)
    assert cert.unverifiable[(ROOT, "tokens")] == "ingestion issue"


# ---------------------------------------------------------------- fix wave 4


def test_root_dispute_holds_on_a_malformed_graph() -> None:
    """Wave 4 items 2/5 (CX4-R1, RR3-N2): grant 10, root node_limit 20, edge 11."""
    rec = graph_record(
        grant=grant_with(tokens=Limit(bound=FIN, value=10)),
        edges=((ROOT, "a", alloc(tokens=11)),),
        consumption={ROOT: spent(tokens=0), "a": spent(tokens=12)},
        node_limits={ROOT: {"tokens": 20}},
        total=Consumption(tokens=12, elapsed_s=100.0),
    )
    messages = [i.message for i in graph_issues(rec)]
    assert any("malformed" in m for m in messages)
    assert any("node 'root' limit tokens 20 disagrees" in m for m in messages)
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not cert.excesses


def test_total_mismatch_is_exact_when_the_total_is_an_int() -> None:
    """Wave 4 item 6 (RR3-N3): float parts summing past 2**53 against an int total."""
    parts = {ROOT: spent(cost_usd=2.0**53), "a": spent(cost_usd=0.5), "b": spent(cost_usd=0.5)}

    def issues(total: int) -> list[str]:
        rec = graph_record(
            nodes=("a", "b"),
            grant=grant_with(cost_usd=Limit(bound=FIN, value=2.0**60)),
            edges=((ROOT, "a", alloc(cost_usd=1)), (ROOT, "b", alloc(cost_usd=1))),
            consumption=parts,
            total=Consumption(cost_usd=total, elapsed_s=100.0),
        )
        return [i.message for i in graph_issues(rec) if "does not equal" in i.message]

    [message] = issues(2**53)
    # Wave 4 item 7 (RR3-N4): the parts look equal to the total, so print them exactly.
    assert "9007199254740993" in message
    # The total that would match, 2**53 + 1, is not representable: rejected at input.
    with pytest.raises(ValueError, match=r"cost_usd.*2\*\*53"):
        issues(2**53 + 1)


def test_mismatch_message_marks_an_inexact_float_sum() -> None:
    rec = graph_record(
        grant=grant_with(cost_usd=Limit(bound=FIN, value=2.0**60)),
        edges=((ROOT, "a", alloc(cost_usd=1)),),
        consumption={ROOT: spent(cost_usd=2.0**53), "a": spent(cost_usd=0.5)},
        total=Consumption(cost_usd=2**53, elapsed_s=100.0),
    )
    [message] = [i.message for i in graph_issues(rec) if "does not equal" in i.message]
    assert "(exact sum differs)" in message


def test_run_boundary_display_is_a_float_when_a_float_took_part() -> None:
    """Wave 4 item 8 (RR3-N5): 1.5 + 1.5 is shown as 3.0, an int sum as an int."""

    def run_excess(root_spend: object, a_spend: object) -> Excess:
        rec = graph_record(
            grant=grant_with(cost_usd=Limit(bound=FIN, value=2)),
            edges=((ROOT, "a", alloc(cost_usd=None)),),
            consumption={ROOT: spent(cost_usd=root_spend), "a": spent(cost_usd=a_spend)},
            total=Consumption(elapsed_s=100.0),
        )
        [ex] = [e for e in certify_run(rec).excesses if e.scope == "run"]
        return ex

    floats = run_excess(1.5, 1.5)
    assert floats.used == 3.0 and type(floats.used) is float
    assert floats.excess == 1.0 and type(floats.excess) is float
    ints = run_excess(1, 2)
    assert ints.used == 3 and type(ints.used) is int


def test_run_boundary_float_sum_is_exact() -> None:
    """Three floats whose float sum rounds down to the grant, exactly over it."""
    rec = graph_record(
        nodes=("a", "b"),
        grant=grant_with(cost_usd=Limit(bound=FIN, value=2.0**53)),
        edges=((ROOT, "a", alloc(cost_usd=None)), (ROOT, "b", alloc(cost_usd=None))),
        consumption={
            ROOT: spent(cost_usd=2.0**53),
            "a": spent(cost_usd=0.5),
            "b": spent(cost_usd=0.5),
        },
        total=Consumption(elapsed_s=100.0),
    )
    cert = certify_run(rec)
    assert cert.verdict is Verdict.VIOLATED
    [ex] = [e for e in cert.excesses if e.scope == "run"]
    assert ex.excess == 1.0


# ---------------------------------------------------------------- fix wave 7
# The binary64 rule validates inputs only: a record the loader accepts never
# makes certification raise, whatever its representable values sum to.

_B = 2**53
_FIN = Bound.FINITE


def _verdict(rec: Any) -> tuple[str, list[tuple[str, str, Any, Any]]]:
    cert = certify_run(rec)
    return (
        cert.verdict.value,
        [(e.node, e.dimension, e.used, e.excess) for e in cert.excesses],
    )


def test_root_spend_plus_out_flow_past_2_53_is_violated_by_one() -> None:
    """rr5 probe_x3_any: grant int 2**53, root consumes int 2**53, edge root->a int 1."""
    rec = graph_record(
        nodes=("a",),
        grant=grant_with(cost_usd=Limit(bound=_FIN, value=_B)),
        edges=((ROOT, "a", alloc(cost_usd=1)),),
        consumption={ROOT: spent(cost_usd=_B), "a": spent(cost_usd=0)},
        total=Consumption(cost_usd=_B, elapsed_s=100.0),
    )
    assert _verdict(rec) == ("violated", [(ROOT, "cost_usd", _B, 1)])


def test_int_edges_summing_to_a_float_grant_certify() -> None:
    """rr5 probe_x3_any X1: a float grant of 2**54 split into two int edges of 2**53."""
    rec = graph_record(
        nodes=("a", "b"),
        grant=grant_with(cost_usd=Limit(bound=_FIN, value=2.0**54)),
        edges=((ROOT, "a", alloc(cost_usd=_B)), (ROOT, "b", alloc(cost_usd=_B))),
        consumption={ROOT: spent(), "a": spent(cost_usd=1.0), "b": spent(cost_usd=1.0)},
        total=Consumption(cost_usd=2.0, elapsed_s=100.0),
    )
    assert _verdict(rec) == ("certified", [])


_GRANTS = (_B, 2.0**53, 2.0**54, 1.0)
_SPENDS = (0, 1, _B - 1, _B, 2.0, 2.0**53)
_EDGE_SETS: tuple[tuple[tuple[str, str, Any], ...], ...] = (
    ((ROOT, "a", 1),),
    ((ROOT, "a", _B),),
    ((ROOT, "a", _B), (ROOT, "b", _B)),
    ((ROOT, "a", _B), (ROOT, "b", 1)),
    ((ROOT, "a", 2.0**53), ("a", "b", _B - 1), ("a", "b2", 2.0)),
    ((ROOT, "a", _B), (ROOT, "b", _B), ("a", "c", _B), ("b", "c", _B)),
)


def _edge_record(grant: Any, edges: Any, root: Any, leaf: Any, floor: bool) -> Any:
    nodes = tuple(sorted({t for _, t, _ in edges}))
    leaf_node = nodes[-1]
    lower = frozenset({"cost_usd"}) if floor else frozenset()
    consumption = {
        ROOT: spent(cost_usd=root),
        **{n: spent() for n in nodes},
        leaf_node: spent(
            cost_usd=leaf,
            lower_bound=lower,
            per_tool_coverage="partial" if floor else Coverage.EXHAUSTIVE,
        ),
    }
    return graph_record(
        nodes=nodes,
        grant=grant_with(cost_usd=Limit(bound=_FIN, value=grant)),
        edges=tuple(
            (s, t, alloc(tokens=10, cost_usd=c, tool_invocations=1, iterations=1))
            for s, t, c in edges
        ),
        consumption=consumption,
        run_id=f"run-{grant!r}-{len(edges)}-{root!r}-{leaf!r}-{floor}",
        task_id=f"t-{grant!r}-{edges!r}-{root!r}-{leaf!r}-{floor}",
    )


def test_certify_runs_never_raises_on_a_loadable_edge_record(tmp_path: Path) -> None:
    """Property over 2**53 edge records: write, load, certify; nothing raises."""
    import itertools

    records = []
    for grant, edges, root, leaf, floor in itertools.product(
        _GRANTS, _EDGE_SETS, _SPENDS, _SPENDS, (False, True)
    ):
        try:
            records.append(_edge_record(grant, edges, root, leaf, floor))
        except ValueError:
            continue  # not a loadable record: the loader would refuse it too
    assert len(records) > 1000
    path = tmp_path / "edges.jsonl"
    write_records(path, records, adapter="test@1", adapter_version="1")
    data = load_records(path)
    assert len(data.records) == len(records)
    report = certify_runs(data, CertificationConfig(attempt="last", missing="exclude"))
    assert len(report.certificates) == len(records)
    for rec in data.records:
        certify_run(rec)  # and one at a time


# ---------------------------------------------------------------- fix wave 8
# Values near the largest finite double: an exact (Fraction) decision never goes
# through float(), and an infinite flow never reaches math.ceil.

_MAX = 1.7976931348623157e308


@pytest.mark.parametrize(
    ("root", "total", "expected"),
    [
        (1, Consumption(cost_usd=2.0, elapsed_s=1.0), ("unverifiable", [])),
        (1, None, ("violated", [(ROOT, 0.8), ("a", _MAX), ("b", _MAX)])),
        (0.0, Consumption(cost_usd=2.0, elapsed_s=1.0), ("unverifiable", [])),
    ],
    ids=["total-int-parts", "no-total", "total-float-parts"],
)
def test_parts_near_float_max_decide_as_at_418714d(
    root: Any, total: Consumption | None, expected: tuple[str, list[tuple[str, Any]]]
) -> None:
    """rr6 min2: two node spends of the largest double, a root spend, a run total."""
    rec = graph_record(
        nodes=("a", "b"),
        edges=((ROOT, "a", alloc()), (ROOT, "b", alloc())),
        consumption={
            ROOT: spent(cost_usd=root),
            "a": spent(cost_usd=_MAX),
            "b": spent(cost_usd=_MAX),
        },
        **({} if total is None else {"total": total}),
    )
    cert = certify_run(rec)
    assert (cert.verdict.value, [(e.node, e.excess) for e in cert.excesses]) == expected


def test_edges_overflowing_to_inf_give_a_verdict() -> None:
    """rr6 min3: two edges of 1e308 from a grant of the largest double."""
    rec = graph_record(
        nodes=("a", "b"),
        grant=grant_with(cost_usd=Limit(bound=Bound.FINITE, value=_MAX)),
        edges=((ROOT, "a", alloc(cost_usd=1e308)), (ROOT, "b", alloc(cost_usd=1e308))),
    )
    cert = certify_run(rec)
    assert cert.verdict is not Verdict.CERTIFIED

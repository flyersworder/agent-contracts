"""The generic JSONL record format: write, load, and strict decoding."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from agent_contracts.certification import (
    Bound,
    CertificationConfig,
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
    RunRecord,
    Stop,
    StopStatus,
    Verdict,
    certify_runs,
    records_digest,
)
from agent_contracts.certification.records_io import (
    RECORD_FORMAT,
    RECORD_FORMAT_VERSION,
    issue_from_dict,
    issue_to_dict,
    load_records,
    record_from_dict,
    record_to_dict,
    write_records,
)
from tests.certification.conftest import make_grant, make_record

if TYPE_CHECKING:
    from pathlib import Path

CFG = CertificationConfig(attempt="last", missing="as_failure")


def _result(records, issues=()) -> IngestionResult:
    return IngestionResult(
        records=tuple(records), issues=tuple(issues), source_counts={}, adapters={}
    )


def _write(tmp_path: Path, records, issues=(), **kw) -> Path:
    path = tmp_path / "r.jsonl"
    write_records(path, records, adapter="test@1", adapter_version="1.0", issues=issues, **kw)
    return path


def _lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines()]


def _rewrite(path: Path, lines: list[dict]) -> None:
    path.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in lines))


def _fixture_records():
    clean = make_record(task_id="t1", run_id="r1")
    floor = make_record(
        task_id="t2",
        run_id="r2",
        consumption=Consumption(
            tokens=5000,
            cost_usd=0.1,
            tool_invocations=5,
            iterations=2,
            elapsed_s=10.0,
            lower_bound=frozenset({"tokens"}),
        ),
        stops=(Stop(dimension="tokens", phase="agent", source_event="evt"),),
    )
    suspect = make_record(task_id="t3", run_id="r3")
    rich = make_record(
        task_id="t4",
        run_id="r4",
        consumption=Consumption(
            tokens=10,
            tool_invocations=3,
            iterations=1,
            elapsed_s=1e-9,
            cost_usd=0.1,
            per_tool={"bash": 2},
            per_tool_coverage=Coverage.PARTIAL,
            derived={
                "cost_usd": DerivedEvidence(
                    method="m", calibration="c", population="p", evidence="e", checked=True
                )
            },
        ),
        provenance={"model": "x"},
        standard_grant=make_grant(tokens=500),
        score=None,
    )
    issue = IngestionIssue(
        source="x:3",
        message="bad cost",
        key=suspect.key,
        dimensions=frozenset({"cost_usd"}),
        node="root",
    )
    return [clean, floor, suspect, rich], [issue]


def test_roundtrip_digest(tmp_path: Path) -> None:
    records, issues = _fixture_records()
    path = _write(tmp_path, records, issues, recommended_time_tolerance_s=2.5, notes=["n1"])
    loaded = load_records(path)
    assert records_digest(loaded.records) == records_digest(records)
    assert loaded.issues == tuple(issues)
    assert loaded.adapters == {"test@1": "1.0"}
    assert loaded.recommended_time_tolerance_s == 2.5
    assert loaded.notes == ("n1",)
    assert dict(loaded.source_counts) == {"lines": 5, "records": 4, "issues": 1, "unparsed": 0}
    before = certify_runs(_result(records, issues), CFG)
    after = certify_runs(loaded, CFG)
    assert [c.verdict for c in before.certificates] == [c.verdict for c in after.certificates]
    verdicts = {c.record.task_id: c.verdict for c in after.certificates}
    assert verdicts["t2"] is Verdict.VIOLATED  # floor excess
    assert verdicts["t3"] is not Verdict.CERTIFIED  # made unverifiable by its issue
    assert verdicts["t1"] is Verdict.CERTIFIED


def test_float_repr_exact(tmp_path: Path) -> None:
    g = make_grant()
    limits = dict(g.limits)
    limits["time_s"] = Limit(bound=Bound.FINITE, value=0.1 + 0.2)
    grant = type(g)(limits=limits, derivation=g.derivation)
    rec = make_record(
        grant=grant,
        consumption=Consumption(
            tokens=1, cost_usd=0.1, tool_invocations=0, iterations=1, elapsed_s=1e-9
        ),
    )
    (back,) = load_records(_write(tmp_path, [rec])).records
    assert back.consumption.cost_usd == 0.1
    assert back.consumption.elapsed_s == 1e-9
    assert back.grant.limits["time_s"].value == 0.1 + 0.2
    assert isinstance(back.grant.limits["tokens"].value, int)
    assert records_digest([back]) == records_digest([rec])


@pytest.mark.parametrize("mutate", ["none", "format", "version"])
def test_header_required(tmp_path: Path, mutate: str) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    if mutate == "none":
        lines = lines[1:]
    elif mutate == "format":
        lines[0]["format"] = "other"
    else:
        lines[0]["version"] = "2"
    _rewrite(path, lines)
    with pytest.raises(IngestionError):
        load_records(path)


def test_empty_file_is_fatal(tmp_path: Path) -> None:
    path = tmp_path / "e.jsonl"
    path.write_text("")
    with pytest.raises(IngestionError):
        load_records(path)


def test_truncated_last_line(tmp_path: Path) -> None:
    records = [make_record(task_id="t1"), make_record(task_id="t2")]
    path = _write(tmp_path, records)
    text = path.read_text()
    path.write_text(text[: text.rindex('"source"')])  # cut mid-record, no newline
    loaded = load_records(path)
    assert len(loaded.records) == 1
    (issue,) = loaded.issues
    assert issue.key is None
    assert issue.source == f"{path}:3"
    assert "source" not in issue.message and "fixture" not in issue.message
    assert dict(loaded.source_counts)["unparsed"] == 1
    assert certify_runs(loaded, CFG).coverage_complete is False


def test_nan_literal_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    text = path.read_text().replace('"score": "1.0"', '"score": NaN')
    assert "NaN" in text
    path.write_text(text)
    with pytest.raises(IngestionError, match=r":2"):
        load_records(path)


def test_infinity_string_is_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[1]["record"]["score"] = "inf"
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2"):
        load_records(path)


def test_unknown_field_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record(), make_record(task_id="t2")])
    lines = _lines(path)
    lines[2]["record"]["consumption"]["surprise"] = 1
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":3.*surprise"):
        load_records(path)


def test_missing_field_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    del lines[1]["record"]["source"]
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2.*source"):
        load_records(path)


def test_optional_fields_may_be_omitted(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    for k in ("attempt", "stops", "provenance", "standard_grant", "graph"):
        del lines[1]["record"][k]
    _rewrite(path, lines)
    assert load_records(path).records[0].attempt == 1


@pytest.mark.parametrize("bad", [-1, True, 1.5, "7"])
def test_negative_count_fatal(tmp_path: Path, bad: object) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[1]["record"]["consumption"]["tokens"] = bad
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2.*tokens"):
        load_records(path)


def test_negative_float_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[1]["record"]["consumption"]["cost_usd"] = "-0.5"
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2"):
        load_records(path)


def test_adapter_mismatch_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[0]["adapter"] = "other@1"
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2.*adapter"):
        load_records(path)


def test_writer_rejects_adapter_mismatch(tmp_path: Path) -> None:
    with pytest.raises(IngestionError, match="adapter"):
        write_records(tmp_path / "x.jsonl", [make_record()], adapter="zzz", adapter_version="1")


def test_unknown_kind_and_non_object_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines.append({"kind": "mystery"})
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":3"):
        load_records(path)
    with path.open("a") as f:
        f.write("[1]\n")
    with pytest.raises(IngestionError):
        load_records(path)


def test_malformed_graph_rejected() -> None:
    data = record_to_dict(make_record())
    data["graph"] = {"nodes": []}
    with pytest.raises(IngestionError, match=r"record\.graph.*missing field 'edges'"):
        record_from_dict(data)


def test_dict_roundtrip_and_constants() -> None:
    rec = _fixture_records()[0][3]
    assert record_from_dict(record_to_dict(rec)) == rec
    rich = _inputs_record()
    assert record_from_dict(record_to_dict(rich)) == rich
    issue = _fixture_records()[1][0]
    assert issue_from_dict(issue_to_dict(issue)) == issue
    bare = IngestionIssue(source="s", message="m")
    assert issue_from_dict(issue_to_dict(bare)) == bare
    assert RECORD_FORMAT == "agent-contracts/run-records"
    assert RECORD_FORMAT_VERSION == "1"
    assert issue.key == RecordKey("cmp", "a", "t3", "0", 1)
    assert StopStatus.OBSERVED.value == "observed"


HAND_WRITTEN = """\
{"kind": "header", "format": "agent-contracts/run-records", "version": "1", "adapter": "myharness@1", "adapter_version": "0.3", "recommended_time_tolerance_s": 0, "notes": ["hand written"]}
{"kind": "record", "record": {"run_id": "run-1", "comparison": "cmp", "arm": "a", "task_id": "t1", "repeat": "0", "source": "myharness:run-1", "score": 1.0, "stop_status": "observed", "grant": {"derivation": {"adapter": "myharness@1", "formula": "limits as configured"}, "limits": {"tokens": {"bound": "finite", "value": 1000}, "cost_usd": {"bound": "finite", "value": 1.0}, "tool_invocations": {"bound": "unbounded"}, "iterations": {"bound": "finite", "value": 10}, "time_s": {"bound": "finite", "value": 600.0}}}, "consumption": {"tokens": 500, "cost_usd": 0.25, "tool_invocations": 7, "iterations": 3, "elapsed_s": 90.5}}}
{"kind": "issue", "issue": {"source": "myharness:run-1", "message": "tool log missing for step 4", "key": {"comparison": "cmp", "arm": "a", "task_id": "t1", "repeat": "0", "attempt": 1}, "dimensions": ["tool_invocations"]}}
"""


def test_hand_written_minimal(tmp_path: Path) -> None:
    path = tmp_path / "hand.jsonl"
    path.write_text(HAND_WRITTEN)
    loaded = load_records(path)
    assert len(loaded.records) == 1 and len(loaded.issues) == 1
    assert loaded.adapters == {"myharness@1": "0.3"}
    assert loaded.records[0].consumption.cost_usd == 0.25
    assert loaded.issues[0].key == loaded.records[0].key
    report = certify_runs(loaded, CFG)
    (cert,) = report.certificates
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert dict(cert.unverifiable) == {("root", "tool_invocations"): "ingestion issue"}
    assert {c[1] for c in cert.checked} == {"tokens", "cost_usd", "iterations", "time_s"}
    assert [f.check for f in cert.findings] == ["R5"]
    assert cert.issues == loaded.issues
    assert report.coverage_complete is True


def _with_inputs(grant: Grant, **inputs: object) -> Grant:
    d = grant.derivation
    return Grant(
        limits=grant.limits,
        derivation=Derivation(adapter=d.adapter, formula=d.formula, inputs=inputs),
    )


def _inputs_record():
    applied = _with_inputs(
        make_grant(time_s=600), f=9.0, i=9, s="9.0", z=-0.0, nest={"a": [1.5, (2.0,)]}
    )
    standard = _with_inputs(make_grant(time_s=60), f=1.0, i=1, s="1.0", z=0.0)
    return make_record(grant=applied, standard_grant=standard)


def _r7(record) -> str:
    report = certify_runs(_result([record]), CFG)
    (finding,) = [f for f in report.certificates[0].findings if f.check == "R7"]
    return finding.evidence


def test_derivation_inputs_keep_json_types(tmp_path: Path) -> None:
    rec = _inputs_record()
    loaded = load_records(_write(tmp_path, [rec]))
    assert loaded.records == (rec,)
    got = loaded.records[0].grant.derivation.inputs
    assert isinstance(got["f"], float) and isinstance(got["i"], int)
    assert got["s"] == "9.0" and str(got["z"]) == "-0.0"
    assert _r7(loaded.records[0]) == _r7(rec)
    assert records_digest(loaded.records) == records_digest([rec])


def test_int_one_vs_float_one_survives(tmp_path: Path) -> None:
    applied = _with_inputs(make_grant(time_s=600), timeout_multiplier=1)
    standard = _with_inputs(make_grant(time_s=60), timeout_multiplier=1.0)
    rec = make_record(grant=applied, standard_grant=standard)
    (back,) = load_records(_write(tmp_path, [rec])).records
    assert back == rec
    assert _r7(back) == _r7(rec)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), {1, 2}, StopStatus.OBSERVED])
def test_unencodable_inputs_raise(bad: object) -> None:
    rec = make_record(grant=_with_inputs(make_grant(), x=bad))
    with pytest.raises(TypeError):
        record_to_dict(rec)


def test_inputs_infinity_fatal_on_load(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record(grant=_with_inputs(make_grant(), x=1.5))])
    text = path.read_text().replace('"x": 1.5', '"x": 1e400')
    assert "1e400" in text
    path.write_text(text)
    with pytest.raises(IngestionError, match=r":2.*x"):
        load_records(path)


def test_duplicate_key_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    text = path.read_text().replace('"arm": "a"', '"arm": "a", "arm": "b"')
    path.write_text(text)
    with pytest.raises(IngestionError, match=r":2.*arm"):
        load_records(path)


@pytest.mark.parametrize("s", ["1_0", " 1.0 ", "1", "0.10", "1e3"])
def test_non_repr_float_string_fatal(tmp_path: Path, s: str) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[1]["record"]["consumption"]["cost_usd"] = s
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2.*cost_usd"):
        load_records(path)


def test_attempt_null_fatal(tmp_path: Path) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[1]["record"]["attempt"] = None
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":2.*attempt"):
        load_records(path)


@pytest.mark.parametrize("bad", ["-1.0", "inf", "nan", -1, "x"])
def test_header_tolerance_validated(tmp_path: Path, bad: object) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[0]["recommended_time_tolerance_s"] = bad
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match=r":1.*tolerance"):
        load_records(path)


def test_issue_naming_no_record_fatal(tmp_path: Path) -> None:
    ghost = IngestionIssue(source="s", message="m", key=RecordKey("cmp", "a", "nope", "0", 1))
    path = _write(tmp_path, [make_record()], [ghost])
    with pytest.raises(IngestionError, match=r":3"):
        load_records(path)


def test_issue_dimensions_validated() -> None:
    good = issue_to_dict(IngestionIssue(source="s", message="m"))
    good["dimensions"] = ["tokens", "tool:bash"]
    assert issue_from_dict(good).dimensions == frozenset({"tokens", "tool:bash"})
    for bad in ("bogus", "tool:", ""):
        good["dimensions"] = [bad]
        with pytest.raises(IngestionError, match="dimensions"):
            issue_from_dict(good)


# ---------------------------------------------------------------- fix wave item 9


def _every_fixture_record() -> list[RunRecord]:
    """Every record the certification fixtures build (no adapter is imported here)."""
    from tests.certification import test_graph, test_render

    out: list[RunRecord] = list(_fixture_records()[0])
    out.append(_inputs_record())
    out.append(make_record())
    out.append(test_graph.graph_record())
    out.append(
        test_graph.graph_record(
            nodes=("a", "b"),
            edges=(
                ("root", "a", test_graph.alloc()),
                ("a", "b", test_graph.alloc(tokens=10, **{"tool:w": 1})),
            ),
            node_limits={"a": {"tokens": 100}},
            history=("release",),
        )
    )
    out.extend(test_render.two_arm().records)
    out.append(test_render.violating())
    return out


def test_every_fixture_record_round_trips(tmp_path: Path) -> None:
    """Property-style: anything the model accepts, the writer and loader carry back equal."""
    records = _every_fixture_record()
    assert len(records) >= 5
    for i, rec in enumerate(records):
        path = tmp_path / f"r{i}.jsonl"
        write_records(path, [rec], adapter=rec.grant.derivation.adapter, adapter_version="1")
        (back,) = load_records(path).records
        assert back == rec


# ---------------------------------------------------------------- fix wave 5
# Cost and time values must be exactly representable as binary64.


@pytest.mark.parametrize(
    ("section", "field"),
    [
        ("consumption", "cost_usd"),
        ("consumption", "elapsed_s"),
        ("limits", "cost_usd"),
        ("limits", "time_s"),
    ],
)
def test_loader_requires_representable_cost_and_time(
    tmp_path: Path, section: str, field: str
) -> None:
    def load_with(value: int) -> object:
        path = _write(tmp_path, [make_record()])
        lines = _lines(path)
        record = lines[1]["record"]
        if section == "consumption":
            record["consumption"][field] = value
        else:
            record["grant"]["limits"][field] = {"bound": "finite", "value": value}
        _rewrite(path, lines)
        return load_records(path)

    load_with(2**53)
    with pytest.raises(IngestionError, match=r":2.*" + field + r".*2\*\*53") as info:
        load_with(2**53 + 1)
    assert str(2**53 + 1) not in str(info.value)


# ---------------------------------------------------------------- fix wave 7
# recommended_time_tolerance_s: checked when written and when read; never
# silently rounded, never negative, never a raw OverflowError.


@pytest.mark.parametrize(
    "value",
    [2**53 + 1, 10**400, -1, -(10**400), float("nan"), "1"],
    ids=["2**53+1", "10**400", "-1", "-10**400", "nan", "str"],
)
def test_write_records_validates_the_tolerance(tmp_path: Path, value: object) -> None:
    with pytest.raises(ValueError) as info:
        write_records(
            tmp_path / "x.jsonl",
            [make_record()],
            adapter="test@1",
            adapter_version="1",
            recommended_time_tolerance_s=value,  # type: ignore[arg-type]
        )
    assert "recommended_time_tolerance_s" in str(info.value)
    assert not (tmp_path / "x.jsonl").exists()


def test_write_records_keeps_a_representable_tolerance(tmp_path: Path) -> None:
    path = tmp_path / "x.jsonl"
    write_records(
        path,
        [make_record()],
        adapter="test@1",
        adapter_version="1",
        recommended_time_tolerance_s=2**53,
    )
    assert load_records(path).recommended_time_tolerance_s == 2.0**53


@pytest.mark.parametrize("value", [2**53 + 1, 10**400, -1], ids=["2**53+1", "10**400", "-1"])
def test_loader_header_validates_the_tolerance(tmp_path: Path, value: int) -> None:
    path = _write(tmp_path, [make_record()])
    lines = _lines(path)
    lines[0]["recommended_time_tolerance_s"] = value
    _rewrite(path, lines)
    with pytest.raises(IngestionError, match="tolerance") as info:
        load_records(path)
    if abs(value) > 1:
        assert str(abs(value)) not in str(info.value)

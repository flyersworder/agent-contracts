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
    DerivedEvidence,
    IngestionError,
    IngestionIssue,
    IngestionResult,
    Limit,
    RecordKey,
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


def test_graph_not_supported_yet() -> None:
    with pytest.raises(TypeError):
        record_to_dict(make_record(graph=object()))
    data = record_to_dict(make_record())
    data["graph"] = {"nodes": []}
    with pytest.raises(IngestionError, match="graph"):
        record_from_dict(data)


def test_dict_roundtrip_and_constants() -> None:
    rec = _fixture_records()[0][3]
    assert record_from_dict(record_to_dict(rec)) == rec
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
    assert cert.verdict is not Verdict.VIOLATED
    assert report.coverage_complete is True

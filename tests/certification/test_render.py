from __future__ import annotations

import json
import re
from typing import Any

import pytest

import agent_contracts
from agent_contracts.certification import (
    CertificationConfig,
    CertificationReport,
    ComparisonReport,
    IngestionIssue,
    IngestionResult,
    Verdict,
    certify_runs,
    compare_arms,
    inputs_digest,
    issue_from_dict,
    record_from_dict,
)
from agent_contracts.certification.canonical import decode_keyed
from agent_contracts.certification.model import (
    NOTHING_DIMENSION,
    NOTHING_TO_CERTIFY,
    Bound,
    Consumption,
    Derivation,
    Grant,
    Limit,
    Stop,
)
from agent_contracts.certification.render import to_json, to_markdown
from tests.certification.conftest import make_grant, make_record

BANNED = ("overran", "violated its budget")


def cfg(**kw: Any) -> CertificationConfig:
    base: dict[str, Any] = {"attempt": "last", "missing": "as_failure"}
    base.update(kw)
    return CertificationConfig(**base)


def ing(
    *records: Any, issues: tuple[IngestionIssue, ...] = (), notes: tuple[str, ...] = ()
) -> IngestionResult:
    return IngestionResult(
        records=records,
        issues=issues,
        source_counts={"files": len(records)},
        adapters={"test": "1"},
        notes=notes,
    )


def md(report: Any) -> str:
    """Render and assert the banned wording is absent: every test goes through here."""
    text = to_markdown(report)
    for word in BANNED:
        assert word not in text.lower(), word
    return text


def grant_with(inputs: dict[str, Any], **limits: float | int) -> Grant:
    base = make_grant(**limits)
    return Grant(
        limits=base.limits,
        derivation=Derivation(adapter="test@1", formula="fixture", inputs=inputs),
    )


def violating(arm: str = "a", task: str = "t9", **kw: Any) -> Any:
    """Tokens exceed the grant; no stop recorded; a standard grant that differs (R7)."""
    return make_record(
        arm=arm,
        task_id=task,
        run_id=f"v-{arm}-{task}",
        grant=grant_with({"agent_timeout_multiplier": 9.0, "note": "x`y|z"}, tokens=100),
        standard_grant=grant_with({"agent_timeout_multiplier": 1.0}, tokens=1000),
        consumption=Consumption(
            tokens=500, cost_usd=0.5, tool_invocations=10, iterations=3, elapsed_s=100.0
        ),
        score=1.0,
        **kw,
    )


def two_arm() -> IngestionResult:
    clean = make_record(arm="a", task_id="t1")
    other = make_record(arm="b", task_id="t1", run_id="run-b", score=0.0)
    bad = violating()
    flagged = make_record(arm="b", task_id="t2", run_id="run-b2")
    issue = IngestionIssue(
        source="s:1",
        message="odd | `value`\nnext",
        key=flagged.key,
        dimensions=frozenset({"tokens"}),
    )
    loose = IngestionIssue(source="s:2", message="unreadable")
    return ing(clean, other, bad, flagged, issues=(issue, loose), notes=("adapter note",))


# ------------------------------------------------------------------ the tests


def test_clean_run_renders() -> None:
    r = make_record()
    report = certify_runs(ing(r), cfg())
    data = json.loads(to_json(report))
    text = md(report)
    assert data["schema_version"] == "1"
    assert data["library_version"] == agent_contracts.__version__
    cert = data["certificates"][0]
    assert cert["verdict"] == "certified"
    assert cert["record"]["arm"] == "a"
    assert cert["record"]["grant"]["limits"]["tokens"]["value"] == 1000
    assert data["digest"] == report.digest
    for needle in (
        "a",
        "t1",
        "test@1",
        agent_contracts.__version__,
        "tokens 1000",
        "tokens 500",
        report.digest,
    ):
        assert needle in text, needle
    assert "R3" not in text and "candidate causes" not in text.lower()


def test_json_roundtrip_and_reverify() -> None:
    data = two_arm()
    config = cfg(time_tolerance_s=2.5, reference="a")
    report = compare_arms(data, config)
    payload = json.loads(to_json(report))
    assert payload["config"]["time_tolerance_s"] == repr(2.5)
    assert payload["effective_time_tolerance_s"] == repr(2.5)
    assert payload["config"]["reference"] == "a"

    certs = payload["certificates"]
    rebuilt_config = CertificationConfig(
        time_tolerance_s=float(payload["config"]["time_tolerance_s"]),
        solved_threshold=float(payload["config"]["solved_threshold"]),
        attempt=payload["config"]["attempt"],
        missing=payload["config"]["missing"],
        reference=payload["config"]["reference"],
        provenance_fields=tuple(payload["config"]["provenance_fields"]),
    )
    assert rebuilt_config == config
    records = [record_from_dict(c["record"]) for c in certs]
    issues = [issue_from_dict(i) for c in certs for i in c["issues"]]
    issues += [issue_from_dict(i) for i in payload["ingestion"]["unattributable"]]
    originals = {r.key: r for r in data.records}
    assert {r.key: r for r in records} == originals  # records round-trip, not only the digest
    assert sorted(issues, key=repr) == sorted(data.issues, key=repr)

    rebuilt = IngestionResult(
        records=tuple(records),
        issues=tuple(issues),
        source_counts=payload["ingestion"]["source_counts"],
        adapters=payload["adapters"],
    )
    again = certify_runs(rebuilt, rebuilt_config)
    assert again.digest == payload["digest"] == inputs_digest(data.records, data.issues)
    expected = {c["record"]["run_id"]: c["verdict"] for c in certs}
    assert {c.record.run_id: c.verdict.value for c in again.certificates} == expected
    # a clean-looking run made unverifiable by an issue stays unverifiable
    assert expected["run-b2"] == Verdict.UNVERIFIABLE.value
    assert expected["v-a-t9"] == Verdict.VIOLATED.value
    assert expected["run-1"] == Verdict.CERTIFIED.value


def test_derivation_inputs_survive_as_native_json() -> None:
    report = certify_runs(ing(violating()), cfg())
    cert = json.loads(to_json(report))["certificates"][0]
    inputs = cert["record"]["grant"]["derivation"]["inputs"]
    assert inputs["agent_timeout_multiplier"] == 9.0 and isinstance(
        inputs["agent_timeout_multiplier"], float
    )


def test_tuple_keys_roundtrip() -> None:
    config = cfg(provenance_fields=("model",))
    recs = [
        make_record(arm="A", task_id="t1", provenance={"model": "m1"}),
        make_record(arm="B", task_id="t1", run_id="b", provenance={"model": "m2"}),
    ]
    report = compare_arms(ing(*recs), config)
    assert report.c6["model"].paired_mismatch_share[("A", "B")] == 1.0
    payload = json.loads(to_json(report))
    shares = decode_keyed(payload["comparison"]["c6"]["model"]["paired_mismatch_share"])
    assert shares == {("A", "B"): repr(1.0)}

    bad = make_record(
        arm="A",
        task_id="t2",
        run_id="u",
        grant=make_grant(),
        consumption=Consumption(tokens=None, cost_usd=0.5, tool_invocations=1, iterations=1),
    )
    cert = certify_runs(ing(bad), cfg()).certificates[0]
    assert ("root", "tokens") in cert.unverifiable
    cpayload = json.loads(to_json(certify_runs(ing(bad), cfg())))
    unv = decode_keyed(cpayload["certificates"][0]["unverifiable"])
    assert unv == dict(cert.unverifiable)
    assert ("root", "tokens") in unv


def test_certification_report_renders() -> None:
    report = certify_runs(two_arm(), cfg())
    assert isinstance(report, CertificationReport)
    data = json.loads(to_json(report))
    assert "comparison" not in data
    assert data["ingestion"]["coverage_complete"] is False
    assert data["ingestion"]["notes"]
    text = md(report)
    assert "`coverage_complete` = false" in text
    assert report.digest in text
    assert report.to_json() == to_json(report)
    assert report.to_markdown() == to_markdown(report)


def test_comparison_report_renders() -> None:
    report = compare_arms(two_arm(), cfg(reference="a"))
    assert isinstance(report, ComparisonReport)
    data = json.loads(to_json(report))
    assert data["comparison"]["arms"] == ["a", "b"]
    for key in ("c1", "c2", "c3", "c4", "c5", "c6", "c7", "stops_by_phase", "late_stops"):
        assert key in data["comparison"]
    text = md(report)
    for needle in ("C1", "C2", "C3", "C4", "C5", "C7"):
        assert needle in text
    assert report.to_json() == to_json(report)
    assert report.to_markdown() == to_markdown(report)


def test_markdown_content() -> None:
    config = cfg(time_tolerance_s=2.0)
    report = compare_arms(
        IngestionResult(
            records=two_arm().records,
            issues=(),
            source_counts={"files": 4},
            adapters={"test": "1"},
            recommended_time_tolerance_s=5.0,
        ),
        config,
    )
    text = md(report)
    # notes are cells: Markdown punctuation is backslash-escaped (fix wave item 11)
    assert "time\\_tolerance\\_s is 2\\.0, not the adapter's recommended 5\\.0" in text
    assert "2 s" in text or "2.0 s" in text
    assert "Comparison rules" in text and "complete cases" not in text.lower()
    assert "missing-cell policy `as_failure`" in text
    # R3: the checklist appears once, unranked, with R7 status and inputs beside the finding
    assert text.count("Candidate causes") == 1
    for cause in ("grant mis-derived", "stop failed or late", "record wrong"):
        assert cause in text
    assert "R7: fired (non-standard grant)" in text
    assert "agent_timeout_multiplier" in text and "9.0" in text
    assert "raw excess 400" in text and "beyond tolerance" in text
    assert "no stop recorded" in text


def test_no_checklist_without_a_no_stop_finding() -> None:
    late = make_record(
        grant=make_grant(tokens=100),
        consumption=Consumption(
            tokens=500, cost_usd=0.5, tool_invocations=10, iterations=3, elapsed_s=100.0
        ),
        stops=(Stop(dimension="tokens", phase="agent", source_event="evt"),),
    )
    text = md(certify_runs(ing(late), cfg()))
    assert "stopped late" in text
    assert "Candidate causes" not in text


def test_r7_status_when_no_standard_grant() -> None:
    rec = make_record(
        grant=make_grant(tokens=100),
        consumption=Consumption(
            tokens=500, cost_usd=0.5, tool_invocations=10, iterations=3, elapsed_s=100.0
        ),
    )
    text = md(certify_runs(ing(rec), cfg()))
    assert "R7: not assessable (no standard grant)" in text


def test_derived_evidence_disclosed() -> None:
    from agent_contracts.certification.model import DerivedEvidence

    ev = DerivedEvidence(
        method="chars/4", calibration="c", population="p", evidence="e", checked=True
    )
    rec = make_record(
        consumption=Consumption(
            tokens=500,
            cost_usd=0.5,
            tool_invocations=10,
            iterations=3,
            elapsed_s=1.0,
            derived={"tokens": ev},
        )
    )
    text = md(certify_runs(ing(rec), cfg()))
    assert "tokens is derived, not measured" in text
    assert "chars/4" in text


def test_nothing_to_certify_is_not_a_dimension() -> None:
    unbounded = Grant(
        limits={
            k: Limit(bound=Bound.UNBOUNDED)
            for k in ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s")
        },
        derivation=Derivation(adapter="test@1", formula="fixture"),
    )
    rec = make_record(grant=unbounded)
    report = certify_runs(ing(rec), cfg())
    cert = report.certificates[0]
    assert cert.unverifiable == {("root", NOTHING_DIMENSION): NOTHING_TO_CERTIFY}
    text = md(report)
    assert NOTHING_TO_CERTIFY in text
    assert "root / `*`" not in text and "`*`" not in text
    assert "root / *" not in text and "root: *" not in text


def test_nothing_to_certify_constant_is_shared() -> None:
    from agent_contracts.certification import checks, compare, render

    assert NOTHING_TO_CERTIFY == "nothing to certify"
    for mod in (checks, compare, render):
        assert mod.NOTHING_TO_CERTIFY is NOTHING_TO_CERTIFY
    assert not hasattr(compare, "_NOTHING")


def test_no_manifest_never_prints_coverage_complete() -> None:
    clean = certify_runs(ing(make_record()), cfg())
    assert clean.coverage_complete
    text = md(clean).lower()
    assert "coverage complete" not in text and "coverage_complete" not in text
    assert "coverage is not established" in text
    with_manifest = certify_runs(ing(make_record()), cfg(manifest=frozenset({("a", "t1", "0")})))
    text2 = md(with_manifest)
    assert "Coverage complete: yes" in text2
    assert "not established" not in text2
    dirty = certify_runs(two_arm(), cfg())
    assert "`coverage_complete` = false" in md(dirty)


def test_markdown_escapes() -> None:
    arm = "a|b`c`"
    task = "x\ny"
    rec = make_record(arm=arm, task_id=task, run_id="r|1")
    text = md(certify_runs(ing(rec), cfg()))
    rows = [ln for ln in text.splitlines() if "a\\|b" in ln]
    assert rows, text
    for row in rows:
        assert "a\\|b\\`c\\`" in row
        assert "x<br>y" in row or row.count("x") == 0
        # every unescaped pipe is a column separator: the row matches its table header
    for ln in text.splitlines():
        assert "\n" not in ln
    assert "x\ny" not in text
    table = [ln for ln in text.splitlines() if ln.startswith("|")]
    for ln in table:
        assert ln.endswith("|")
    # separators per table are consistent: unescaped pipes equal header's
    for i, ln in enumerate(table):
        if "a\\|b" in ln:
            header = next(t for t in reversed(table[:i]) if set(t) <= set("|-: "))
            unescaped = len(re.findall(r"(?<!\\)\|", ln))
            assert unescaped == header.count("|")


def test_backtick_value_cannot_break_out_of_a_code_span() -> None:
    text = md(certify_runs(ing(violating()), cfg()))
    assert '`` note = "x`y|z" ``' in text
    # no stray single-backtick span opened by the value
    for ln in text.splitlines():
        assert ln.count("```") == 0


def test_issue_messages_and_notes_are_escaped() -> None:
    text = md(compare_arms(two_arm(), cfg()))
    assert "odd \\| \\`value\\`<br>next" in text
    assert "odd | `value`" not in text


@pytest.mark.parametrize("which", ["certify", "compare"])
def test_banned_words_absent_everywhere(which: str) -> None:
    data = two_arm()
    report = certify_runs(data, cfg()) if which == "certify" else compare_arms(data, cfg())
    text = md(report)
    assert "exceeds the grant as derived" in text
    payload = to_json(report).lower()
    for word in BANNED:
        assert word not in payload


def test_code_span_escapes_pipe_only_in_a_table() -> None:
    from agent_contracts.certification.render import code

    assert code("a|b") == "`a|b`"
    assert code("a|b", in_table=True) == "`a\\|b`"
    assert code("a`b") == "`` a`b ``"


def test_cell_escapes_html_before_newlines() -> None:
    from agent_contracts.certification.render import cell

    assert cell("<br>&x") == "&lt;br&gt;&amp;x"
    assert cell("x\ny") == "x<br>y"
    text = md(certify_runs(ing(make_record(task_id="<br>")), cfg()))
    assert "&lt;br&gt;" in text and "| <br> |" not in text


def test_coverage_not_complete_when_manifest_cells_are_absent() -> None:
    manifest = frozenset({("a", "t1", "0"), ("a", "t2", "0"), ("a", "t3", "0")})
    text = md(certify_runs(ing(make_record()), cfg(manifest=manifest)))
    assert "Coverage complete" not in text
    assert "2 of 3 expected cells absent" in text


def test_table_headers_are_escaped() -> None:
    recs = [
        make_record(arm="A", provenance={"m": "m|1\nx"}),
        make_record(arm="B", run_id="b", provenance={"m": "m|1\nx"}),
    ]
    text = md(compare_arms(ing(*recs), cfg(provenance_fields=("m",))))
    assert "m\\|1<br>x" in text
    rows = [ln for ln in text.splitlines() if ln.startswith("| arm | m")]
    assert rows and all(len(re.findall(r"(?<!\\)\|", r)) == 3 for r in rows)


def test_value_comparison_rules_and_caveats_printed() -> None:
    from agent_contracts.certification.checks import fmt
    from agent_contracts.core.resource_vector import _COST_EPSILON

    text = md(compare_arms(two_arm(), cfg(reference="a", provenance_fields=("m",))))
    assert (
        "Checks: counts are compared exactly; cost with an epsilon of "
        f"{fmt(_COST_EPSILON)}; time against the limit plus the tolerance above." in text
    )
    assert "A re-scoring of recorded outcomes, not a prediction of performance if re-run." in text
    assert "Identical marginals do not establish comparability." in text


def test_recommended_tolerance_is_a_field() -> None:
    def build(rec: float, tol: float) -> Any:
        data = IngestionResult(
            records=(make_record(),),
            issues=(),
            source_counts={"f": 1},
            adapters={"test": "1"},
            recommended_time_tolerance_s=rec,
        )
        return certify_runs(data, cfg(time_tolerance_s=tol))

    differ = build(5.0, 2.0)
    assert differ.recommended_time_tolerance_s == 5.0
    assert json.loads(to_json(differ))["ingestion"]["recommended_time_tolerance_s"] == repr(5.0)
    text = md(differ)
    assert "adapter recommends 5 s" in text and "differs from the recommendation" in text
    same = md(build(2.0, 2.0))
    assert "adapter recommends 2 s" in same and "differs" not in same


def test_top_level_notes_are_certification_notes_for_both_kinds() -> None:
    data = two_arm()
    cmp_report = compare_arms(data, cfg())
    payload = json.loads(to_json(cmp_report))
    assert payload["notes"] == list(cmp_report.certification.notes)
    assert payload["comparison"]["notes"] == list(cmp_report.notes)
    assert json.loads(to_json(cmp_report.certification))["notes"] == payload["notes"]


def test_violation_line_prints_used_limit_and_tolerance() -> None:
    text = md(certify_runs(ing(violating()), cfg()))
    assert "used 500, limit 100, raw excess 400, tolerance 0, beyond tolerance 400" in text


def test_verdict_table_says_it_counts_every_attempt() -> None:
    text = md(certify_runs(ing(make_record()), cfg()))
    assert "## Verdicts by arm (every attempt, selected or not)" in text


# ---------------------------------------------------------------- fix wave item 11
# Source-controlled strings render as literal text, never as Markdown.

IMAGE = "![x](https://example.invalid/pixel)"
LINK = "[click](https://example.invalid/go)"
EMPH = "*bold* _em_ ~~gone~~ # head"


def test_markdown_payloads_render_as_literal_text() -> None:
    recs = [
        make_record(arm=IMAGE, task_id=LINK, run_id="r1", provenance={"m": EMPH}),
        make_record(arm="B", task_id=LINK, run_id="r2", provenance={"m": IMAGE}),
    ]
    text = md(compare_arms(ing(*recs), cfg(provenance_fields=("m",))))
    for raw in ("![", "](", "*bold*", "_em_", "~~gone~~"):
        assert raw not in text, raw
    assert "\\!\\[x\\]\\(https://example\\.invalid/pixel\\)" in text
    assert "\\[click\\]\\(https://example\\.invalid/go\\)" in text
    assert "\\*bold\\* \\_em\\_ \\~\\~gone\\~\\~ \\# head" in text


def test_cell_backslash_escapes_markdown_punctuation() -> None:
    from agent_contracts.certification.render import cell

    assert cell("a.b-c+d!") == "a\\.b\\-c\\+d\\!"
    assert cell("{x}[y](z)#") == "\\{x\\}\\[y\\]\\(z\\)\\#"
    assert cell("a\\b|c`d*e_f~g") == "a\\\\b\\|c\\`d\\*e\\_f\\~g"
    assert cell("<b>&") == "&lt;b&gt;&amp;"  # entities stay; < and > never reach Markdown
    assert cell("x\ny") == "x<br>y"


# ---------------------------------------------------------------- fix wave item 16


def test_json_ingestion_block_carries_manifest_totals() -> None:
    manifest = frozenset({("a", "t1", "0"), ("a", "t2", "0"), ("a", "t3", "0")})
    with_manifest = json.loads(to_json(certify_runs(ing(make_record()), cfg(manifest=manifest))))
    block = with_manifest["ingestion"]
    assert (block["manifest_supplied"], block["expected"], block["absent"]) == (True, 3, 2)
    without = json.loads(to_json(certify_runs(ing(make_record()), cfg())))["ingestion"]
    assert (without["manifest_supplied"], without["expected"], without["absent"]) == (
        False,
        None,
        None,
    )

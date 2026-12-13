"""The record-format doc's example loads and certifies as the loader test pins."""

from __future__ import annotations

import re
from pathlib import Path

from agent_contracts.certification import CertificationConfig, Verdict, certify_runs, load_records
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

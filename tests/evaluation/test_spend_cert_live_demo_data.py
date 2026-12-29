"""The published records of the 50-task trial still give the published numbers."""

from __future__ import annotations

import json
import subprocess
import sys
import tarfile
from collections import Counter
from pathlib import Path

from agent_contracts.certification import CertificationConfig, certify_runs, load_records

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "evaluation" / "spend_certification" / "live_demo" / "run_data"


def test_records_certify_as_published() -> None:
    report = certify_runs(
        load_records(DATA / "records.jsonl"),
        CertificationConfig(attempt="last", missing="complete_case"),
    )
    verdicts = Counter((c.record.arm, c.verdict.value) for c in report.certificates)
    assert verdicts == {
        ("stock", "certified"): 15,
        ("stock", "violated"): 35,
        ("bounded", "certified"): 50,
    }


def test_trajectories_reproduce_the_analysis(tmp_path: Path) -> None:
    with tarfile.open(DATA / "trajectories.tar.xz") as archive:
        archive.extractall(tmp_path, filter="data")
    module = "evaluation.spend_certification.live_demo.analyze"
    out = subprocess.run(
        [sys.executable, "-m", module, str(tmp_path / "run"), "0", "0.378552558"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(out.stdout) == json.loads((DATA / "analysis.json").read_text())

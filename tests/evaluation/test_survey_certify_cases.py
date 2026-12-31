"""The published survey data reproduces the verdicts reported for it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from evaluation.spend_certification.survey.scripts import agreement, certify_cases

if TYPE_CHECKING:
    from collections.abc import Mapping

DATA = Path(certify_cases.__file__).parent.parent / "run_data"
COMMITTED = json.loads((DATA / "certification_summary.json").read_text())

# (case, time tolerance in seconds) -> verdict counts, as the paper reports them
REPORTED = {
    ("androidbench", 0.0): {"certified": 9009, "violated": 11},
    ("programbench", 0.0): {"unverifiable": 5947, "violated": 8},
    ("l1l2", 0.0): {"certified": 1025, "unverifiable": 1, "violated": 234},
    ("l1l2", 60.0): {"certified": 1250, "unverifiable": 1, "violated": 9},
}
PUBLIC_CASES = sorted({case for case, _ in REPORTED})


@pytest.fixture(scope="module")
def summary(tmp_path_factory: pytest.TempPathFactory) -> Mapping[str, list[dict]]:
    out = tmp_path_factory.mktemp("survey")
    certify_cases.main(DATA, out, PUBLIC_CASES)
    return json.loads((out / "summary.json").read_text())


@pytest.mark.parametrize(("case", "tolerance"), sorted(REPORTED))
def test_the_published_data_gives_the_reported_verdicts(
    summary: Mapping[str, list[dict]], case: str, tolerance: float
) -> None:
    (entry,) = [e for e in summary[case] if e["time_tolerance_s"] == tolerance]
    assert entry["verdicts"] == REPORTED[(case, tolerance)]


@pytest.mark.parametrize("case", PUBLIC_CASES)
def test_the_committed_summary_is_what_the_script_writes(
    summary: Mapping[str, list[dict]], case: str
) -> None:
    assert summary[case] == COMMITTED[case]
    comparison = f"{case}_comparison"
    assert summary.get(comparison) == COMMITTED.get(comparison)


def test_toolathlon_runs_are_not_published_and_the_case_says_so(tmp_path: Path) -> None:
    # Its per-run file derives from a gated dataset; only totals per archive are here.
    assert not (DATA / "toolathlon_runs.csv").exists()
    with pytest.raises(FileNotFoundError, match=r"toolathlon_read\.py"):
        certify_cases.main(DATA, tmp_path, ["toolathlon"])
    assert COMMITTED["toolathlon"][0]["verdicts"] == {"unverifiable": 3867}
    assert certify_cases.default_cases(DATA) == PUBLIC_CASES


def test_the_logged_agreement_is_what_the_answers_give() -> None:
    log = (DATA.parent / "results.md").read_text()
    (main_a, sample_a), (main_b, sample_b) = agreement.load("a"), agreement.load("b")
    assert (len(main_a), len(sample_a)) == (39, 16)
    rows = {
        line.split()[1].lower(): [cell.split()[0] for cell in line.split("|")[2:4]]
        for line in log[log.index("| Question | Main survey") :].splitlines()[2:]
        if line.startswith("| ")
    }
    assert rows == {
        q: [
            str(agreement.agreement(main_a, main_b, q)[0]),
            str(agreement.agreement(sample_a, sample_b, q)[0]),
        ]
        for q in agreement.QUESTIONS
    }

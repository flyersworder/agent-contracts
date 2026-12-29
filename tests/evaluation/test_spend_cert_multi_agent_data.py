"""The published multi-agent records reproduce the paper's verdicts."""

from __future__ import annotations

import pytest

from evaluation.spend_certification.multi_agent_runs import check

COLUMNS = [
    "chamber",
    "agent_name",
    "budget_k",
    "seed",
    "model_id",
    "scout_a_tokens",
    "scout_b_tokens",
    "aggregator_tokens",
    "audited",
]


def test_file_holds_each_run_once_and_nothing_else() -> None:
    runs = check.load_runs()
    assert list(runs.columns) == COLUMNS
    assert not runs.isna().any().any()
    assert not runs.duplicated(["chamber", "agent_name", "budget_k", "seed", "model_id"]).any()
    audited = runs[runs.audited]
    assert audited.chamber.value_counts().to_dict() == {"wt": 300, "lt": 160}
    assert set(audited[audited.chamber == "lt"].budget_k) == {30}
    assert set(runs[~runs.audited].budget_k) == {6, 45}


def test_audited_runs_reproduce_the_paper() -> None:
    runs = check.load_runs()
    found = check.summary(check.certify(runs[runs.audited]))
    assert found["verdicts"] == {"violated": 108, "unverifiable": 352}
    assert found["excesses"] == {("aggregator", "tokens"): 108}
    assert found["median_overspend"] == pytest.approx(0.68, abs=0.005)
    assert found["max_overspend"] == pytest.approx(2.62, abs=0.005)
    assert found["max_run_total"] == pytest.approx(0.53, abs=0.005)


def test_violations_by_testbed() -> None:
    runs = check.load_runs()
    for testbed, expected in (("wt", 107), ("lt", 1)):
        certs = check.certify(runs[runs.audited & (runs.chamber == testbed)])
        assert check.summary(certs)["verdicts"]["violated"] == expected


def test_uncounted_runs_are_all_unverifiable() -> None:
    runs = check.load_runs()
    assert check.summary(check.certify(runs[~runs.audited]))["verdicts"] == {"unverifiable": 120}

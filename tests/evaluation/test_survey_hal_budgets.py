"""The survey log's figures on HAL's cost budgets are the ones in the published tables."""

import collections
import csv
import json
from pathlib import Path

import pytest

from evaluation.spend_certification import survey
from evaluation.spend_certification.survey.scripts import hal_budget

SURVEY = Path(survey.__file__).parent
LOG = " ".join((SURVEY / "results.md").read_text().split())


def table(name: str) -> list[dict[str, str]]:
    with (SURVEY / "run_data" / name).open() as handle:
        return list(csv.DictReader(handle))


def test_recorded_budgets() -> None:
    entries = {row["file"] for row in table("hal_entries.csv")}
    rows = table("hal_budgets.csv")
    assert len(rows) == len({row["file"] for row in rows}) == 48
    assert {row["file"] for row in rows} <= entries
    real = [row for row in rows if int(row["budget_usd"]) <= 4]
    assert len(real) == 19
    assert all(int(row["budget_usd"]) >= 9999 for row in rows if row not in real)
    assert collections.Counter(row["benchmark"] for row in real) == {
        "scicode": 9,
        "scienceagentbench": 7,
        "corebench_hard": 2,
        "usaco": 1,
    }
    assert "SciCode 9, ScienceAgentBench 7, CORE-Bench Hard 2, USACO 1" in LOG


def test_cutoff_totals() -> None:
    rows = table("hal_budget_cutoff.csv")
    assert len(rows) == 7

    def total(column: str) -> int:
        return sum(int(row[column]) for row in rows)

    reached = total("runs_reaching_budget_by_faulty_formula")
    assert f"{reached} of the {total('runs')} runs reach" in LOG
    assert f"{total('of_these_ending_within_3_calls')} of these end within three" in LOG
    assert total("runs_over_budget") == 9
    means = [float(row["mean_cost"]) for row in rows]
    assert f"${min(means):.2f} to ${max(means):.2f} per run" in LOG
    assert max(float(row["max_cost"]) for row in rows) == pytest.approx(1.137)


def test_steps_bounded_by_calls() -> None:
    rows = [
        row
        for row in table("hal_entries.csv")
        if "hal generalist" in row["agent"].lower() and row["commit"]
    ]
    most = collections.defaultdict(list)
    for row in rows:
        if row["tasks_with_calls"]:
            most[row["benchmark"]].append(int(row["max_main_model_calls"]))
    assert len(most["scicode"]) == 7
    assert sum(calls <= 200 for calls in most["scicode"]) == 5


def test_cutoff_counts_each_call_once(monkeypatch: pytest.MonkeyPatch) -> None:
    def call(library: str, task: str, at: str, tokens: tuple[int, int]) -> dict[str, object]:
        usage = {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]}
        return {
            "op_name": f"weave:///x/op/{library}:1",
            "weave_task_id": task,
            "started_at": at,
            "output": {"usage": usage},
        }

    log = [
        call("litellm.completion", "a", "2", (100_000, 10_000)),
        call("openai.chat.completions.create", "a", "2", (100_000, 10_000)),
        call("litellm.completion", "a", "1", (100_000, 0)),
        call("litellm.completion", "b", "1", (1_000, 0)),
    ]
    text = json.dumps({"raw_logging_results": log})
    monkeypatch.setattr(hal_budget, "plain", lambda _: text)
    result = hal_budget.cutoff("x.zip", 1.0, 2.0, 8.0)
    assert result["runs"] == 2
    assert result["max_cost"] == 0.48  # 200,000 in at $2 and 10,000 out at $8 per million
    assert result["runs_over_budget"] == 0
    # 100,000 tokens cost $1 at the two prices together: reached at the first of two calls.
    assert result["runs_reaching_budget_by_faulty_formula"] == 1
    assert result["of_these_ending_within_3_calls"] == 1

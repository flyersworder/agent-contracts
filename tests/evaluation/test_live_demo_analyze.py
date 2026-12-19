"""The numbers reported for the live demo, computed from a run directory."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from evaluation.spend_certification.live_demo.analyze import analyze
from tests.evaluation.test_live_demo_records import trajectory

if TYPE_CHECKING:
    from pathlib import Path

LIMIT = 0.03


def write(root: Path, arm: str, task: str, traj: dict) -> None:
    d = root / arm / task
    d.mkdir(parents=True)
    (d / f"{task}.traj.json").write_text(json.dumps(traj))


@pytest.fixture
def run_dir(tmp_path: Path) -> Path:
    (tmp_path / "settings.json").write_text(
        json.dumps(
            {
                "cost_limit": LIMIT,
                "input_price": 1.5e-7,
                "output_price": 5e-7,
                "arms": ["stock", "bounded"],
            }
        )
    )
    # stock: one stopped late, one over the limit that then submitted, one within the limit
    write(
        tmp_path,
        "stock",
        "t1",
        trajectory([0.012, 0.012, 0.012], exit_status="LimitsExceeded", cost_limit=LIMIT),
    )
    write(tmp_path, "stock", "t2", trajectory([0.016, 0.017], cost_limit=LIMIT))
    write(tmp_path, "stock", "t3", trajectory([0.01], cost_limit=LIMIT))
    # bounded: one stopped before the limit, one with a worst-case charge, one submitted
    stop = {"stop_dimension": "cost_usd"}
    write(
        tmp_path,
        "bounded",
        "t1",
        trajectory([0.012, 0.012], exit_status="LimitsExceeded", cost_limit=LIMIT, stop_extra=stop),
    )
    charged = trajectory(
        [0.012],
        exit_status="LimitsExceeded",
        cost_limit=LIMIT,
        stop_extra=stop,
        instance_cost=0.027,
    )
    charged["info"]["bounded"] = {
        "assumed_cost_usd": 0.015,
        "failed_attempts": [
            {"error": "OpenRouterAPIError", "charged": True, "assumed_cost_usd": 0.015}
        ],
    }
    write(tmp_path, "bounded", "t2", charged)
    write(tmp_path, "bounded", "t3", trajectory([0.01], cost_limit=LIMIT))
    return tmp_path


def test_verdicts_per_arm(run_dir: Path) -> None:
    result = analyze(run_dir)
    assert result["arms"]["stock"]["verdicts"] == {
        "certified": 1,
        "violated: no stop recorded": 1,
        "violated: stopped late": 1,
    }
    assert result["arms"]["bounded"]["verdicts"] == {"certified": 3}


def test_excess_over_the_limit_and_budget_left_unused(run_dir: Path) -> None:
    stock, bounded = (analyze(run_dir)["arms"][a] for a in ("stock", "bounded"))
    assert stock["runs"] == 3 and stock["over_limit"] == 2
    assert stock["excess_share_of_limit"] == pytest.approx({"min": 0.1, "median": 0.15, "max": 0.2})
    assert bounded["over_limit"] == 0 and bounded["excess_share_of_limit"] is None
    assert bounded["limit_stopped"] == 2
    assert bounded["limit_stopped_spend_share"] == pytest.approx(
        {"min": 0.8, "median": 0.85, "max": 0.9}
    )
    assert stock["exit_status"] == {"LimitsExceeded": 1, "Submitted": 2}


def test_worst_case_charges_are_reported_apart_from_recorded_costs(run_dir: Path) -> None:
    result = analyze(run_dir)
    bounded = result["arms"]["bounded"]
    assert bounded["failed_attempts"] == 1
    assert bounded["assumed_cost_usd"] == pytest.approx(0.015)
    assert bounded["recorded_call_cost_usd"] == pytest.approx(0.012 + 0.012 + 0.012 + 0.01)
    assert result["recorded_call_cost_usd"] == pytest.approx(0.046 + 0.079)
    assert result["assumed_cost_usd"] == pytest.approx(0.015)


def test_billing_is_compared_with_the_recorded_costs_when_usage_is_given(run_dir: Path) -> None:
    result = analyze(run_dir, usage_before=10.0, usage_after=10.130)
    billing = result["billing"]
    assert billing["account_rise_usd"] == pytest.approx(0.130)
    assert billing["billed_but_not_recorded_usd"] == pytest.approx(0.130 - 0.125)
    assert billing["covered_by_worst_case_charges"] is True
    assert (
        analyze(run_dir, usage_before=10.0, usage_after=10.2)["billing"][
            "covered_by_worst_case_charges"
        ]
        is False
    )
    assert "billing" not in analyze(run_dir)


def test_an_unreadable_trajectory_is_counted_and_the_rest_is_still_reported(run_dir: Path) -> None:
    cell = run_dir / "stock" / "t4"
    cell.mkdir()
    (cell / "t4.traj.json").write_text('{"info": {"exit_sta')

    stock = analyze(run_dir)["arms"]["stock"]
    assert stock["unreadable"] == 1
    assert stock["runs"] == 3 and stock["over_limit"] == 2
    assert analyze(run_dir)["arms"]["bounded"]["unreadable"] == 0

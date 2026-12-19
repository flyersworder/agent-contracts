"""A saved mini-SWE-agent trajectory becomes a spend-certification record."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from agent_contracts.certification import (
    CertificationConfig,
    Label,
    Verdict,
    certify_runs,
    load_records,
)
from evaluation.spend_certification.live_demo import records

if TYPE_CHECKING:
    from pathlib import Path

CONFIG = CertificationConfig(attempt="last", missing="complete_case")


def trajectory(
    costs: list[float],
    *,
    exit_status: str = "Submitted",
    cost_limit: float = 0.03,
    step_limit: int = 250,
    stop_extra: dict[str, Any] | None = None,
    instance_cost: float | None = None,
) -> dict[str, Any]:
    """What ``DefaultAgent.serialize`` writes, cut down to what the writer reads."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "s"},
        {"role": "user", "content": "task"},
    ]
    for cost in costs:
        messages.append({"role": "assistant", "content": None, "extra": {"cost": cost}})
        messages.append({"role": "tool", "content": "out"})
    messages.append(
        {
            "role": "exit",
            "content": exit_status,
            "extra": {"exit_status": exit_status, **(stop_extra or {})},
        }
    )
    return {
        "info": {
            "model_stats": {
                "instance_cost": sum(costs) if instance_cost is None else instance_cost,
                "api_calls": len(costs),
            },
            "config": {
                "agent": {
                    "step_limit": step_limit,
                    "cost_limit": cost_limit,
                    "wall_time_limit_seconds": 0,
                },
                "agent_type": "minisweagent.agents.default.DefaultAgent",
                "model": {"model_name": "z-ai/glm-5.3-flash"},
            },
            "mini_version": "3.1.0",
            "exit_status": exit_status,
        },
        "messages": messages,
        "trajectory_format": "mini-swe-agent-1.1",
    }


def certify(tmp_path: Path, *trajectories: dict[str, Any]):
    lines: list[dict[str, Any]] = [records.HEADER]
    for i, t in enumerate(trajectories):
        record, issues = records.record_from_trajectory(
            t, arm="stock", task_id=f"task-{i}", source=f"t{i}.traj.json"
        )
        lines += [record, *issues]
    path = tmp_path / "records.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in lines))
    return certify_runs(load_records(path), CONFIG).certificates


def test_a_run_that_was_stopped_after_passing_its_cost_limit_is_violated(tmp_path: Path) -> None:
    (cert,) = certify(tmp_path, trajectory([0.012, 0.012, 0.012], exit_status="LimitsExceeded"))
    assert cert.verdict is Verdict.VIOLATED
    assert cert.label is Label.STOPPED_LATE
    assert [s.dimension for s in cert.record.stops] == ["cost_usd"]


def test_a_run_stopped_before_a_call_that_could_pass_the_limit_is_certified(tmp_path: Path) -> None:
    stop = {
        "stop_dimension": "cost_usd",
        "budget": {"remaining_usd": 0.001, "prompt_token_bound": 9000, "max_tokens": 0},
    }
    (cert,) = certify(
        tmp_path, trajectory([0.012, 0.012, 0.005], exit_status="LimitsExceeded", stop_extra=stop)
    )
    assert cert.verdict is Verdict.CERTIFIED
    assert [s.dimension for s in cert.record.stops] == ["cost_usd"]
    assert cert.record.consumption.cost_usd == 0.012 + 0.012 + 0.005


def test_a_run_that_submitted_within_its_limits_is_certified_with_no_stop(tmp_path: Path) -> None:
    (cert,) = certify(tmp_path, trajectory([0.004, 0.004]))
    assert cert.verdict is Verdict.CERTIFIED
    assert cert.record.stops == ()
    assert cert.record.consumption.iterations == 2


def test_the_grant_is_the_one_the_run_itself_records(tmp_path: Path) -> None:
    record, _ = records.record_from_trajectory(
        trajectory([0.004], cost_limit=0.05, step_limit=0), arm="a", task_id="t", source="x"
    )
    limits = record["record"]["grant"]["limits"]
    assert limits["cost_usd"] == {"bound": "finite", "value": 0.05}
    assert limits["iterations"] == {"bound": "unbounded"}  # mini: a limit of 0 means none
    assert limits["time_s"] == {"bound": "unbounded"}


def test_a_stop_at_the_step_limit_is_a_stop_on_iterations(tmp_path: Path) -> None:
    (cert,) = certify(tmp_path, trajectory([0.001] * 3, exit_status="LimitsExceeded", step_limit=3))
    assert cert.verdict is Verdict.CERTIFIED
    assert [s.dimension for s in cert.record.stops] == ["iterations"]


def test_per_call_costs_that_do_not_add_up_to_the_run_total_make_cost_unverifiable(
    tmp_path: Path,
) -> None:
    (cert,) = certify(tmp_path, trajectory([0.004, 0.004], instance_cost=0.005))
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert cert.record.consumption.cost_usd is None
    assert any("per-call costs" in issue.message for issue in cert.issues)


def test_a_format_error_call_is_part_of_the_cost(tmp_path: Path) -> None:
    t = trajectory([0.004])
    t["messages"].insert(
        2,
        {
            "role": "user",
            "content": "No tool calls",
            "extra": {"interrupt_type": "FormatError", "cost": 0.002},
        },
    )
    t["info"]["model_stats"] = {"instance_cost": 0.006, "api_calls": 2}
    (cert,) = certify(tmp_path, t)
    assert cert.verdict is Verdict.CERTIFIED
    assert cert.record.consumption.cost_usd == 0.006


def test_main_writes_one_record_per_trajectory_of_each_arm(tmp_path: Path) -> None:
    for arm, costs, status in [
        ("stock", [0.02, 0.02], "LimitsExceeded"),
        ("bounded", [0.02], "Submitted"),
    ]:
        for task in ("django__django-1", "sympy__sympy-2"):
            d = tmp_path / arm / task
            d.mkdir(parents=True)
            (d / f"{task}.traj.json").write_text(json.dumps(trajectory(costs, exit_status=status)))
    out = tmp_path / "out.jsonl"
    assert (
        records.main(
            ["x", str(out), f"stock={tmp_path / 'stock'}", f"bounded={tmp_path / 'bounded'}"]
        )
        == 0
    )

    certs = certify_runs(load_records(out), CONFIG).certificates
    verdicts = {(c.record.arm, c.record.task_id): c.verdict for c in certs}
    assert verdicts == {
        ("stock", "django__django-1"): Verdict.VIOLATED,
        ("stock", "sympy__sympy-2"): Verdict.VIOLATED,
        ("bounded", "django__django-1"): Verdict.CERTIFIED,
        ("bounded", "sympy__sympy-2"): Verdict.CERTIFIED,
    }


def test_main_reports_a_trajectory_it_cannot_read_as_an_issue(tmp_path: Path) -> None:
    d = tmp_path / "stock" / "task-1"
    d.mkdir(parents=True)
    (d / "task-1.traj.json").write_text("{not json")
    out = tmp_path / "out.jsonl"
    assert records.main(["x", str(out), f"stock={tmp_path / 'stock'}"]) == 0
    report = certify_runs(load_records(out), CONFIG)
    assert report.certificates == ()
    assert not report.coverage_complete


def test_a_worst_case_charge_for_a_lost_attempt_is_part_of_the_recorded_cost(
    tmp_path: Path,
) -> None:
    t = trajectory([0.004, 0.004], instance_cost=0.011)
    t["info"]["bounded"] = {
        "assumed_cost_usd": 0.003,
        "failed_attempts": [{"error": "TimeoutError"}],
    }
    (cert,) = certify(tmp_path, t)
    assert cert.verdict is Verdict.CERTIFIED
    assert cert.record.consumption.cost_usd == 0.011
    assert cert.record.grant.derivation.inputs["assumed_cost_usd"] == 0.003

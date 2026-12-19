"""The runner for the live demo: task draw, arm order, config, and one cell.

Needs mini-SWE-agent (not a project dependency)::

    uv run --with mini-swe-agent==3.1.0 pytest tests/evaluation/test_live_demo_run.py
"""

from __future__ import annotations

import json
import subprocess
import threading
from typing import TYPE_CHECKING, Any

import pytest

pytest.importorskip("minisweagent")

from evaluation.spend_certification.live_demo import records, run
from evaluation.spend_certification.live_demo.run import (
    build_config,
    cell_order,
    choose_tasks,
    missing_cells,
    remove_image,
    run_cell,
    run_with_timeout,
    write_settings,
)
from tests.evaluation.test_live_demo_bounded_agent import Env, WorstCaseModel

if TYPE_CHECKING:
    from pathlib import Path

BASE = {
    "agent": {
        "system_template": "You fix bugs.",
        "instance_template": "Fix: {{ task }}",
        "step_limit": 250,
        "cost_limit": 3.0,
    },
    "model": {"observation_template": "{{ output.output }}"},
    "environment": {"cwd": "/testbed"},
}
SETTINGS: dict[str, Any] = {
    "model": "z-ai/glm-5.3-flash",
    "provider": "z-ai/fp8",
    "effort": "low",
    "cost_limit": 0.01,
    "step_limit": 250,
    "input_price": 1.5e-7,
    "output_price": 5e-7,
    "min_output_tokens": 512,
    "max_output_tokens": 1000,
    "pull_timeout": 1800,
}
INSTANCE = {"instance_id": "django__django-1", "problem_statement": "It is broken."}


def test_choose_tasks_is_a_fixed_draw_that_ignores_the_order_it_is_given() -> None:
    ids = [f"repo__repo-{i}" for i in range(100)]
    draw = choose_tasks(ids, 10, seed=7)
    assert len(set(draw)) == 10 and set(draw) <= set(ids)
    assert choose_tasks(list(reversed(ids)), 10, seed=7) == draw
    assert choose_tasks(ids, 10, seed=8) != draw


def test_cell_order_runs_both_arms_of_a_task_together_and_alternates_which_goes_first() -> None:
    assert cell_order(["a", "b", "c"], ["stock", "bounded"]) == [
        ("a", "stock"),
        ("a", "bounded"),
        ("b", "bounded"),
        ("b", "stock"),
        ("c", "stock"),
        ("c", "bounded"),
    ]


def test_both_arms_get_the_same_model_call_settings_and_limits() -> None:
    stock, bounded = (build_config(BASE, arm=arm, **SETTINGS) for arm in ("stock", "bounded"))
    assert stock["model"] == bounded["model"]
    assert stock["model"]["model_name"] == "z-ai/glm-5.3-flash"
    assert stock["model"]["model_class"] == "openrouter"
    assert stock["model"]["model_kwargs"] == {
        "provider": {"only": ["z-ai/fp8"], "allow_fallbacks": False},
        "reasoning": {"effort": "low"},
    }
    for config in (stock, bounded):
        assert config["agent"]["cost_limit"] == 0.01
        assert config["agent"]["step_limit"] == 250
        assert config["agent"]["context"] == {"context_class": "full"}
        assert config["agent"]["system_template"] == "You fix bugs."
    assert BASE["agent"]["cost_limit"] == 3.0  # the base config is not changed in place


def test_only_the_bounded_arm_gets_prices_and_the_cap_settings() -> None:
    stock, bounded = (build_config(BASE, arm=arm, **SETTINGS) for arm in ("stock", "bounded"))
    extra = set(bounded["agent"]) - set(stock["agent"])
    assert extra == {"input_price", "output_price", "min_output_tokens", "max_output_tokens"}
    assert bounded["agent"]["input_price"] == 1.5e-7 and bounded["agent"]["output_price"] == 5e-7


def test_an_unknown_arm_is_refused() -> None:
    with pytest.raises(ValueError, match="arm"):
        build_config(BASE, arm="other", **SETTINGS)


@pytest.mark.parametrize("arm,agent_type", [("stock", "DefaultAgent"), ("bounded", "BoundedAgent")])
def test_run_cell_saves_a_trajectory_the_record_writer_can_read(
    tmp_path: Path, arm: str, agent_type: str
) -> None:
    config = build_config(BASE, arm=arm, **SETTINGS)
    status = run_cell(
        INSTANCE,
        arm,
        config,
        tmp_path,
        make_model=lambda c: WorstCaseModel(),
        make_env=lambda c, i: Env(),
    )
    assert status == "LimitsExceeded"

    path = tmp_path / arm / "django__django-1" / "django__django-1.traj.json"
    trajectory = json.loads(path.read_text())
    assert trajectory["info"]["config"]["agent_type"].endswith(agent_type)
    assert trajectory["info"]["exit_status"] == "LimitsExceeded"
    assert trajectory["instance_id"] == "django__django-1"
    (line, *_) = records.convert({arm: tmp_path / arm})
    assert line["record"]["task_id"] == "django__django-1"
    assert line["record"]["grant"]["limits"]["cost_usd"] == {"bound": "finite", "value": 0.01}


def test_run_cell_does_not_rerun_a_cell_that_has_a_trajectory(tmp_path: Path) -> None:
    config = build_config(BASE, arm="stock", **SETTINGS)
    made: list[int] = []

    def make_model(c: dict) -> WorstCaseModel:
        made.append(1)
        return WorstCaseModel()

    assert (
        run_cell(
            INSTANCE, "stock", config, tmp_path, make_model=make_model, make_env=lambda c, i: Env()
        )
        == "LimitsExceeded"
    )
    assert (
        run_cell(
            INSTANCE, "stock", config, tmp_path, make_model=make_model, make_env=lambda c, i: Env()
        )
        == "skipped"
    )
    assert len(made) == 1


def test_a_cell_that_cannot_start_leaves_an_error_file_and_no_trajectory(tmp_path: Path) -> None:
    config = build_config(BASE, arm="stock", **SETTINGS)

    def no_env(c: dict, i: dict) -> Env:
        raise RuntimeError("image pull failed")

    status = run_cell(
        INSTANCE, "stock", config, tmp_path, make_model=lambda c: WorstCaseModel(), make_env=no_env
    )
    assert status == "RuntimeError"
    cell = tmp_path / "stock" / "django__django-1"
    assert not (cell / "django__django-1.traj.json").exists()
    assert "image pull failed" in (cell / "error.txt").read_text()


def test_the_image_pull_gets_more_time_than_minis_two_minutes() -> None:
    # A SWE-bench image is about 4 GB; with mini's default the cell fails before it starts.
    for arm in ("stock", "bounded"):
        environment = build_config(BASE, arm=arm, **SETTINGS)["environment"]
        assert environment == {"cwd": "/testbed", "pull_timeout": 1800}


class FakeDocker:
    """Answers ``docker ps`` with the containers still using the image, and logs every command."""

    def __init__(self, polls_with_a_container: int) -> None:
        self.left = polls_with_a_container
        self.commands: list[list[str]] = []

    def __call__(self, args: list[str]) -> str:
        self.commands.append(list(args))
        if args[0] == "ps":
            self.left -= 1
            return "6ff8e988a990\n" if self.left >= 0 else ""
        return ""


def test_an_image_is_removed_only_once_no_container_uses_it() -> None:
    # mini stops a container in the background; removing the image while the container
    # still exists only drops the tag and leaves its 4 GB of layers on disk.
    docker = FakeDocker(polls_with_a_container=2)

    assert remove_image("swebench/img:latest", docker=docker, sleep=lambda _s: None) is True

    ps = ["ps", "-a", "-q", "--filter", "ancestor=swebench/img:latest"]
    assert docker.commands == [ps, ps, ps, ["rmi", "swebench/img:latest"]]


def test_an_image_whose_container_never_goes_away_is_left_in_place() -> None:
    docker = FakeDocker(polls_with_a_container=10**6)

    removed = remove_image(
        "swebench/img:latest", docker=docker, sleep=lambda _s: None, wait_seconds=30, poll_seconds=5
    )

    assert removed is False
    assert not any(c[0] == "rmi" for c in docker.commands)
    assert len(docker.commands) == 7  # at 0, 5, ..., 30 seconds


@pytest.mark.parametrize(
    "error", [subprocess.TimeoutExpired(["docker", "ps"], 300), FileNotFoundError("docker")]
)
def test_a_docker_failure_while_removing_an_image_does_not_end_the_sweep(
    error: Exception,
) -> None:
    def broken(args: list[str]) -> str:
        raise error

    assert remove_image("swebench/img:latest", docker=broken, sleep=lambda _s: None) is False


def test_a_saved_trajectory_is_whole_or_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A file cut off mid-write would be skipped on resume and would break every reader.
    from minisweagent.agents.default import DefaultAgent

    class DiskFull(DefaultAgent):
        def save(self, path: Path | None, *extra_dicts: dict) -> dict:
            assert path is not None
            path.write_text('{"info": {"exit_sta')
            raise OSError("no space left on device")

    monkeypatch.setitem(run.ARMS, "stock", DiskFull)
    config = build_config(BASE, arm="stock", **SETTINGS)
    with pytest.raises(OSError, match="no space left"):
        run_cell(
            INSTANCE,
            "stock",
            config,
            tmp_path,
            make_model=lambda c: WorstCaseModel(),
            make_env=lambda c, i: Env(),
        )
    assert not (tmp_path / "stock" / "django__django-1" / "django__django-1.traj.json").exists()


def test_settings_are_written_once_and_a_resume_with_other_settings_is_refused(
    tmp_path: Path,
) -> None:
    settings = {"cost_limit": 0.03, "seed": 0, "arms": ["stock", "bounded"]}
    write_settings(tmp_path, settings)
    write_settings(tmp_path, dict(settings))  # a resume with the same settings is fine
    assert json.loads((tmp_path / "settings.json").read_text()) == settings

    # Finished cells are skipped, so other settings would mix two experiments in one folder.
    with pytest.raises(ValueError, match="cost_limit"):
        write_settings(tmp_path, {**settings, "cost_limit": 0.05})
    assert json.loads((tmp_path / "settings.json").read_text()) == settings


def test_cells_that_left_neither_a_trajectory_nor_an_error_file_are_listed(tmp_path: Path) -> None:
    for arm, task, name in [("stock", "t1", "t1.traj.json"), ("bounded", "t1", "error.txt")]:
        (tmp_path / arm / task).mkdir(parents=True)
        (tmp_path / arm / task / name).write_text("{}")
    (tmp_path / "stock" / "t2").mkdir()  # started, never finished

    assert missing_cells(tmp_path, ["t1", "t2"], ["stock", "bounded"]) == [
        ("t2", "stock"),
        ("t2", "bounded"),
    ]


def test_a_cell_past_its_timeout_is_reported_and_its_thread_handed_back() -> None:
    # The thread cannot be killed; the caller keeps it so the run can wait for it at the end
    # and a slow cell still gets to save its record.
    release, done = threading.Event(), []

    def slow() -> str:
        release.wait(5)
        done.append(1)
        return "Submitted"

    status, thread = run_with_timeout(0.05, slow)
    assert status == "CellTimeout" and thread.is_alive()
    release.set()
    thread.join(5)
    assert done == [1]

    status, thread = run_with_timeout(5, lambda: "Submitted")
    assert status == "Submitted" and not thread.is_alive()

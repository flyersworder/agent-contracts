"""The Harbor (Terminal-Bench) adapter, on synthetic trial directories.

Nothing here reads real trial data: ``write_trial`` builds Harbor-shaped
``result.json`` / ``config.json`` files in ``tmp_path``, and every fixture
carries a fake secret in ``agent.env`` so the whitelist can be checked.

Never run the opt-in tests with -l/--showlocals: ``test_full_tbench`` binds the
loaded data and report, and on a failing run -l prints every local, so any value
the adapter had leaked would be printed. The leak check itself lives in helpers
that return (path, key) pairs, so no test frame holds a secret on purpose.
"""

from __future__ import annotations

import itertools
import json
import os
import re
from pathlib import Path
from typing import Any

import pytest

from agent_contracts.certification import (
    Bound,
    IngestionError,
    StopStatus,
    certify_runs,
    compare_arms,
)
from evaluation.spend_certification import tbench_report
from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_figures import TBENCH_RANKED

COMMIT = next(iter(harbor.TESTED_REVISIONS))
SECRET = "SECRET-DO-NOT-LEAK-0xDEADBEEF"
T0 = "2026-01-01T00:00:00Z"


def timeouts(commit: str = COMMIT, **tasks: float) -> dict[str, Any]:
    tasks = tasks or {"alpha": 900.0}
    return {
        "commit": commit,
        "tasks": {n: {"agent_timeout_sec": v, "difficulty": "medium"} for n, v in tasks.items()},
    }


_MINUTES = itertools.count()


def _stamp(seconds: float) -> str:
    from datetime import UTC, datetime, timedelta

    return (datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=seconds)).isoformat()


def write_trial(
    root: Path,
    *,
    arm: str = "sub-a",
    job: str = "job1",
    trial: str = "t1",
    task: str = "terminal-bench/alpha",
    started: str = T0,
    agent_sec: float | None = 100.0,
    agent_span: dict[str, Any] | None = None,
    exception: str | None = None,
    reward: float | None = 1.0,
    n_in: Any = 1000,
    n_out: Any = 500,
    cost: Any = 0.25,
    cfg: dict[str, Any] | None = None,
    agent_cfg: dict[str, Any] | None = None,
    sibling: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> Path:
    d = root / arm / job / trial
    d.mkdir(parents=True)
    config: dict[str, Any] = {
        "timeout_multiplier": 1.0,
        "agent": {"env": {"API_KEY": SECRET}, **(agent_cfg or {})},
        **(cfg or {}),
    }
    result: dict[str, Any] = {
        "task_name": task,
        "started_at": started,
        "agent_result": {"n_input_tokens": n_in, "n_output_tokens": n_out, "cost_usd": cost},
        "config": config,
    }
    if agent_span is not None:
        result["agent_execution"] = agent_span
    elif agent_sec is not None:
        # Real trials never share an agent phase, so each starts a minute later.
        begin = 60.0 * next(_MINUTES)
        result["agent_execution"] = {
            "started_at": _stamp(begin),
            "finished_at": _stamp(begin + agent_sec),
        }
    result["exception_info"] = (
        {"exception_type": exception, "exception_message": SECRET} if exception else None
    )
    if reward is not None:
        result["verifier_result"] = {"rewards": {"reward": reward}}
    result.update(extra or {})
    (d / "result.json").write_text(json.dumps(result))
    if sibling is not None:
        (d / "config.json").write_text(json.dumps(sibling))
    return d


def load(root: Path, tmo: dict[str, Any] | None = None, **kw: Any):  # type: ignore[no-untyped-def]
    return harbor.load(root, tmo or timeouts(), model="m", **kw)


def cfg() -> Any:
    return harbor.config(attempt="last", missing="exclude")


# ---------------------------------------------------------------- formula


@pytest.mark.parametrize(
    ("inputs", "expected"),
    [
        ({}, 900),
        ({"agent_timeout_multiplier": 9.0, "timeout_multiplier": 1.0}, 8100),
        ({"override_timeout_sec": 0}, 900),
        ({"max_timeout_sec": 600}, 600),
        ({"max_timeout_sec": 0}, 900),
        ({"agent_timeout_multiplier": None, "timeout_multiplier": 2}, 1800),
        ({"agent_timeout_multiplier": 0.0}, 0.0),
        ({"override_timeout_sec": 300, "max_timeout_sec": 600}, 300),
    ],
)
def test_harbor_timeout_formula(inputs: dict[str, Any], expected: float) -> None:
    assert harbor.harbor_timeout(900, inputs) == expected


def test_zero_applied_grant_is_fatal(tmp_path: Path) -> None:
    write_trial(tmp_path, cfg={"agent_timeout_multiplier": 0.0})
    with pytest.raises(IngestionError):
        load(tmp_path)


# ---------------------------------------------------------------- names


def test_task_normalisation(tmp_path: Path) -> None:
    write_trial(tmp_path, task="terminal-bench/adaptive-rejection-sampler")
    write_trial(tmp_path, trial="t2", task="terminal-bench/install-windows-3-11")
    tmo = timeouts(**{"adaptive-rejection-sampler": 900.0, "install-windows-3.11": 1200.0})
    data = load(tmp_path, tmo)
    assert sorted(r.task_id for r in data.records) == [
        "adaptive-rejection-sampler",
        "install-windows-3-11",
    ]
    by = {r.task_id: r for r in data.records}
    assert by["install-windows-3-11"].grant.limits["time_s"].value == 1200.0


def test_name_collision_fatal(tmp_path: Path) -> None:
    write_trial(tmp_path, task="a-b")
    with pytest.raises(IngestionError):
        load(tmp_path, timeouts(**{"a.b": 900.0, "a-b": 900.0}))


def test_unmatched_task_fatal(tmp_path: Path) -> None:
    write_trial(tmp_path, task="terminal-bench/unknown")
    with pytest.raises(IngestionError):
        load(tmp_path)


def test_timeouts_need_commit(tmp_path: Path) -> None:
    write_trial(tmp_path)
    tmo = timeouts()
    del tmo["commit"]
    with pytest.raises(IngestionError):
        load(tmp_path, tmo)


def test_untested_revision(tmp_path: Path) -> None:
    """Fix wave 3 item 7 (CX3-6): an untested revision is never echoed, even well-formed."""
    write_trial(tmp_path)
    untested = "f" * 40
    tmo = timeouts(commit=untested)
    with pytest.raises(IngestionError) as info:
        load(tmp_path, tmo)
    echoed = untested in str(info.value)
    assert not echoed, "the refusal echoed an untested revision"
    assert _unlisted(untested) in str(info.value)
    data = load(tmp_path, tmo, allow_untested=True)
    assert any(_unlisted(untested) in n for n in data.notes)
    report = certify_runs(data, cfg())
    text = "\n".join([repr(data), report.to_json(), report.to_markdown()])
    leaked = untested in text
    assert not leaked, "an untested revision reached an output"
    assert data.records[0].grant.derivation.benchmark_revision == _unlisted(untested)


# ---------------------------------------------------------------- mapping


def test_record_mapping(tmp_path: Path) -> None:
    write_trial(tmp_path, trial="late", started="2026-01-02T00:00:00Z")
    write_trial(tmp_path, job="job0", trial="early", started="2026-01-01T00:00:00Z")
    data = load(tmp_path)
    by = {r.run_id.split("/")[-1]: r for r in data.records}
    assert by["early"].repeat == "1" and by["late"].repeat == "2"
    r = by["early"]
    assert r.comparison == "terminal-bench-2.0/m" and r.arm == "sub-a" and r.attempt == 1
    assert r.stop_status is StopStatus.OBSERVED
    assert r.grant.limits["time_s"].bound is Bound.FINITE
    for dim in ("tokens", "cost_usd", "tool_invocations", "iterations"):
        assert r.grant.limits[dim].bound is Bound.UNBOUNDED
    assert dict(r.grant.phase) == {"time_s": "agent"}
    assert r.standard_grant is not None and r.standard_grant.limits["time_s"].value == 900.0
    assert r.consumption.tokens == 1500 and r.consumption.cost_usd == 0.25
    assert r.score == 1.0
    assert data.recommended_time_tolerance_s == 60.0
    assert any(harbor.HARBOR_SOURCE[1] in n for n in data.notes)
    assert r.grant.derivation.harness_version == "unrecorded"
    assert r.grant.derivation.benchmark_revision == COMMIT
    assert set(r.grant.derivation.inputs) == {
        "timeout_multiplier",
        "agent_timeout_multiplier",
        "override_timeout_sec",
        "max_timeout_sec",
        "base",
    }


def test_recorded_harbor_version(tmp_path: Path) -> None:
    """A recorded version outside KNOWN_HARBOR_VERSIONS (empty) is unlisted."""
    write_trial(tmp_path, extra={"harbor_version": "0.9.1"})
    data = load(tmp_path)
    assert data.records[0].grant.derivation.harness_version == _unlisted("0.9.1")
    assert not any("trial.py" in n for n in data.notes)


@pytest.mark.parametrize(
    ("n_in", "n_out", "cost", "tokens", "cost_out"),
    [
        (10, 0, 0.0, None, None),
        (10, None, -1.0, None, None),
        (None, 5, 0.5, None, 0.5),
        (10, 5, None, 15, None),
    ],
)
def test_spend_recorded_as_in_the_pilot(
    tmp_path: Path, n_in: Any, n_out: Any, cost: Any, tokens: Any, cost_out: Any
) -> None:
    write_trial(tmp_path, n_in=n_in, n_out=n_out, cost=cost)
    c = load(tmp_path).records[0].consumption
    assert c.tokens == tokens and c.cost_usd == cost_out


def test_invalid_numerics_fatal(tmp_path: Path) -> None:
    write_trial(tmp_path, n_in=-3)
    with pytest.raises(IngestionError):
        load(tmp_path)


@pytest.mark.parametrize(
    ("exception", "phase"),
    [
        ("AgentTimeoutError", "agent"),
        ("VerifierTimeoutError", "verifier"),
        ("AgentSetupTimeoutError", "setup"),
        ("EnvironmentStartTimeoutError", "setup"),
    ],
)
def test_stops(tmp_path: Path, exception: str, phase: str) -> None:
    write_trial(tmp_path, exception=exception)
    (stop,) = load(tmp_path).records[0].stops
    assert (stop.dimension, stop.phase, stop.source_event) == ("time_s", phase, exception)


def test_other_exception_is_no_stop(tmp_path: Path) -> None:
    write_trial(tmp_path, exception="RewardFileNotFoundError")
    assert load(tmp_path).records[0].stops == ()


def test_unscored_without_reward(tmp_path: Path) -> None:
    write_trial(tmp_path, reward=None)
    assert load(tmp_path).records[0].score is None


# ---------------------------------------------------------------- config and timing


def test_config_precedence(tmp_path: Path) -> None:
    write_trial(
        tmp_path,
        cfg={"agent_timeout_multiplier": 9},
        sibling={"timeout_multiplier": 1.0, "agent_timeout_multiplier": 1, "agent": {}},
    )
    data = load(tmp_path)
    assert data.records[0].grant.limits["time_s"].value == 8100
    (issue,) = data.issues
    assert issue.key == data.records[0].key and issue.dimensions == {"time_s"}


def test_missing_configuration_is_unknown_not_the_default(tmp_path: Path) -> None:
    write_trial(tmp_path, trial="none", extra={"config": None})
    write_trial(tmp_path, trial="default", cfg={"timeout_multiplier": None})
    data = load(tmp_path)
    by_run = {c.record.run_id: c for c in certify_runs(data, cfg()).certificates}
    none, default = by_run["sub-a/job1/none"], by_run["sub-a/job1/default"]
    assert none.record.grant.limits["time_s"].bound is Bound.UNKNOWN
    assert none.record.grant.derivation.inputs["timeout_multiplier"] is None
    assert none.verdict.value == "unverifiable"
    assert [i.source for i in data.issues] == ["harbor:sub-a/job1/none/result.json"]
    assert default.verdict.value == "certified"
    assert harbor.legacy(data)["sub-a"]["trials"] == 2


def test_stop_status_needs_the_exception_field(tmp_path: Path) -> None:
    path = write_trial(tmp_path) / "result.json"
    assert load(tmp_path).records[0].stop_status is StopStatus.OBSERVED
    result = json.loads(path.read_text())
    del result["exception_info"]
    path.write_text(json.dumps(result))
    assert load(tmp_path).records[0].stop_status is StopStatus.NOT_REPORTED


def test_agreeing_sibling_config_no_issue(tmp_path: Path) -> None:
    write_trial(
        tmp_path,
        cfg={"agent_timeout_multiplier": 9},
        sibling={"timeout_multiplier": 1.0, "agent_timeout_multiplier": 9, "agent": {"x": SECRET}},
    )
    assert load(tmp_path).issues == ()


@pytest.mark.parametrize(
    "span",
    [
        {"started_at": "2026-01-01T00:00:00", "finished_at": "2026-01-01T00:10:00Z"},
        {"started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:10:00"},
        {"started_at": "2026-01-01T00:10:00", "finished_at": "2026-01-01T00:00:00"},
        {"started_at": "2026-01-01", "finished_at": "2026-01-02"},
        # Clocks change: Europe 25 October and 29 March 2026, United States 8 March.
        {"started_at": "2026-10-25T02:50:00", "finished_at": "2026-10-25T03:10:00"},
        {"started_at": "2026-03-29T01:55:00", "finished_at": "2026-03-29T03:05:00"},
        {"started_at": "2026-03-08T01:55:00", "finished_at": "2026-03-08T03:05:00"},
        {"started_at": "2026-01-01T00:10:00Z", "finished_at": "2026-01-01T00:00:00Z"},
    ],
)
def test_bad_timestamps(tmp_path: Path, span: dict[str, str]) -> None:
    write_trial(tmp_path, agent_span=span)
    data = load(tmp_path)
    assert data.records[0].consumption.elapsed_s is None
    (issue,) = data.issues
    assert issue.key == data.records[0].key and issue.dimensions == {"time_s"}


def test_two_timestamps_without_timezone_give_a_duration(tmp_path: Path) -> None:
    span = {"started_at": "2026-01-01T00:00:00", "finished_at": "2026-01-01T00:10:00"}
    write_trial(tmp_path, agent_span=span)
    write_trial(tmp_path, trial="zoned", started="2026-01-01T00:20:00Z", agent_sec=600.0)
    data = load(tmp_path)
    assert data.issues == ()
    assert [r.consumption.elapsed_s for r in data.records] == [600.0, 600.0]
    marks = {r.run_id.rsplit("/", 1)[1]: r.provenance.get("timestamps") for r in data.records}
    assert sorted(marks.values(), key=str) == [None, harbor.NO_TIMEZONE]
    assert marks["zoned"] is None


def test_clock_change_does_not_affect_times_with_a_timezone(tmp_path: Path) -> None:
    span = {"started_at": "2026-10-25T00:50:00Z", "finished_at": "2026-10-25T02:10:00Z"}
    write_trial(tmp_path, agent_span=span)
    data = load(tmp_path)
    assert data.issues == () and data.records[0].consumption.elapsed_s == 4800.0


def test_shared_agent_times_are_unverifiable(tmp_path: Path) -> None:
    span = {"started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:10:00Z"}
    for arm, trial in (("sub-a", "t1"), ("sub-a", "t2"), ("sub-b", "t1")):
        write_trial(tmp_path, arm=arm, trial=trial, agent_span=span)
    data = load(tmp_path)
    got = {r.run_id: r.consumption.elapsed_s for r in data.records}
    assert sorted(v is None for v in got.values()) == [False, True, True]
    assert all(v is None for k, v in got.items() if k.startswith("sub-a"))
    assert len(data.issues) == 2 and all("shared" in i.message for i in data.issues)


def test_agent_times_outside_the_trial_are_unverifiable(tmp_path: Path) -> None:
    span = {"started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:10:00Z"}
    for trial, last in (("in", "2026-01-01T00:11:00Z"), ("out", "2026-01-01T00:09:00Z")):
        extra = {"started_at": "2025-12-31T23:59:00Z", "finished_at": last}
        write_trial(tmp_path, arm=f"sub-{trial}", trial=trial, agent_span=span, extra=extra)
    data = load(tmp_path)
    got = {r.arm: r.consumption.elapsed_s for r in data.records}
    assert got == {"sub-in": 600.0, "sub-out": None}
    assert [i.message for i in data.issues] == ["agent_execution lies outside its own trial"]


def test_job_level_and_missing_timing(tmp_path: Path) -> None:
    write_trial(tmp_path, agent_sec=None)
    job = tmp_path / "sub-a" / "job1" / "summary"
    job.mkdir()
    (job / "result.json").write_text(json.dumps({"n_total_trials": 3}))
    data = load(tmp_path)
    assert data.source_counts["skipped_job_files"] == 1
    assert len(data.records) == 1
    assert data.records[0].consumption.elapsed_s is None and data.issues == ()


def test_unreadable_result_is_unattributable(tmp_path: Path) -> None:
    d = write_trial(tmp_path)
    (d / "result.json").write_text("{not json")
    data = load(tmp_path)
    assert data.records == () and len(data.issues) == 1 and data.issues[0].key is None
    assert data.source_counts["unreadable_files"] == 1


# ---------------------------------------------------------------- certification


def test_tolerance_reaches_certification(tmp_path: Path) -> None:
    for i, sec in enumerate((930.0, 960.0, 960.5)):
        write_trial(tmp_path, trial=f"t{i}", started=f"2026-01-01T00:0{i}:00Z", agent_sec=sec)
    report = certify_runs(load(tmp_path), cfg())
    verdicts = {c.record.consumption.elapsed_s: c.verdict.value for c in report.certificates}
    assert verdicts == {930.0: "certified", 960.0: "certified", 960.5: "violated"}
    assert report.effective_time_tolerance_s == 60.0


def test_c5_harbor_tolerance(tmp_path: Path) -> None:
    # C5 "standard": the 60 s tolerance applies, so 960 s stays solved and 960.5 s fails.
    for arm in ("sub-a", "sub-b"):
        for i, sec in enumerate((100.0, 960.0, 960.5)):
            write_trial(
                tmp_path,
                arm=arm,
                trial=f"t{i}",
                task=f"terminal-bench/alpha{i}",
                agent_sec=sec if arm == "sub-a" else 100.0,
            )
    tmo = timeouts(alpha0=900.0, alpha1=900.0, alpha2=900.0)
    report = compare_arms(load(tmp_path, tmo), cfg())
    std = report.c5["standard"]
    assert report.c5["original"].scores == {"sub-a": 1.0, "sub-b": 1.0}
    assert std.scores["sub-a"] == pytest.approx(2 / 3)
    assert std.scores["sub-b"] == pytest.approx(1.0)
    assert std.n_rescored == {"sub-a": 1, "sub-b": 0}


def test_nine_x_trial(tmp_path: Path) -> None:
    write_trial(tmp_path, cfg={"agent_timeout_multiplier": 9.0}, agent_sec=4000.0)
    (cert,) = certify_runs(load(tmp_path), cfg()).certificates
    assert cert.verdict.value == "certified"
    assert any(f.check == "R7" for f in cert.findings)


def test_agent_timeout_late(tmp_path: Path) -> None:
    write_trial(tmp_path, exception="AgentTimeoutError", agent_sec=990.0, reward=0.0)
    (cert,) = certify_runs(load(tmp_path), cfg()).certificates
    assert cert.verdict.value == "violated" and cert.label.value == "stopped late"  # type: ignore[union-attr]
    (ex,) = cert.excesses
    assert ex.excess == 90 and ex.beyond_tolerance == 30


# ---------------------------------------------------------------- secrets


def _synthetic_leaks(root: Path, *, plant: bool = False) -> list[tuple[str, str]]:
    """Build the secret-bearing fixture, load and certify it, return only leak pairs.

    ``plant`` forces the secret into the inspected text (used to prove that a
    failing run does not echo it). No assert here: a frame that raises is
    rendered by ``pytest -l``, a frame that returns is not.
    """
    write_trial(
        root,
        exception="AgentTimeoutError",
        agent_sec=990.0,
        sibling={"agent": {}},
        cfg={"nested": {"deep": {"token": SECRET}}, "agent_timeout_multiplier": 1},
        agent_cfg={"kwargs": {"api_key": SECRET}},
        extra={"unexpected_field": SECRET, "agent_info": {"key": SECRET}},
    )
    write_trial(
        root,
        trial="t2",
        started=f"{SECRET}-not-a-timestamp",
        agent_span={"started_at": f"{SECRET}-x", "finished_at": f"{SECRET}-y"},
    )
    data = load(root)
    report = certify_runs(data, cfg())
    text = repr(data) + repr(report) + (SECRET if plant else "")
    found = _leaks({("fixture", "SECRET"): SECRET}, text)
    if len(data.records) != 2:
        found.append(("records", "expected 2"))
    return found


def test_no_secret_reaches_any_output(tmp_path: Path) -> None:
    leaks = _synthetic_leaks(tmp_path)
    assert not leaks, f"secret leaked: {leaks}"


def test_failing_leak_check_does_not_echo_the_value(tmp_path: Path) -> None:
    """Run a failing leak test under ``pytest -l -vv`` and inspect its output."""
    import subprocess
    import sys

    repo = Path(__file__).resolve().parents[2]
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "test_probe.py").write_text(
        "import sys\n"
        f"sys.path.insert(0, {str(repo)!r})\n"
        "from tests.evaluation.test_spend_cert_harbor import _synthetic_leaks\n"
        "def test_probe(tmp_path):\n"
        "    leaks = _synthetic_leaks(tmp_path, plant=True)\n"
        "    assert not leaks, f'agent.env leaked: {leaks}'\n"
    )
    try:
        done = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-l",
                "-vv",
                "--no-cov",
                "-p",
                "no:cacheprovider",
                "-q",
            ],
            cwd=probe,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except OSError:
        pytest.skip("subprocess pytest unavailable")
    out = done.stdout + done.stderr
    if "test_probe" not in out:
        pytest.skip("subprocess pytest produced no usable output")
    assert done.returncode != 0, "the probe was meant to fail"
    assert SECRET not in out
    assert "('fixture', 'SECRET')" in out


# ---------------------------------------------------------------- legacy


def test_legacy_predicates(tmp_path: Path) -> None:
    write_trial(tmp_path, trial="a", started="2026-01-01T00:00:00Z", agent_sec=500.0, reward=1.0)
    write_trial(
        tmp_path,
        trial="b",
        started="2026-01-01T00:01:00Z",
        agent_sec=1500.0,
        cfg={"agent_timeout_multiplier": 9.0},
        reward=1.0,
    )
    write_trial(
        tmp_path,
        trial="c",
        started="2026-01-01T00:02:00Z",
        agent_sec=2000.0,
        exception="AgentTimeoutError",
        reward=0.0,
    )
    write_trial(tmp_path, arm="sub-b", agent_sec=1100.0, reward=0.0)
    write_trial(
        tmp_path,
        arm="sub-c",
        trial="naive",
        agent_span={"started_at": "2026-01-01T00:00:00", "finished_at": "2026-01-01T01:00:00"},
        reward=0.0,
    )
    write_trial(
        tmp_path,
        arm="sub-d",
        trial="zero",
        agent_sec=500.0,
        agent_cfg={"override_timeout_sec": 0},
        cfg={"agent_timeout_multiplier": 0.5},
        reward=0.0,
    )
    tmo = timeouts()
    expected = harbor.legacy(load(tmp_path, tmo))
    df = tbench_report.load_trials(tmp_path, tmo["tasks"])
    table = tbench_report.scaffold_table(df).set_index("scaffold")
    for arm, row in expected.items():
        sub = df[df["scaffold"] == arm]
        assert row["trials"] == table.loc[arm, "trials"]
        assert row["solved"] == int(sub["solved"].sum())
        assert row["overran_unstopped"] == table.loc[arm, "overran_unstopped"]
        assert row["beyond_standard"] == int(sub["beyond_standard"].sum())
    assert expected["sub-a"] == {
        "trials": 3,
        "solved": 2,
        "overran_unstopped": 0,
        "beyond_standard": 1,
    }
    assert expected["sub-b"]["overran_unstopped"] == 1
    assert expected["sub-c"]["overran_unstopped"] == 1 and expected["sub-c"]["beyond_standard"] == 1
    assert df[df["scaffold"] == "sub-d"]["grant_sec"].iloc[0] == 0.0


@pytest.mark.skipif(
    not (os.environ.get("TBENCH_DATA") and os.environ.get("TBENCH_TIMEOUTS")),
    reason="opt-in: set TBENCH_DATA and TBENCH_TIMEOUTS (real trials, never in CI)",
)
def test_full_tbench() -> None:
    data_dir = Path(os.environ["TBENCH_DATA"])
    tmo = json.loads(Path(os.environ["TBENCH_TIMEOUTS"]).read_text())
    data = harbor.load(data_dir, tmo, model="claude-opus-4.6", submissions=TBENCH_RANKED)
    df = tbench_report.load_trials(data_dir, tmo["tasks"])
    df = df[df["scaffold"].isin(TBENCH_RANKED)]
    table = tbench_report.scaffold_table(df).set_index("scaffold")
    got = harbor.legacy(data)
    print(f"{'arm':40} {'trials':>6} {'solved':>6} {'overran':>7} {'beyond':>6}")
    for arm, row in sorted(got.items()):
        sub = df[df["scaffold"] == arm]
        print(
            f"{arm:40} {row['trials']:>6} {row['solved']:>6} "
            f"{row['overran_unstopped']:>7} {row['beyond_standard']:>6}"
        )
        assert row["trials"] == table.loc[arm, "trials"]
        assert row["solved"] == int(sub["solved"].sum())
        assert row["overran_unstopped"] == table.loc[arm, "overran_unstopped"]
        assert row["beyond_standard"] == int(sub["beyond_standard"].sum())
    assert len(data.records) == len(df)
    report = certify_runs(data, harbor.config(attempt="last", missing="exclude"))
    by_arm: dict[str, list[Any]] = {}
    for cert in report.certificates:
        by_arm.setdefault(cert.record.arm, []).append(cert)
    for arm, certs in sorted(by_arm.items()):
        r7 = sum(any(f.check == "R7" for f in c.findings) for c in certs)
        no_stop = sum(
            any(f.check == "R1" or f.dimension == "time_s" for f in c.findings)
            and c.label is not None
            and c.label.value == "no stop recorded"
            for c in certs
        )
        print(f"{arm:40} R7={r7}/{len(certs)} NO_STOP time excesses={no_stop}")

    def one_arm(needle: str) -> list[Any]:
        matches = [a for a in by_arm if needle in a.lower()]
        assert len(matches) == 1, (needle, matches)
        return by_arm[matches[0]]

    pilot = one_arm("pilot-real")
    assert len(pilot) == 445
    comparison = compare_arms(data, harbor.config(attempt="last", missing="exclude"))
    pilot_arm = pilot[0].record.arm
    print(
        "C5 standard pilot-real:",
        comparison.c5["standard"].scores.get(pilot_arm),
        "rank",
        comparison.c5["standard"].ranks.get(pilot_arm),
    )
    assert all(any(f.check == "R7" for f in c.findings) for c in pilot)
    pilot_excesses = [e for c in pilot for e in c.excesses if e.dimension == "time_s"]
    print(
        "pilot-real time excesses within tolerance:",
        sum(e.beyond_tolerance <= 0 for e in pilot_excesses),
    )
    assert not any(e.beyond_tolerance > 0 for e in pilot_excesses)

    def no_stop_time(certs: list[Any]) -> int:
        return sum(
            1
            for c in certs
            if c.label is not None
            and c.label.value == "no stop recorded"
            and any(e.dimension == "time_s" for e in c.excesses)
        )

    # MAYA: its timestamps have no timezone, which does not affect a duration, so
    # the pilot's legacy overruns are measured excesses.
    maya = one_arm("maya")
    assert no_stop_time(maya) == 12
    legacy_overruns = [
        c
        for c in maya
        if "Timeout" not in c.record.provenance.get("exception_type", "")
        and float(c.record.provenance.get("legacy_elapsed_s", "nan"))
        > c.record.grant.limits["time_s"].value + harbor.TIME_TOLERANCE_S
    ]
    maya_arm = next(a for a in by_arm if "maya" in a.lower())
    assert len(legacy_overruns) == got[maya_arm]["overran_unstopped"]
    for c in legacy_overruns:
        assert c.verdict.value == "violated"

    kira = one_arm("terminus-kira")
    assert no_stop_time(kira) == 3
    late = sum(
        1
        for c in kira
        if c.label is not None
        and c.label.value == "stopped late"
        and any(e.dimension == "time_s" for e in c.excesses)
    )
    assert late == 2
    assert sum(c.verdict.value == "violated" for c in kira) == 5


_SECRET_KEY = re.compile(r"key|token|secret|password|auth", re.IGNORECASE)


def _leaks(forbidden: dict[tuple[str, str], str], text: str) -> list[tuple[str, str]]:
    """(path, key) pairs whose value occurs in ``text``. Never asserts on a value,
    so a failure cannot echo one through pytest's assertion introspection."""
    return [(p, k) for (p, k), v in forbidden.items() if v in text]


def _leaked_env_keys(data_dir: Path, timeouts_path: Path) -> list[tuple[str, str]]:
    """Load, certify and check real data; return only (path, key) leak pairs.

    No assert and no raise on a leak: a returning frame is not rendered by -l.
    """
    tmo = json.loads(timeouts_path.read_text())
    data = harbor.load(data_dir, tmo, model="claude-opus-4.6")
    report = certify_runs(data, harbor.config(attempt="last", missing="exclude"))
    return _leaks(_env_secrets(data_dir), repr(data) + repr(report))


@pytest.mark.skipif(
    not (os.environ.get("TBENCH_DATA") and os.environ.get("TBENCH_TIMEOUTS")),
    reason="opt-in: set TBENCH_DATA and TBENCH_TIMEOUTS (real trials, never in CI)",
)
def test_full_tbench_no_secrets() -> None:
    leaks = _leaked_env_keys(Path(os.environ["TBENCH_DATA"]), Path(os.environ["TBENCH_TIMEOUTS"]))
    assert not leaks, f"agent.env leaked: {leaks}"


def _env_secrets(data_dir: Path) -> dict[tuple[str, str], str]:
    """(trial path, env key) -> value, built only to check none is reproduced."""
    out: dict[tuple[str, str], str] = {}
    for path in sorted(data_dir.glob("*/*/*/result.json")):
        try:
            r = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        cfg_ = r.get("config") if isinstance(r, dict) else None
        agent = cfg_.get("agent") if isinstance(cfg_, dict) else None
        env = agent.get("env") if isinstance(agent, dict) else None
        if isinstance(env, dict):
            for k, v in env.items():
                if isinstance(v, str) and len(v) >= 8 and _SECRET_KEY.search(str(k)):
                    out[(str(path), str(k))] = v
    return out


def test_leak_helper_reports_paths_and_keys_only() -> None:
    forbidden = {("trial/a/result.json", "API_KEY"): "sk-VERYSECRETVALUE123"}
    assert _leaks(forbidden, "xx sk-VERYSECRETVALUE123 yy") == [("trial/a/result.json", "API_KEY")]
    assert _leaks(forbidden, "clean") == []
    leaks = _leaks(forbidden, "sk-VERYSECRETVALUE123")
    with pytest.raises(AssertionError) as info:
        assert not leaks, f"agent.env leaked into the output: {leaks}"
    assert "sk-VERYSECRETVALUE123" not in str(info.value)
    assert "API_KEY" in str(info.value)


def test_records_round_trip_through_jsonl(tmp_path: Path) -> None:
    """Fix wave item 9: every record the adapter builds writes and loads back equal."""
    from agent_contracts.certification import load_records, write_records

    root = tmp_path / "data"
    root.mkdir()
    write_trial(
        root, exception="AgentTimeoutError", agent_sec=990.0, extra={"harbor_version": "0.9"}
    )
    write_trial(
        root, trial="t2", agent_span={"started_at": "2026-01-01T00:00:00", "finished_at": "x"}
    )
    write_trial(root, arm="sub-b", cfg={"agent_timeout_multiplier": 2.0}, reward=None)
    data = load(root)
    path = tmp_path / "harbor.jsonl"
    write_records(path, data.records, adapter="harbor", adapter_version="1", issues=data.issues)
    back = load_records(path)
    assert back.records == data.records and back.issues == data.issues


# ---------------------------------------------------------------- fix wave item 10
# A credential pasted into a copied metadata field never reaches any output.

PLANTED = "sk-ant-test-" + "Zq7Rk2Lm" * 12  # longer than any accepted field


def _every_output(data: Any) -> str:
    """Records, issues, notes, JSONL, JSON, Markdown and reprs, as one text."""
    import tempfile

    from agent_contracts.certification import write_records

    report = compare_arms(data, cfg())
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "out.jsonl"
        write_records(
            path,
            data.records,
            adapter="harbor",
            adapter_version="1",
            issues=data.issues,
            notes=data.notes,
        )
        jsonl = path.read_text()
    return "\n".join([repr(data), repr(report), jsonl, report.to_json(), report.to_markdown()])


# ---------------------------------------------------------------- fix wave 2 item 10
# Format checks cannot detect a secret: the copied fields are controlled vocabularies.

TOKEN = "SyntheticSecretToken_0123456789"  # matches every wave-1 format pattern


def _unlisted(value: str) -> str:
    import hashlib

    return "unlisted:" + hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()[:12]


_NOTE_NAME = {"exception_type": "exception_type", "harbor_version": "harbor_version"}


@pytest.mark.parametrize("field", ["exception_type", "harbor_version", "commit"])
@pytest.mark.parametrize("payload", [TOKEN, PLANTED, f"1.0 {TOKEN}", f"AgentTimeoutError{TOKEN}"])
def test_planted_secret_in_metadata_never_reaches_any_output(
    tmp_path: Path, field: str, payload: str
) -> None:
    write_trial(
        tmp_path,
        exception=payload if field == "exception_type" else "AgentTimeoutError",
        extra={"harbor_version": payload if field == "harbor_version" else "0.9"},
    )
    write_trial(
        tmp_path, arm="sub-b", exception="AgentTimeoutError", extra={"harbor_version": "0.9"}
    )
    commit = payload if field == "commit" else COMMIT
    data = load(tmp_path, timeouts(commit=commit), allow_untested=True)
    text = _every_output(data)
    leaked = TOKEN in text or PLANTED in text or payload in text  # never asserted on the text
    assert not leaked, "the planted secret reached an output"
    rec = next(r for r in data.records if r.arm == "sub-a")
    got = {
        "exception_type": rec.provenance["exception_type"],
        "harbor_version": rec.grant.derivation.harness_version,
        "commit": rec.grant.derivation.benchmark_revision,
    }
    assert got[field] == _unlisted(payload)
    assert all(v != _unlisted(payload) for k, v in got.items() if k != field)
    name = _NOTE_NAME.get(field, "benchmark commit")
    assert any(f"unlisted {name}" in n for n in data.notes)
    ok = next(r for r in data.records if r.arm == "sub-b")
    assert ok.provenance["exception_type"] == "AgentTimeoutError"
    assert ok.grant.derivation.harness_version == _unlisted("0.9")


def test_distinct_unlisted_values_stay_distinct(tmp_path: Path) -> None:
    write_trial(tmp_path, exception="FooError", extra={"harbor_version": "nightly"})
    write_trial(tmp_path, arm="sub-b", exception="BarError", extra={"harbor_version": "dev"})
    data = load(tmp_path)
    by_arm = {r.arm: r for r in data.records}
    exc = {a: r.provenance["exception_type"] for a, r in by_arm.items()}
    ver = {a: r.grant.derivation.harness_version for a, r in by_arm.items()}
    assert exc == {"sub-a": _unlisted("FooError"), "sub-b": _unlisted("BarError")}
    assert ver == {"sub-a": _unlisted("nightly"), "sub-b": _unlisted("dev")}
    assert any(n.startswith("2 trial(s) carry an unlisted exception_type") for n in data.notes)


@pytest.mark.parametrize("exc", sorted(harbor.EXCEPTION_TYPES))
def test_allowlisted_exception_type_passes_verbatim(tmp_path: Path, exc: str) -> None:
    write_trial(tmp_path, exception=exc)
    (rec,) = load(tmp_path).records
    assert rec.provenance["exception_type"] == exc


def test_exception_vocabulary_holds_the_real_classes() -> None:
    real = {
        "AgentSetupTimeoutError",
        "AgentTimeoutError",
        "EnvironmentStartTimeoutError",
        "NonZeroAgentExitCodeError",
        "RewardFileNotFoundError",
        "VerifierTimeoutError",
        "AttributeError",
        "KeyError",
        "NameError",
        "OSError",
        "RuntimeError",
    }
    assert real <= harbor.EXCEPTION_TYPES


def test_known_harbor_versions_is_empty() -> None:
    """No real trial records a version, so nothing is known to be one."""
    assert not harbor.KNOWN_HARBOR_VERSIONS


@pytest.mark.parametrize("version", ["0.9", "0.9.1", "1234.5678", "2.0rc1", "unrecorded"])
def test_every_recorded_harbor_version_is_unlisted(tmp_path: Path, version: str) -> None:
    write_trial(tmp_path, extra={"harbor_version": version})
    (rec,) = load(tmp_path).records
    assert rec.grant.derivation.harness_version == _unlisted(version)


def test_absent_harbor_version_is_the_unrecorded_sentinel(tmp_path: Path) -> None:
    write_trial(tmp_path)
    (rec,) = load(tmp_path).records
    assert rec.grant.derivation.harness_version == "unrecorded"


@pytest.mark.parametrize("commit", ["f" * 40, "a" * 40, "F" * 40, "f" * 39])
def test_untested_commit_is_unlisted(tmp_path: Path, commit: str) -> None:
    write_trial(tmp_path)
    (rec,) = load(tmp_path, timeouts(commit=commit), allow_untested=True).records
    assert rec.grant.derivation.benchmark_revision == _unlisted(commit)


def test_tested_commit_is_verbatim(tmp_path: Path) -> None:
    write_trial(tmp_path)
    (rec,) = load(tmp_path).records
    assert rec.grant.derivation.benchmark_revision == COMMIT


def test_lone_surrogate_is_hashed_not_raised(tmp_path: Path) -> None:
    """Fix wave 3 item 8 (CX3-9): JSON "\\ud800" parses to a lone surrogate."""
    write_trial(tmp_path, exception="\ud800", extra={"harbor_version": "\ud800"})
    (rec,) = load(tmp_path).records
    assert rec.provenance["exception_type"] == _unlisted("\ud800")
    assert rec.grant.derivation.harness_version == _unlisted("\ud800")


def test_unrecognised_revision_is_not_echoed_in_the_refusal(tmp_path: Path) -> None:
    write_trial(tmp_path)
    with pytest.raises(IngestionError) as info:
        load(tmp_path, timeouts(commit=PLANTED))
    echoed = PLANTED in str(info.value)
    assert not echoed, "the refusal echoed the rejected revision"


def test_legacy_timeout_predicate_keeps_a_bool(tmp_path: Path) -> None:
    """An unlisted exception type that still says Timeout counts as timed out."""
    write_trial(tmp_path, exception="Weird-TimeoutError", agent_sec=2000.0)
    data = load(tmp_path)
    (rec,) = data.records
    assert rec.provenance["exception_type"] == _unlisted("Weird-TimeoutError")
    assert rec.provenance["legacy_timed_out"] == "true"
    assert harbor.legacy(data)["sub-a"]["overran_unstopped"] == 0


# ---------------------------------------------------------------- fix wave 7
# Raw cost and timeout values a binary64 float cannot hold exactly become an
# IngestionIssue on that dimension: never silent rounding, never a raw error.

_B = 2**53


@pytest.mark.parametrize("cost", [_B + 1, 10**400], ids=["2**53+1", "10**400"])
def test_out_of_range_cost_is_an_issue(tmp_path: Path, cost: int) -> None:
    write_trial(tmp_path, cost=cost)
    data = load(tmp_path)
    [rec] = data.records
    assert rec.consumption.cost_usd is None
    [issue] = [i for i in data.issues if "cost_usd" in i.dimensions]
    assert issue.key == rec.key and str(cost) not in issue.message


def test_representable_int_cost_is_kept(tmp_path: Path) -> None:
    write_trial(tmp_path, cost=_B)
    data = load(tmp_path)
    assert data.records[0].consumption.cost_usd == float(_B)
    assert not [i for i in data.issues if "cost_usd" in i.dimensions]


@pytest.mark.parametrize(
    ("where", "value"),
    [
        ("override", _B + 1),
        ("override", 10**400),
        ("multiplier", _B + 1),
        ("base", _B + 1),
    ],
    ids=["override-2**53+1", "override-10**400", "multiplier-2**53+1", "base-2**53+1"],
)
def test_out_of_range_timeout_input_is_an_issue(tmp_path: Path, where: str, value: int) -> None:
    if where == "override":
        write_trial(tmp_path, agent_cfg={"override_timeout_sec": value})
    elif where == "multiplier":
        write_trial(tmp_path, cfg={"agent_timeout_multiplier": value})
    else:
        write_trial(tmp_path)
    tmo = timeouts(alpha=value) if where == "base" else timeouts()
    data = load(tmp_path, tmo)
    [rec] = data.records
    assert rec.grant.limits["time_s"].bound is Bound.UNKNOWN
    [issue] = [i for i in data.issues if "time_s" in i.dimensions]
    assert issue.key == rec.key and str(value) not in issue.message
    certify_runs(data, cfg())  # and it certifies without raising


# ---------------------------------------------------------------- 0.6.1 (#142)
# An applied grant (base x multiplier) a binary64 float cannot hold is an issue
# on time_s, like an out-of-range input; legacy() never raises; and a negative
# config number is fatal whatever its size.


@pytest.mark.parametrize(
    ("base", "mult"),
    [(2**52 + 1, 3), (1e308, 10.0)],
    ids=["int-product-beyond-2**53", "float-product-overflows"],
)
def test_out_of_range_applied_grant_is_an_issue(tmp_path: Path, base: Any, mult: Any) -> None:
    write_trial(tmp_path, cfg={"agent_timeout_multiplier": mult})
    data = load(tmp_path, timeouts(alpha=base))
    [rec] = data.records
    assert rec.grant.limits["time_s"].bound is Bound.UNKNOWN
    [issue] = [i for i in data.issues if "time_s" in i.dimensions]
    assert issue.key == rec.key and "applied" in issue.message
    assert str(base) not in issue.message
    certify_runs(data, cfg())
    assert harbor.legacy(data)["sub-a"]["overran_unstopped"] == 0


@pytest.mark.parametrize("base", [10**400, _B + 1], ids=["10**400", "2**53+1"])
def test_legacy_survives_an_absurd_base(tmp_path: Path, base: int) -> None:
    write_trial(tmp_path, agent_sec=2000.0)
    data = load(tmp_path, timeouts(alpha=base))
    row = harbor.legacy(data)["sub-a"]
    assert row["overran_unstopped"] == 0 and row["beyond_standard"] == 0


@pytest.mark.parametrize("value", [-1, -(_B + 1), -(10**400)], ids=["-1", "-(2**53+1)", "-10**400"])
def test_negative_override_is_fatal_whatever_its_size(tmp_path: Path, value: int) -> None:
    write_trial(tmp_path, agent_cfg={"override_timeout_sec": value})
    with pytest.raises(IngestionError, match="negative") as info:
        load(tmp_path)
    assert str(value) not in str(info.value)

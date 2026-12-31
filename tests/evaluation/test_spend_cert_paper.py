"""The paper's reproduction scripts, on made-up records (no downloads, no network)."""

from __future__ import annotations

import dataclasses
import gzip
import http.client
import io
import json
import urllib.error
from typing import TYPE_CHECKING, Any

import pytest

from agent_contracts.certification import (
    Bound,
    CertificationConfig,
    Consumption,
    IngestionError,
    IngestionResult,
    Limit,
    Stop,
    certify_run,
    certify_runs,
    compare_arms,
    load_records,
)
from evaluation.spend_certification import paper_figures, swebench_fetch, swebench_records
from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_analysis import (
    bootstrap,
    sensitivity,
    swebench_reports,
    tbench_all,
    tbench_timeouts,
)
from tests.certification.conftest import make_record
from tests.evaluation.test_spend_cert_harbor import timeouts, write_trial

if TYPE_CHECKING:
    from pathlib import Path

ENTRY = "20260101_mini-v2.0.0_model-a"
OLD = "20250101_mini-v1.0.0_model-b"


def trajectory(step: Any = 250, cost: Any = 3.0, status: str = "Submitted") -> dict[str, Any]:
    agent = {"step_limit": step, "cost_limit": cost}
    return {"info": {"config": {"agent": agent}, "exit_status": status}, "messages": []}


def write_swebench(data: Path, limits: list[dict[str, Any]]) -> None:
    runs = {
        "a-1": {"cost": 1.0, "api_calls": 10, "resolved": True},
        "a-2": {"cost": 3.2, "api_calls": 90, "resolved": False},
        "a-3": {"cost": 1.0, "api_calls": 10, "resolved": False},
    }
    for entry in (ENTRY, OLD):
        (data / "entries" / entry).mkdir(parents=True)
        (data / "entries" / entry / "per_instance_details.json").write_text(json.dumps(runs))
    (data / "limits.jsonl").write_text("".join(json.dumps(r) + "\n" for r in limits))


def limits_row(iid: str, cost: float = 3.0, status: str = "Submitted") -> dict[str, Any]:
    return {
        "entry": ENTRY,
        "iid": iid,
        "trajectory": "read",
        "step_limit": 250,
        "cost_limit": cost,
        "exit_status": status,
    }


def certified(data: Path, tmp_path: Path) -> dict[str, Any]:
    out = tmp_path / "records.jsonl"
    assert swebench_records.main(["x", str(data), str(out)]) == 0
    loaded = load_records(out)
    report = certify_runs(loaded, CertificationConfig(attempt="last", missing="exclude"))
    return {c.record.run_id: c for c in report.certificates}


def test_swebench_grant_is_each_runs_own(tmp_path: Path) -> None:
    data = tmp_path / "data"
    # a-1 ran under a lower limit than the other runs of its entry
    write_swebench(data, [limits_row("a-1", cost=0.5), limits_row("a-2", status="LimitsExceeded")])
    certs = certified(data, tmp_path)
    assert certs[f"{ENTRY}/a-1"].verdict.value == "violated"
    late = certs[f"{ENTRY}/a-2"]
    assert (late.verdict.value, late.label.value) == ("violated", "stopped late")
    assert [s.dimension for s in late.record.stops] == ["cost_usd"]


def test_swebench_unread_limits_are_unverifiable_never_violated(tmp_path: Path) -> None:
    data = tmp_path / "data"
    old = [
        {"entry": OLD, "iid": "a-1", "trajectory": "read", "exit_status": "Submitted"},
        {"entry": OLD, "iid": "a-2", "trajectory": "not online"},
    ]
    write_swebench(data, [limits_row("a-1"), *old])
    certs = certified(data, tmp_path)
    assert certs[f"{ENTRY}/a-1"].verdict.value == "certified"
    why = [certs[r].record.grant.derivation.inputs["why"] for r in (f"{OLD}/a-1", f"{OLD}/a-2")]
    assert why == ["trajectory records no limits", "trajectory not online"]
    for run in (f"{ENTRY}/a-2", f"{ENTRY}/a-3", f"{OLD}/a-1", f"{OLD}/a-2"):
        assert certs[run].verdict.value == "unverifiable"
        assert certs[run].record.grant.derivation.inputs["grant"] == "unrecorded"


def test_swebench_one_recorded_limit_still_counts(tmp_path: Path) -> None:
    data = tmp_path / "data"
    rows = [limits_row("a-1"), limits_row("a-2")]
    for row in rows:
        del row["step_limit"]
    write_swebench(data, rows)
    certs = certified(data, tmp_path)
    assert certs[f"{ENTRY}/a-1"].verdict.value == "unverifiable"  # calls unknown
    assert certs[f"{ENTRY}/a-2"].verdict.value == "violated"  # $3.2 over $3 stands


def test_limits_are_read_at_their_own_path() -> None:
    real = trajectory(status="LimitsExceeded")
    wrote = json.dumps(trajectory(step=1, cost=99.0))
    info = {"submission": wrote, "cost_limit": 5, **real["info"]}
    decoy = {"other": {"info": {"config": {"agent": {"cost_limit": 5}}}}, "info": info}
    got = swebench_fetch.leading_info(json.dumps({**decoy, "messages": []}, indent=1))
    assert got == info
    assert swebench_records.agent_limits({"info": got}) == {"step_limit": 250, "cost_limit": 3.0}


@pytest.mark.parametrize("text", ["", "[1]", "{}", '{"a": 1}', '{"a" 1}', '{"info"'])
def test_leading_info_of_something_else(text: str) -> None:
    assert swebench_fetch.leading_info(text) is None


def test_leading_info_is_never_cut_off_by_the_range() -> None:
    text = json.dumps(trajectory())
    end = text.index('}, "messages') + 1
    assert all(swebench_fetch.leading_info(text[:n]) is None for n in range(end))
    assert swebench_fetch.leading_info(text[:end]) == trajectory()["info"]


def test_read_run_falls_back_to_the_whole_file(monkeypatch: pytest.MonkeyPatch) -> None:
    body = json.dumps({"messages": ["x" * 2_000_000], **trajectory()}).encode()
    monkeypatch.setattr(swebench_fetch, "get", lambda url, first=None: body[:first])
    row = swebench_fetch.read_run(ENTRY, "a-1")
    assert (row["step_limit"], row["cost_limit"], row["exit_status"]) == (250, 3.0, "Submitted")


def test_read_run_reads_a_compressed_trajectory(monkeypatch: pytest.MonkeyPatch) -> None:
    packed = gzip.compress(json.dumps(trajectory()).encode())
    for body, state in ((packed, "read"), (packed[:-9], "unreadable"), (b"x", "unreadable")):
        monkeypatch.setattr(
            swebench_fetch,
            "get",
            lambda url, first=None, b=body: b if url.endswith(".gz") else None,
        )
        row = swebench_fetch.read_run(ENTRY, "a-1")
        assert row["trajectory"] == state
        assert row.get("cost_limit") == (3.0 if state == "read" else None)


def test_a_compressed_trajectory_is_unpacked_only_up_to_the_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sizes: list[int] = []
    unpack = swebench_fetch.unpack
    monkeypatch.setattr(swebench_fetch, "unpack", lambda p, n: (sizes.append(n), unpack(p, n))[1])
    big = gzip.compress(json.dumps({**trajectory(), "pad": "x" * (3 * 10**6)}).encode())
    huge = gzip.compress(json.dumps({"pad": "x" * (3 * 10**6), **trajectory()}).encode())
    monkeypatch.setattr(swebench_fetch, "MAX_UNPACKED", 2 * 10**6)
    states = []
    for body in (big, huge):
        monkeypatch.setattr(
            swebench_fetch,
            "get",
            lambda url, first=None, b=body: b if url.endswith(".gz") else None,
        )
        states.append(swebench_fetch.read_run(ENTRY, "a-1")["trajectory"])
    assert states == ["read", "unreadable"]
    assert sizes[0] == swebench_fetch.HEADS[0]
    assert max(sizes) == 2 * 10**6 + 1


def test_a_swe_agent_run_is_checked_against_its_own_limits(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    model = {"per_instance_cost_limit": 3.0, "per_instance_call_limit": 250}
    body = {
        "info": {"exit_status": "submitted (exit_cost)", "swe_agent_version": "1.1.0"},
        "replay_config": json.dumps({"agent": {"model": model}}),
    }
    monkeypatch.setattr(
        swebench_fetch,
        "get",
        lambda url, first=None: json.dumps(body).encode() if url.endswith(".traj") else None,
    )
    rows = [swebench_fetch.read_run(OLD, iid) for iid in ("a-1", "a-2")]
    assert (rows[0]["step_limit"], rows[0]["cost_limit"]) == (250, 3.0)
    data = tmp_path / "data"
    write_swebench(data, rows)
    certs = certified(data, tmp_path)
    late = certs[f"{OLD}/a-2"]
    assert (late.verdict.value, late.label.value) == ("violated", "stopped late")
    assert late.record.grant.derivation.harness_version == "swe-agent 1.1.0"
    assert certs[f"{OLD}/a-1"].verdict.value == "certified"


def test_read_run_says_when_a_trajectory_is_missing_or_broken(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = {"entry": ENTRY, "iid": "a-1"}
    for body, state in ((None, "not online"), (b'{"info": {', "unreadable")):
        monkeypatch.setattr(swebench_fetch, "get", lambda url, first=None, b=body: b)
        assert swebench_fetch.read_run(ENTRY, "a-1") == run | {"trajectory": state}


@pytest.mark.parametrize(
    ("report", "want"),
    [
        ({"resolved": True}, True),
        ({"a-1": {"resolved": False}}, False),
        ({"a-1": {"resolved": True}, "a-2": {"resolved": False}}, None),
        ({}, None),
        (None, None),
    ],
)
def test_report_outcome(report: object, want: bool | None) -> None:
    assert swebench_reports.resolved(report) is want


def test_harbor_loads_only_the_named_submissions(tmp_path: Path) -> None:
    for arm in ("sub-a", "sub-b"):
        write_trial(tmp_path, arm=arm)
    data = harbor.load(tmp_path, timeouts(), model="m", submissions=["sub-a"])
    assert {r.arm for r in data.records} == {"sub-a"}
    with pytest.raises(IngestionError, match="not in the data"):
        harbor.load(tmp_path, timeouts(), model="m", submissions=["sub-a", "gone"])


def test_unscored_trial_counts_as_a_failure() -> None:
    records = tuple(
        make_record(run_id=f"{arm}{i}", arm=arm, repeat=str(i), score=score)
        for arm, scores in {"a": (1.0, None), "b": (1.0, 1.0)}.items()
        for i, score in enumerate(scores)
    )
    data = IngestionResult(records=records, issues=(), source_counts={}, adapters={})
    scores = compare_arms(data, paper_figures.tbench_config(data)).c5["original"].scores
    assert scores == {"a": 0.5, "b": 1.0}


def test_bootstrap_ranks_share_a_tie() -> None:
    assert bootstrap.ranks({"a": 0.5, "b": 0.7, "c": 0.5}) == {"a": 2, "b": 1, "c": 2}


def test_stated_limit_reads_only_agent_timeouts() -> None:
    def trial(kind: str, message: str) -> dict[str, Any]:
        return {"exception_info": {"exception_type": kind, "exception_message": message}}

    message = "Agent execution timed out after 900.0 seconds"
    assert tbench_all.stated_limit(trial("AgentTimeoutError", message)) == 900.0
    assert tbench_all.stated_limit(trial("VerifierTimeoutError", message)) is None
    assert tbench_all.stated_limit(trial("AgentTimeoutError", "no number")) is None
    assert tbench_all.stated_limit({"exception_info": None}) is None


def test_violation_list(tmp_path: Path) -> None:
    write_trial(tmp_path, trial="t1", agent_sec=100.0)
    write_trial(tmp_path, trial="t2", agent_sec=1000.0)
    data = harbor.load(tmp_path, timeouts(), model="all")
    rows = tbench_all.violations(certify_runs(data, paper_figures.tbench_config(data)))
    assert [(r["trial"], r["limit_s"], r["excess_s"]) for r in rows] == [("t2", "900", "100.0")]


def test_timeouts_from_task_files(tmp_path: Path) -> None:
    (tmp_path / "alpha").mkdir()
    (tmp_path / "alpha" / "task.toml").write_text(
        '[metadata]\ndifficulty = "medium"\n[agent]\ntimeout_sec = 900.0\n'
    )
    assert tbench_timeouts.read_tasks(tmp_path) == timeouts()["tasks"]


def test_usual_rate_gap() -> None:
    stop = (Stop(dimension="tokens", phase="agent", source_event="cap"),)
    spec = {
        ("ref", "t1"): (1.0, ()),
        ("ref", "t2"): (1.0, ()),
        ("ref", "t3"): (1.0, ()),
        ("low", "t1"): (1.0, ()),
        ("low", "t2"): (0.0, ()),
        ("low", "t3"): (0.0, stop),
    }
    records = tuple(
        make_record(run_id=f"{arm}-{task}", arm=arm, task_id=task, score=score, stops=stops)
        for (arm, task), (score, stops) in spec.items()
    )
    data = IngestionResult(records=records, issues=(), source_counts={}, adapters={})
    # low solves 1 of its 2 unstopped tasks, so its stopped failure is worth 0.5
    assert paper_figures.usual_rate_gap(data, "ref", "low") == (pytest.approx(0.5), 0.5)


def test_usual_rate_gap_uses_the_selected_attempt_only() -> None:
    # low's retry of t2 has no score: the task leaves, its first attempt does not return
    spec = [
        ("ref", "t1", 1, 1.0),
        ("ref", "t2", 1, 1.0),
        ("low", "t1", 1, 0.0),
        ("low", "t2", 1, 1.0),
        ("low", "t2", 2, None),
    ]
    records = tuple(
        make_record(run_id=f"{arm}-{task}-{n}", arm=arm, task_id=task, attempt=n, score=score)
        for arm, task, n, score in spec
    )
    data = IngestionResult(records=records, issues=(), source_counts={}, adapters={})
    assert paper_figures.usual_rate_gap(data, "ref", "low") == (1.0, 0.0)


def _pair(spec: dict[tuple[str, str], tuple[float | None, tuple[Any, ...]]]) -> IngestionResult:
    records = tuple(
        make_record(run_id=f"{arm}-{task}", arm=arm, task_id=task, score=score, stops=stops)
        for (arm, task), (score, stops) in spec.items()
    )
    return IngestionResult(records=records, issues=(), source_counts={}, adapters={})


def test_stop_summary_counts_complete_cases_only() -> None:
    def stop(dimension: str) -> tuple[Any, ...]:
        return (Stop(dimension=dimension, phase="agent", source_event="cap"),)

    data = _pair(
        {
            ("ref", "t1"): (1.0, ()),
            ("ref", "t2"): (1.0, ()),
            ("ref", "t3"): (None, ()),
            ("low", "t1"): (0.0, stop("tool_invocations")),
            ("low", "t2"): (1.0, stop("unknown")),
            ("low", "t3"): (0.0, stop("tool_invocations")),  # ref has no score here
        }
    )
    text = paper_figures.stop_summary(data, "low")
    assert text.startswith("low: 2 of 2 stopped {'tool_invocations': 1, 'unknown': 1}, 1 failed")
    assert paper_figures.stop_summary(data, "ref") == "ref: 0 of 2 stopped"


def test_gap_interval_brackets_the_gap() -> None:
    spec: dict[tuple[str, str], tuple[float | None, tuple[Any, ...]]] = {}
    for i in range(40):
        spec[("ref", f"t{i}")] = (1.0, ())
        spec[("low", f"t{i}")] = (float(i % 2), ())
    low, high = paper_figures.gap_interval(_pair(spec), "ref", "low")
    assert 0.3 < low < 0.5 < high < 0.7


def test_token_overspend_is_a_share_of_the_allocation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    over = Consumption(tokens=1500, cost_usd=0.1, tool_invocations=1, iterations=1, elapsed_s=1.0)
    paper_figures.print_token_overspend([certify_run(make_record(consumption=over))])
    paper_figures.print_token_overspend([])
    assert (
        capsys.readouterr().out == "- tokens over the allocation: 1, median 50%, range 50% to 50%\n"
    )


def test_middle_estimate(tmp_path: Path) -> None:
    stop = (Stop(dimension="time_s", phase="agent", source_event="timeout"),)
    grant = make_record().grant
    limit = grant.limits["time_s"].value

    def run(arm: str, n: int, score: float, used: float | None, stops: Any = ()) -> Any:
        return make_record(
            run_id=f"{arm}-{n}",
            arm=arm,
            task_id="t",
            repeat=str(n),
            score=score,
            stops=stops,
            consumption=Consumption(
                tokens=1, cost_usd=0.1, tool_invocations=1, iterations=1, elapsed_s=used
            ),
            grant=dataclasses.replace(
                grant, limits={**grant.limits, "time_s": Limit(bound=Bound.FINITE, value=limit * 9)}
            )
            if arm == "top"
            else grant,
            standard_grant=grant,
        )

    records = (
        run("top", 1, 1.0, 1.0),
        run("top", 2, 1.0, limit * 3),
        run("other", 1, 1.0, limit, stop),
        run("other", 2, 0.0, limit, stop),
        run("other", 3, 0.5, 1.0, (Stop(dimension="time_s", phase="verifier", source_event="t"),)),
        run("blank", 1, 1.0, None, stop),  # times cannot be checked: left out of the rate
    )
    data = IngestionResult(records=records, issues=(), source_counts={}, adapters={})
    got = sensitivity.middle_estimate(data, top="top", tau=0.0)
    assert (got["stopped"], got["solved"], got["checkable"]) == (2, 1, 2)
    # one clean solve, plus one over-limit trial worth 1/2: (1 + 0.5) / 2
    assert got["score"] == pytest.approx(0.75)
    assert got["rank"] == 2 and got["checkable_ranks"] == (1, 1)


def test_dabstep_row_names_the_arm_that_leads() -> None:
    scores = {("contract", "t1"): 0.0, ("manual_prompt", "t1"): 1.0}
    records = tuple(
        make_record(run_id=arm, arm=arm, task_id=task, score=score)
        for (arm, task), score in scores.items()
    )
    data = IngestionResult(records=records, issues=(), source_counts={}, adapters={})
    row = paper_figures.dabstep_row(data, "contract", "manual_prompt")
    assert row == "manual_prompt | 1.0000 | 1.0000 | 1.0000 (rate 0.0000)"


def test_dollars_over_skips_runs_over_on_calls_alone() -> None:
    over_calls = Consumption(tokens=1, tool_invocations=1, iterations=11, elapsed_s=1.0)
    over_cost = Consumption(
        tokens=1, cost_usd=1.25, tool_invocations=1, iterations=1, elapsed_s=1.0
    )
    certs = [certify_run(make_record(consumption=c)) for c in (over_calls, over_cost)]
    assert [c.verdict.value for c in certs] == ["violated", "violated"]
    assert paper_figures.dollars_over(certs) == [0.25]


def test_run_totals_skip_a_run_without_a_recorded_total(
    capsys: pytest.CaptureFixture[str],
) -> None:
    no_total = Consumption(cost_usd=2.0, tool_invocations=1, iterations=1, elapsed_s=1.0)
    half = Consumption(tokens=500, cost_usd=2.0, tool_invocations=1, iterations=1, elapsed_s=1.0)
    paper_figures.print_run_totals([certify_run(make_record(consumption=no_total))])
    paper_figures.print_run_totals(
        [certify_run(make_record(consumption=c)) for c in (no_total, half)]
    )
    first, second = capsys.readouterr().out.splitlines()
    assert "1 without a recorded total" in first
    assert "largest total 50%" in second and "1 without a recorded total" in second


def answer(monkeypatch: pytest.MonkeyPatch, *results: Any) -> list[str]:
    """Make urlopen give these results in turn; returns the URLs asked for."""
    asked: list[str] = []
    queue = list(results)

    def urlopen(request: Any, timeout: float) -> Any:
        asked.append(request.full_url)
        result = queue.pop(0)
        if isinstance(result, int):
            raise urllib.error.HTTPError(
                request.full_url, result, "", http.client.HTTPMessage(), None
            )
        return result

    monkeypatch.setattr(swebench_fetch.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(swebench_fetch.time, "sleep", lambda s: None)
    return asked


class Dropped(io.BytesIO):
    def read(self, *args: Any) -> bytes:
        raise http.client.IncompleteRead(b"half")


def test_get_takes_only_404_as_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    answer(monkeypatch, 404)
    assert swebench_fetch.get("https://example.org/x") is None
    asked = answer(monkeypatch, *[403] * 5)
    with pytest.raises(SystemExit, match="HTTP 403"):
        swebench_fetch.get("https://api.github.com/x")
    assert len(asked) == 5


def test_get_retries_a_dropped_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    answer(monkeypatch, Dropped(), io.BytesIO(b"whole"))
    assert swebench_fetch.get("https://example.org/x") == b"whole"


def test_a_missing_entry_listing_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(swebench_fetch, "get", lambda url, first=None: None)
    with pytest.raises(SystemExit, match="no mini-SWE-agent entries"):
        swebench_fetch.fetch_entries(tmp_path)


def test_save_leaves_no_partial_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    path = tmp_path / "new" / "x.json"
    swebench_fetch.save(path, b"{}")
    assert path.read_bytes() == b"{}"

    def full_disk(self: Any, body: bytes) -> int:
        with self.open("wb") as fh:
            fh.write(body[:1])
        raise OSError("disk full")

    monkeypatch.setattr(type(path), "write_bytes", full_disk)
    with pytest.raises(OSError, match="disk full"):
        swebench_fetch.save(tmp_path / "y.json", b"{}")
    assert not (tmp_path / "y.json").exists()

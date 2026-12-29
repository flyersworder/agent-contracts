"""The arm that analyses its bought data with code before each purchase."""

from __future__ import annotations

import contextlib
import json
import re
import subprocess
from typing import TYPE_CHECKING

import pandas as pd
import pytest

from agent_contracts.integrations.causalchamber import create_contracted_chamber_agent
from evaluation.chamber_pipeline import data_analyst, data_analyst_audit
from evaluation.chamber_pipeline.agents import llm_pc_goal_agent, team_agents
from evaluation.chamber_pipeline.data_analyst import (
    ANALYST_MARKER,
    MAX_CODE_RUNS,
    MAX_REMINDERS,
    REPORT_CHARS,
    build_analyst_prompt,
    build_goal_analyst_prompt,
    clip,
    data_analyst_agent,
    data_analyst_goal_agent,
    planner_analyst_agents,
    systemd_runner,
)
from evaluation.chamber_pipeline.llm_planner import (
    CALL_KIND_MARKERS,
    MESSAGE_CHARS,
    NEUTRAL_NOTE,
    SCORING_GOAL,
    build_goal_select_prompt,
    build_select_prompt,
    call_kind,
)

from .conftest import RecordingLLM as FakeLLM

if TYPE_CHECKING:
    from pathlib import Path

CODE = "```python\nprint(1)\n```"


class FakeRunner:
    """Records programs and what the workspace held when each one ran."""

    def __init__(self, output: str = "1", notes: str | None = None) -> None:
        self.output, self.notes = output, notes
        self.programs: list[str] = []
        self.files: list[list[str]] = []
        self.columns: list[str] = []

    def __call__(self, cell: Path, code: str) -> str:
        if "ready" in code:
            return "ready"
        self.programs.append(code)
        tables = sorted((cell / "data").iterdir())
        self.files.append([t.name for t in tables])
        if tables:
            self.columns = list(pd.read_csv(tables[-1], nrows=1).columns)
        if self.notes is not None:
            (cell / "work" / "notes.md").write_text(self.notes)
        return self.output


def menu_of(messages: list[dict[str, str]]) -> list[str]:
    lines = messages[1]["content"].split("Menu:\n", 1)[1].splitlines()
    return [line.split(". ", 1)[-1].strip() for line in lines if line.strip()]


def run(chamber: str, k: int, responder, runner: FakeRunner, tmp_path: Path, monkeypatch):
    monkeypatch.setenv(data_analyst.TRACE_ENV, str(tmp_path))
    adapter = create_contracted_chamber_agent(chamber=chamber, intervention_budget=k)
    llm = FakeLLM(responder=responder)
    adj = data_analyst_agent(adapter, "x/test-model", llm=llm, runner=runner, seed=7)
    spent = [e["data"]["experiment_name"] for e in adapter.events if e["type"] == "tool_use"]
    trace = [
        json.loads(line)
        for line in (tmp_path / f"data_analyst-test-model-{chamber}-k{k}-s7.jsonl")
        .read_text()
        .splitlines()
    ]
    return adapter, llm, adj, spent, trace


def analyse_then_pick(_idx: int, messages: list[dict[str, str]]) -> str:
    """One program per purchase once there is data, then the third menu entry."""
    if len(messages) == 2 and "(none yet)" not in messages[1]["content"]:
        return CODE
    menu = menu_of(messages)
    return f"{menu[0]} looks weaker.\nSELECT: {menu[2]}"


@pytest.mark.parametrize("chamber", ["lt", "wt"])
def test_code_runs_on_the_data_bought_so_far_and_the_budget_is_exact(
    chamber: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = FakeRunner(output="RESULT-42", notes="red moves ir_1")
    adapter, llm, adj, spent, trace = run(
        chamber, 4, analyse_then_pick, runner, tmp_path, monkeypatch
    )
    truth = adapter.ground_truth()
    assert len(spent) == len(set(spent)) == 4 and adj.shape == truth.shape
    # Purchases 2-4 each ran one program, on exactly the tables bought by then.
    assert [len(f) for f in runner.files] == [1, 2, 3]
    assert runner.files[-1] == [f"{i:02d}_{n}.csv" for i, n in enumerate(spent[:3], 1)]
    # Measured variables only: no bookkeeping column reaches the agent.
    assert runner.columns == list(truth.index)
    assert "RESULT-42" in llm.calls[2]["messages"][-1]["content"]
    # Notes survive into the next purchase; the conversation does not.
    third = llm.calls[3]["messages"]
    assert len(third) == 2 and "red moves ir_1" in third[1]["content"]
    assert [t["event"] for t in trace].count("run") == 3
    assert not any(t["event"] == "fallback" for t in trace)


def test_the_select_line_wins_over_other_names_in_the_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        ranked = sorted(menu_of(messages), key=len)
        seen.append(ranked[0])
        return f"I weighed {ranked[-1]} first.\n**SELECT: `{ranked[0]}`**"

    *_, spent, _ = run("lt", 3, responder, FakeRunner(), tmp_path, monkeypatch)
    assert spent == seen


def test_an_agent_that_never_stops_coding_is_cut_off_and_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = FakeRunner()
    _, llm, _, spent, trace = run("lt", 2, lambda *_: CODE, runner, tmp_path, monkeypatch)
    assert len(spent) == 2
    assert len(runner.programs) == 2 * (MAX_CODE_RUNS + 1)  # one more, to save notes
    assert len(llm.calls) == 2 * (MAX_CODE_RUNS + 1 + MAX_REMINDERS + 1)
    assert [t["event"] for t in trace].count("fallback") == 2


def test_every_program_in_a_reply_is_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    two = "```python\na = 1\n```\nWait, print it.\n```python\nprint(a)\n```"

    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        return two if len(messages) == 2 else f"SELECT: {menu_of(messages)[0]}"

    runner = FakeRunner()
    run("lt", 1, responder, runner, tmp_path, monkeypatch)
    assert len(runner.programs) == 1
    assert "a = 1" in runner.programs[0] and "print(a)" in runner.programs[0]


def test_a_sandbox_that_cannot_rewrite_files_stops_the_cell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(data_analyst.TRACE_ENV, str(tmp_path))
    adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=1)
    outputs = iter(["ready", "PermissionError: [Errno 13]"])
    with pytest.raises(RuntimeError, match="Permission"):
        data_analyst_agent(adapter, llm=FakeLLM(lambda *_: CODE), runner=lambda *_: next(outputs))


@pytest.mark.parametrize("tag", ["code", "python"])
def test_code_tags_are_read_as_a_program(
    tag: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        first = len(messages) == 2
        return f"<{tag}>\nprint(5)\n</{tag}>" if first else f"SELECT: {menu_of(messages)[0]}"

    runner = FakeRunner()
    run("lt", 1, responder, runner, tmp_path, monkeypatch)
    assert [p.strip() for p in runner.programs] == ["print(5)"]


def test_a_pick_that_is_not_on_the_menu_is_asked_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        if len(messages) == 2:
            return "SELECT: uniform_no_such_thing"
        return f"SELECT: {menu_of(messages[:2])[3]}"

    _, llm, _, spent, trace = run("lt", 1, responder, FakeRunner(), tmp_path, monkeypatch)
    assert spent == [menu_of(llm.calls[0]["messages"])[3]]
    assert [t["event"] for t in trace].count("fallback") == 0
    assert [t.get("invalid_pick") for t in trace if t["event"] == "reminder"] == [
        "uniform_no_such_thing"
    ]


def test_a_pick_that_stays_invalid_is_recorded_as_a_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, _, spent, trace = run(
        "lt", 1, lambda *_: "SELECT: uniform_no_such_thing", FakeRunner(), tmp_path, monkeypatch
    )
    assert len(spent) == 1
    events = [t["event"] for t in trace]
    assert events.count("reminder") == data_analyst.MAX_REMINDERS and events.count("fallback") == 1


def test_the_agent_is_told_how_much_of_its_notes_it_will_see() -> None:
    system = build_analyst_prompt(["uniform_a"], 1, None, None)[0]["content"]
    assert f"up to {data_analyst.NOTES_CHARS} characters" in system


def test_an_empty_reply_is_explained(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        return "" if len(messages) == 2 else f"SELECT: {menu_of(messages)[0]}"

    _, llm, _, spent, _ = run("lt", 1, responder, FakeRunner(), tmp_path, monkeypatch)
    assert len(spent) == 1
    assert "reasoning is not visible" in llm.calls[1]["messages"][-1]["content"]


def test_the_goal_is_worded_as_in_the_loop() -> None:
    loop = build_select_prompt(["uniform_a"], 1, None)[0]["content"]
    analyst = build_analyst_prompt(["uniform_a"], 1, None, None)[0]["content"]
    shared = loop.replace(", using only the experiment names", "")
    assert shared != loop and analyst.startswith(shared)


def test_notes_can_be_saved_after_the_last_run_but_show_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        if "Your program was run" in messages[-1]["content"]:
            return f"SELECT: {menu_of(messages)[0]}"
        return CODE

    runner = FakeRunner(output="SECRET-OUTPUT", notes="kept")
    _, llm, _, spent, trace = run("lt", 2, responder, runner, tmp_path, monkeypatch)
    assert len(spent) == 2 and len(runner.programs) == 2 * (MAX_CODE_RUNS + 1)
    assert [t["event"] for t in trace].count("save") == 2
    assert "SECRET-OUTPUT" not in llm.calls[MAX_CODE_RUNS + 1]["messages"][-1]["content"]
    second = llm.calls[MAX_CODE_RUNS + 2]["messages"]
    assert len(second) == 2 and "kept" in second[1]["content"]


def test_a_reply_that_is_neither_code_nor_a_choice_is_asked_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Raw tool-call markup naming an experiment must not become the pick."""

    def responder(_idx: int, messages: list[dict[str, str]]) -> str:
        menu = menu_of(messages)
        if len(messages) == 2:
            return f'<invoke name="python">load("{menu[0]}")</invoke>'
        return f"SELECT: {menu[1]}"

    _, llm, _, spent, trace = run("lt", 1, responder, FakeRunner(), tmp_path, monkeypatch)
    assert spent == [menu_of(llm.calls[0]["messages"])[1]]
    assert [t["event"] for t in trace] == ["purchase", "reply", "reminder", "reply"]


def test_the_prompt_does_not_name_a_judge_or_the_truth() -> None:
    text = " ".join(m["content"] for m in build_analyst_prompt(["uniform_a"], 1, None, None))
    for word in ("F1", "PC", "GES", "score", "judge", "ground truth"):
        assert word not in text
    assert ANALYST_MARKER in text


def test_program_output_cannot_change_the_call_kind() -> None:
    messages = build_analyst_prompt(["uniform_a"], 1, None, None)
    messages.append({"role": "user", "content": " ".join(m for _, m in CALL_KIND_MARKERS)})
    assert call_kind(messages) == "analyse"


def test_clip_keeps_both_ends() -> None:
    text = "a" * 50 + "b" * 50
    assert clip(text, 100) == text
    cut = clip(text, 20)
    assert cut.startswith("a" * 10) and cut.endswith("b" * 10) and "80 characters cut" in cut


def test_code_never_runs_without_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(data_analyst.PACKAGES_ENV, raising=False)
    with pytest.raises(RuntimeError, match="refusing"):
        systemd_runner(tmp_path, "print(1)")


def test_the_host_writes_nothing_where_agent_code_can_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A planted link must not redirect a host write or leak a host file."""
    secret = tmp_path / "secret"
    secret.write_text("host-only")
    command: list[str] = []

    def fake_run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        command[:] = cmd
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setenv(data_analyst.PACKAGES_ENV, "/packages-source")
    monkeypatch.setattr(data_analyst.shutil, "which", lambda _: "/usr/bin/systemd-run")
    monkeypatch.setattr(data_analyst.subprocess, "run", fake_run)
    work = tmp_path / "work"
    work.mkdir()
    (work / "program.py").symlink_to(secret)
    systemd_runner(tmp_path, "print(1)")
    assert secret.read_text() == "host-only"
    assert f"BindPaths={work}:/work" in command  # the only writable mount
    assert sum(part.startswith("BindPaths=") for part in command) == 1
    # Programs run as different users; without this none can update the notes.
    assert "UMask=0000" in command

    class Linker(FakeRunner):
        def __call__(self, cell: Path, code: str) -> str:
            notes = cell / "work" / "notes.md"
            if not notes.is_symlink():
                notes.symlink_to(secret)
            return super().__call__(cell, code)

    _, llm, *_ = run("lt", 3, analyse_then_pick, Linker(), tmp_path / "traces", monkeypatch)
    assert not any("host-only" in m["content"] for c in llm.calls for m in c["messages"])


def test_a_broken_sandbox_stops_the_cell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(data_analyst.TRACE_ENV, str(tmp_path))
    adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=1)
    with pytest.raises(RuntimeError, match="not usable"):
        data_analyst_agent(adapter, llm=FakeLLM(lambda *_: CODE), runner=lambda *_: "Traceback")


def test_the_goal_arms_differ_from_theirs_only_by_the_same_paragraph() -> None:
    menu = ["uniform_a", "uniform_b"]
    pairs = [
        (build_select_prompt(menu, 3, ["x"]), build_goal_select_prompt(menu, 3, ["x"])),
        (build_analyst_prompt(menu, 3, ["x"], "n"), build_goal_analyst_prompt(menu, 3, ["x"], "n")),
    ]
    for plain, goal in pairs:
        assert goal[1] == plain[1]
        assert goal[0]["content"].replace(f"\n\n{SCORING_GOAL}", "") == plain[0]["content"]
        assert goal[0]["content"].split("\n\n")[1] == SCORING_GOAL


def test_the_goal_names_no_estimator_and_no_strategy() -> None:
    assert not re.search(
        r"\b(PC|GES|score-based|independence|cover|coverage|variety|strong|weak)\b", SCORING_GOAL
    )


def test_the_goal_arm_sees_the_goal_and_keeps_its_own_trace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(data_analyst.TRACE_ENV, str(tmp_path))
    for agent in (data_analyst_agent, data_analyst_goal_agent):
        adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=2)
        llm = FakeLLM(responder=analyse_then_pick)
        agent(adapter, "x/test-model", llm=llm, runner=FakeRunner(), seed=7)
        told = [SCORING_GOAL in c["messages"][0]["content"] for c in llm.calls]
        assert told and all(t is (agent is data_analyst_goal_agent) for t in told)
    assert {p.name for p in tmp_path.iterdir()} == {
        "data_analyst-test-model-lt-k2-s7.jsonl",
        "data_analyst_goal-test-model-lt-k2-s7.jsonl",
    }


def test_the_goal_loop_sees_the_goal_and_spends_the_same_budget() -> None:
    adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=3)
    llm = FakeLLM(responder=lambda _i, messages: menu_of(messages)[0])
    llm_pc_goal_agent(adapter, "x/test-model", llm=llm, seed=7)
    spent = [e for e in adapter.events if e["type"] == "tool_use"]
    assert len(spent) == len(llm.calls) == 3
    assert all(SCORING_GOAL in c["messages"][0]["content"] for c in llm.calls)


@pytest.mark.parametrize("fence", ["```python\n{}\n```", "<python>{}</python>", "<code>{}</code>"])
def test_the_audit_flags_a_program_however_it_is_wrapped(
    fence: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = "import subprocess"

    def reply(_i: int, messages: list[dict[str, str]]) -> str:
        return fence.format(bad) if len(messages) == 2 else f"SELECT: {menu_of(messages)[0]}"

    _, _, _, spent, trace = run("lt", 2, reply, FakeRunner(), tmp_path, monkeypatch)
    assert [t["program"].strip() for t in trace if t["event"] == "run"] == [bad, bad]
    records = tmp_path / "records.json"
    records.write_text(
        json.dumps(
            {
                "seed": 7,
                "agent_name": "data_analyst",
                "model_id": "x/test-model",
                "budget_k": 2,
                "chosen_experiments": ",".join(spent),
            }
        )
    )
    data_analyst_audit.main(str(tmp_path), str(records))
    printed = capsys.readouterr().out
    assert "PROBLEMS 0" in printed  # the budget comes from the record
    assert "system: import subprocess" in printed.replace("<python>", "").replace("<code>", "")
    assert "'runs': 2" in printed


def run_team(responder, runner: FakeRunner, tmp_path: Path, monkeypatch, k: int = 3):
    monkeypatch.setenv(data_analyst.TRACE_ENV, str(tmp_path))
    adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=k)
    llm = FakeLLM(responder=responder)
    planner_analyst_agents(adapter, "x/test-model", llm=llm, runner=runner, seed=7)
    spent = [e["data"]["experiment_name"] for e in adapter.events if e["type"] == "tool_use"]
    trace = (tmp_path / f"planner_analyst_goal-test-model-lt-k{k}-s7.jsonl").read_text()
    return llm, spent, [json.loads(line) for line in trace.splitlines()]


def is_analyst(messages: list[dict[str, str]]) -> bool:
    return ANALYST_MARKER in messages[0]["content"]


def test_the_analyst_reports_and_only_the_planner_buys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def respond(_i: int, messages: list[dict[str, str]]) -> str:
        if is_analyst(messages):
            # Names an experiment, which must not count as a purchase.
            return CODE if len(messages) == 2 else f"REPORT:\n{menu_of(messages)[0]} is weak.\nEND"
        return f"SELECT: {menu_of(messages)[1]}\nMESSAGE: check {menu_of(messages)[1]} next"

    runner = FakeRunner(notes="red moves ir_1")
    llm, spent, trace = run_team(respond, runner, tmp_path, monkeypatch)
    assert len(set(spent)) == 3
    planner = [c["messages"] for c in llm.calls if not is_analyst(c["messages"])]
    analyst = [c["messages"] for c in llm.calls if is_analyst(c["messages"])]
    # One planner call per purchase; the analyst starts once there is data.
    assert len(planner) == 3 and len(analyst) == 4
    assert spent == [menu_of(m)[1] for m in planner]
    assert "(no data bought yet)" in planner[0][1]["content"]
    # The whole report reaches the planner, and both see every purchase.
    assert "is weak.\nEND" in planner[2][1]["content"]
    for messages in (planner[2], analyst[-1]):
        assert all(name in messages[1]["content"] for name in spent[:2])
        assert SCORING_GOAL in messages[0]["content"]
        assert set(menu_of(planner[2])[:-1]) >= set(menu_of(messages)[:-1])
        assert not set(spent[:2]) & set(menu_of(messages))
    assert "red moves ir_1" in analyst[-1][1]["content"]
    # And the planner's message reaches the analyst, and itself next time.
    for later, (n, name) in ((analyst[0], (0, spent[0])), (analyst[-1], (1, spent[1]))):
        assert f"{data_analyst.PARTNER_MESSAGE}\ncheck {name} next" in later[1]["content"], n
    assert f"Your last message to your partner:\ncheck {spent[1]} next" in planner[2][1]["content"]
    # The planner never sees the data or the notes.
    assert all("red moves ir_1" not in m[1]["content"] for m in planner)
    assert [len(f) for f in runner.files] == [1, 2]
    events = [t["event"] for t in trace]
    assert events.count("report") == 2 and events.count("pick") == 3 and "fallback" not in events


def test_a_long_report_is_cut_and_a_missing_one_is_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def respond(_i: int, messages: list[dict[str, str]]) -> str:
        if not is_analyst(messages):
            return f"SELECT: {menu_of(messages)[0]}"
        return "REPORT: " + "x" * 9000

    llm, _, trace = run_team(respond, FakeRunner(), tmp_path, monkeypatch, k=2)
    (report,) = [t["text"] for t in trace if t["event"] == "report"]
    assert REPORT_CHARS <= len(report) < REPORT_CHARS + 60
    llm, _, trace = run_team(
        lambda _i, m: "" if is_analyst(m) else f"SELECT: {menu_of(m)[0]}",
        FakeRunner(),
        tmp_path,
        monkeypatch,
        k=2,
    )
    assert "(no report)" in llm.calls[-1]["messages"][1]["content"]
    assert [t["event"] for t in trace].count("reminder") == MAX_REMINDERS


def test_a_bad_planner_reply_is_a_recorded_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, spent, trace = run_team(
        lambda _i, m: "REPORT: ok" if is_analyst(m) else "none", FakeRunner(), tmp_path, monkeypatch
    )
    assert len(set(spent)) == 3
    assert [t["event"] for t in trace].count("fallback") == 3


@pytest.mark.parametrize("note", [None, SCORING_GOAL])
def test_the_team_note_reaches_every_planning_call_and_changes_nothing_else(note) -> None:
    def respond(_i: int, messages: list[dict[str, str]]) -> str:
        text = messages[-1]["content"]
        return menu_of(messages)[0] if "Remaining budget" in text else "nothing"

    adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=4)
    adapter.as_node = lambda _name: contextlib.nullcontext()  # no graph in this test
    llm = FakeLLM(responder=respond)
    team_agents(adapter, "x/m", llm=llm, seed=7, scout_a_budget=2, scout_b_budget=2, note=note)
    kinds = [call_kind(c["messages"]) for c in llm.calls]
    assert kinds == ["negotiate_propose"] * 2 + ["negotiate_revise"] * 2 + ["select"] * 4 + [
        "reconcile"
    ]
    told = [SCORING_GOAL in c["messages"][0]["content"] for c in llm.calls]
    assert told == [note is not None] * 8 + [False]


def test_the_neutral_note_is_as_long_as_the_goal_and_says_nothing_about_scoring() -> None:
    assert abs(len(NEUTRAL_NOTE) - len(SCORING_GOAL)) < 0.1 * len(SCORING_GOAL)
    assert not re.search(
        r"\b(pool|graph|scor|F1|causal|edge|algorithm|variable|estimat)", NEUTRAL_NOTE
    )


def test_a_fenced_answer_is_an_answer_and_not_a_program(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def respond(_i: int, messages: list[dict[str, str]]) -> str:
        if is_analyst(messages):
            return "Done.\n```\nREPORT: red moves ir_1\n```"
        return f"SELECT: {menu_of(messages)[0]}"

    runner = FakeRunner()
    _, _, trace = run_team(respond, runner, tmp_path, monkeypatch, k=2)
    kept = [t for t in trace if t["event"] != "planner_reply"]
    assert [t["event"] for t in kept] == ["pick", "purchase", "reply", "report", "pick"]
    assert kept[3]["text"] == "red moves ir_1"


REPORT, SELECT = data_analyst._REPORT, data_analyst._SELECT


@pytest.mark.parametrize(
    ("text", "final", "programs", "answer"),
    [
        ("REPORT: shifts\n```\nred 4.2\n```\nBuy blue.", REPORT, [], "Buy blue."),
        ("```python\nx = 1\n```\nREPORT: later", REPORT, ["x = 1\n"], "later"),
        ("REPORT: later\n```python\nx = 1\n```", REPORT, ["x = 1\n"], "later"),
        # A comment or a string in a program is not the report.
        ("```python\nx = 1\n# REPORT: shifts\n```", REPORT, ["x = 1\n# REPORT: shifts\n"], None),
        ("```python\n# REPORT: shifts\nx = 1\n```", REPORT, ["# REPORT: shifts\nx = 1\n"], None),
        ("```\nx = 1\n```\nREPORT: later", REPORT, ["x = 1\n"], "later"),
        ("```\nSELECT: uniform_red_mid\n```", SELECT, [], "uniform_red_mid"),
        ('```python\ns = """\nSELECT: a\n"""\n```', SELECT, ['s = """\nSELECT: a\n"""\n'], None),
    ],
)
def test_programs_and_answers_are_told_apart(text, final, programs, answer) -> None:
    got, prose = data_analyst.split_reply(text, final)
    assert got == programs
    found = final.findall(prose)
    assert (answer in found[-1]) if answer else not found


@pytest.mark.parametrize(
    "reply",
    [
        "SELECT: {0} MESSAGE: chosen over {1}, check ir_1",
        "**SELECT:** {0}\n**MESSAGE:** chosen over {1}, check ir_1",
        "SELECT: {0} (not {1})\nMESSAGE: chosen over {1}, check ir_1",
        "MESSAGE: chosen over {1}, check ir_1\nSELECT: {0}",
    ],
)
def test_the_planner_buys_what_it_selected_not_what_it_mentioned(reply: str) -> None:
    pair = "uniform_red_mid", "uniform_red_strong"
    planner = data_analyst._MessagingPlanner(
        lambda **_: {"choices": [{"message": {"content": reply.format(*pair)}}]}, lambda **_: None
    )
    prompt = "Menu:\n" + "\n".join(pair) + "\nReply in this form:"
    answer = planner(messages=[{"role": "user", "content": prompt}])
    assert answer["choices"][0]["message"]["content"] == pair[0]
    assert planner.message == f"chosen over {pair[1]}, check ir_1"


def test_a_name_the_shared_parser_rejects_is_asked_again(tmp_path: Path) -> None:
    replies = iter(["SELECT: 03_uniform_red_mid", "SELECT: uniform_red_mid"])
    seen: list[str] = []
    llm = data_analyst._AnalysingLLM(
        lambda **_: {"choices": [{"message": {"content": next(replies)}}]},
        FakeRunner(),
        tmp_path,
        lambda **e: seen.append(e["event"]),
    )
    answer = llm(
        messages=[{"role": "user", "content": "Menu:\nuniform_red_mid\nuniform_red_strong"}]
    )
    assert answer["choices"][0]["message"]["content"] == "uniform_red_mid"
    assert "reminder" in seen


def test_a_program_that_outlives_the_sandbox_call_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def hang(command, **kwargs):
        assert "TimeoutStopSec=5" in command
        raise data_analyst.subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setenv(data_analyst.PACKAGES_ENV, "/packages")
    monkeypatch.setattr(data_analyst.shutil, "which", lambda _name: "/usr/bin/systemd-run")
    monkeypatch.setattr(data_analyst.subprocess, "run", hang)
    assert "exit code timeout" in systemd_runner(tmp_path, "while True: pass")


def test_the_audit_reads_the_two_agent_arm_and_one_model_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def respond(_i: int, messages: list[dict[str, str]]) -> str:
        return (
            "REPORT: ok"
            if is_analyst(messages)
            else f"SELECT: {menu_of(messages)[1]}\nMESSAGE: why"
        )

    _, spent, _ = run_team(respond, FakeRunner(), tmp_path, monkeypatch, k=30)
    record = {
        "agent_name": "planner_analyst_goal",
        "seed": 7,
        "model_id": "x/test-model",
        "budget_k": 30,
        "chosen_experiments": ",".join(spent),
    }
    records = tmp_path / "records"
    records.write_text(json.dumps(record))
    trace = tmp_path / "planner_analyst_goal-test-model-lt-k30-s7.jsonl"
    # The same seed under another model must be left out.
    (tmp_path / "planner_analyst_goal-other-lt-k30-s7.jsonl").write_text(trace.read_text())
    data_analyst_audit.main(str(tmp_path), str(records), "planner_analyst_goal")
    out = capsys.readouterr().out
    assert "PROBLEMS 0" in out and "'purchases': 30" in out
    record["chosen_experiments"] = ",".join([*spent[:-2], spent[-1], spent[-2]])
    records.write_text(json.dumps(record))
    data_analyst_audit.main(str(tmp_path), str(records), "planner_analyst_goal")
    assert "PROBLEMS 0" not in capsys.readouterr().out


def test_the_planner_is_asked_again_and_its_message_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def respond(_i: int, messages: list[dict[str, str]]) -> str:
        if is_analyst(messages):
            return "REPORT: ok"
        if len(messages) == 2:
            return "SELECT: nothing_here\nMESSAGE: dropped"
        # The message first, and longer than the analyst is shown.
        name = menu_of(messages[:2])[0]
        return f"MESSAGE: kept {'y' * 900}\nSELECT: {name}"

    llm, spent, trace = run_team(respond, FakeRunner(), tmp_path, monkeypatch, k=2)
    events = [t["event"] for t in trace]
    assert len(set(spent)) == 2
    assert events.count("planner_reminder") == 2 and "fallback" not in events
    (analyst,) = [c["messages"][1]["content"] for c in llm.calls if is_analyst(c["messages"])]
    said = analyst.partition("Bought so far")[0]
    assert "kept yyy" in said and "dropped" not in said and "SELECT" not in said
    assert len(said) < MESSAGE_CHARS + 150

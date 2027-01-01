"""The loop, with the bought data on disk and Python to analyse it.

Every other arm picks from experiment names, at most with a summary of the
data. This one holds the full table of every experiment it has bought and may
run code on them before each purchase. Budget, menu, fallback and final
inference are the loop's: `_llm_select_loop` runs unchanged, and one of its
"calls" becomes a short dialogue of code and output that ends in a name.

The agent is told the goal, never which estimator will judge its purchases.

Model-written code runs only through a `CodeRunner`. The production one is a
transient systemd unit with no network, no home directories (so no API key and
no chamber package, whose files hold the true graph) and a memory cap; without
systemd the arm refuses to start. Every prompt, reply, program and output is
written to a trace file.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .agents import (
    _DEFAULT_TEMPERATURE,
    _SELECTION_MAX_TOKENS,
    _default_llm,
    _empty_adjacency,
    _intervention_budget,
    _llm_select_loop,
    _node_names,
    selection_reasoning_effort,
)
from .inference import pool_experiment_data, run_pc
from .llm_planner import (
    MESSAGE_CHARS,
    SCORING_GOAL,
    _render_menu,
    _response_text,
    build_planner_with_report_prompt,
)

if TYPE_CHECKING:
    import pandas as pd

    from agent_contracts.integrations.causalchamber import ContractedChamberAgent

    from .agents import LLMCallable

# (cell directory, program) -> what the program printed, errors included.
#
# The cell directory is private to the host. Only its `work/` is writable by
# model-written code; `data/` and `program.py` are mounted read-only. The host
# therefore never writes to a path that code could have replaced with a link.
CodeRunner = Callable[[Path, str], str]

# Per purchase. A ceiling, meant not to bind: in the 2026-12-22 pilots it was 3,
# and V4.1 Flash asked for a further run in 45% of its purchases against 1% for
# V4 Flash. A cap that binds one model more would distort their comparison.
MAX_CODE_RUNS = 8
MAX_REMINDERS = 2  # per purchase, for a reply that is neither code nor a choice
CODE_TIMEOUT_SECONDS = 60
OUTPUT_CHARS = 4000  # shown to the model per run
# Of notes.md, shown at the start of each purchase. V4.1 writes 1,000 to 3,000
# characters per purchase, so 4000 was cutting its notes by the fourth of 30.
NOTES_CHARS = 16000
REPORT_CHARS = 2000  # what the planner sees of its analyst's report
PACKAGES_ENV = "CHAMBER_SANDBOX_PACKAGES"
TRACE_ENV = "CHAMBER_TRACE_DIR"

# V4 Flash sometimes writes <code> or <python> tags instead of the fence it was
# asked for.
_CODE = re.compile(
    r"(?:```(?:python|py)?[ \t]*\n|<(?:code|python)>)(.*?)(?:```|</(?:code|python)>)", re.DOTALL
)
_REPORT = re.compile(r"^[\s*`>#-]*REPORT\s*:[\s*`]*(.+)", re.MULTILINE | re.DOTALL)
_MESSAGE = re.compile(r"^[\s*`>#-]*MESSAGE\s*:[\s*`]*(.+)", re.MULTILINE | re.DOTALL)
_SELECT = re.compile(r"^[\s*`>-]*SELECT\s*:\s*(.+?)\s*$", re.MULTILINE)

_PROBE = (
    "import causallearn, sklearn, statsmodels\n"
    "with open('/work/.probe', 'a') as f:\n"
    "    f.write('x')\n"
    "print('ready')"
)

ANALYST_MARKER = "You can run Python on the data you have bought"


def build_analyst_prompt(
    menu: list[str],
    purchases_left: int,
    already_chosen: list[str] | None = None,
    feedback: str | None = None,
) -> list[dict[str, str]]:
    """The selection prompt of this arm; `feedback` carries the agent's notes."""
    chosen = already_chosen or []
    # The first paragraph is the loop's own, minus "using only the experiment
    # names", so the two arms differ in the data and not in how the goal is put.
    system = (
        "You are designing causal-discovery experiments on a physical "
        "chamber. You will be shown a menu of available pre-recorded "
        "interventional experiments. Your task is to pick ONE experiment "
        "to query next. The names encode "
        "what each experiment perturbs and how strongly.\n\n"
        + _tools_text()
        + "When you have decided, reply with one line:\nSELECT: <exact experiment name>"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": _workspace_text(menu, purchases_left, chosen, feedback)},
    ]


def _tools_text() -> str:
    return (
        f"{ANALYST_MARKER}. Each bought experiment is a CSV file in /work/data, "
        "numbered in purchase order: one row per measurement, one column per "
        "variable. To run a program, reply with one ```python code block and "
        "nothing else; you will see what it prints (up to "
        f"{OUTPUT_CHARS} characters, {CODE_TIMEOUT_SECONDS} seconds). numpy, "
        "pandas, scipy, sklearn, statsmodels and causallearn are installed; "
        "there is no network. You get at most "
        f"{MAX_CODE_RUNS} runs per purchase, and may use none. Files you write "
        "in /work are kept for later purchases, but this conversation is not: "
        "write what you want to remember to /work/notes.md, which is shown to "
        f"you each time (up to {NOTES_CHARS} characters; the middle of a longer "
        "file is cut, so rewrite it when it gets long).\n\n"
    )


def _workspace_text(
    menu: list[str], purchases_left: int, chosen: list[str], notes: str | None
) -> str:
    files = [f"{i:02d}_{name}.csv" for i, name in enumerate(chosen, 1)]
    bought = "\n".join(files) if files else "(none yet)"
    return (
        f"Bought so far, in /work/data (no longer on the menu):\n{bought}\n\n"
        f"Your notes:\n{(notes or '').strip() or '(empty)'}\n\n"
        f"Purchases left (including this one): {purchases_left}\n\n"
        f"Menu:\n{_render_menu(menu)}"
    )


PARTNER_MESSAGE = "Your partner's message with the last purchase:"


def build_report_prompt(
    menu: list[str],
    purchases_left: int,
    already_chosen: list[str],
    notes: str | None,
    message: str = "",
) -> list[dict[str, str]]:
    """The analyst of the two-agent team: it studies the data, its partner buys."""
    system = (
        "You are the data analyst of a two-agent team that designs "
        "causal-discovery experiments on a physical chamber. Your partner, the "
        "planner, picks ONE experiment at a time from a menu of pre-recorded "
        "interventional experiments. The planner sees the menu and the list of "
        "purchases but not the data. Your task is to study the data and report "
        "what should inform the next pick. With each purchase the planner sends "
        "you a message, and reads your report before the next one. The names encode what each "
        "experiment perturbs and how strongly.\n\n"
        f"{SCORING_GOAL}\n\n"
        + _tools_text()
        + "When you are done, reply with your report, at most "
        f"{REPORT_CHARS} characters, in this form:\nREPORT: <your report>"
    )
    user = f"{PARTNER_MESSAGE}\n{message or '(none)'}\n\n" + _workspace_text(
        menu, purchases_left, already_chosen, notes
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_goal_analyst_prompt(
    menu: list[str],
    purchases_left: int,
    already_chosen: list[str] | None = None,
    feedback: str | None = None,
) -> list[dict[str, str]]:
    """`build_analyst_prompt` plus `SCORING_GOAL`, placed as in the loop's."""
    system, user = build_analyst_prompt(menu, purchases_left, already_chosen, feedback)
    task, rest = system["content"].split("\n\n", 1)
    return [{**system, "content": f"{task}\n\n{SCORING_GOAL}\n\n{rest}"}, user]


def clip(text: str, limit: int) -> str:
    """The head and tail of `text`, at most about `limit` characters."""
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n... [{len(text) - 2 * half} characters cut] ...\n{text[-half:]}"


def systemd_runner(cell: Path, code: str) -> str:
    """Run `code` in a transient systemd unit that sees only its cell's files."""
    packages = os.environ.get(PACKAGES_ENV)
    if not packages or shutil.which("systemd-run") is None:
        raise RuntimeError(
            f"data_analyst needs systemd-run and {PACKAGES_ENV}; refusing to run "
            "model-written code without isolation"
        )
    program = cell / "program.py"
    program.write_text(code)
    program.chmod(0o644)
    properties = {
        "DynamicUser": "yes",
        # Each unit gets its own user id. Without this a file written by one
        # program is read-only to the next, so notes.md could never be updated.
        "UMask": "0000",
        "PrivateNetwork": "yes",
        "PrivateTmp": "yes",
        "ProtectHome": "yes",
        "ProtectSystem": "strict",
        "MemoryMax": "600M",
        "MemorySwapMax": "0",
        "CPUQuota": "100%",
        "TasksMax": "64",
        "LimitFSIZE": "50M",
        "RuntimeMaxSec": str(CODE_TIMEOUT_SECONDS),
        # Else a program that ignores SIGTERM runs 90 s longer, past the
        # timeout of the call below.
        "TimeoutStopSec": "5",
        "WorkingDirectory": "/work",
        "BindPaths": f"{cell / 'work'}:/work",
        "BindReadOnlyPaths": (
            f"{packages}:/packages {cell / 'data'}:/work/data {program}:/program.py"
        ),
    }
    command = ["systemd-run", "--quiet", "--pipe", "--wait", "--collect"]
    for key, value in properties.items():
        command += ["-p", f"{key}={value}"]
    for key in (
        "PYTHONPATH=/packages",
        "PYTHONUNBUFFERED=1",
        "OPENBLAS_NUM_THREADS=1",
        "HOME=/tmp",
        "MPLBACKEND=agg",
    ):
        command += ["-E", key]
    command += ["/usr/bin/python3.12", "/program.py"]
    # A file, not a pipe: LimitFSIZE then bounds what a runaway print can cost.
    with tempfile.TemporaryFile() as out:
        status: int | str
        try:
            status = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                timeout=CODE_TIMEOUT_SECONDS + 60,
                check=False,
            ).returncode
        except subprocess.TimeoutExpired:  # one program must not end the cell
            status = "timeout"
        out.seek(0)
        printed = out.read().decode(errors="replace").strip()
    if status != 0:
        printed += f"\n[exit code {status}; the limit is {CODE_TIMEOUT_SECONDS} s, 600 MB]"
    return printed or "[no output]"


def split_reply(text: str, final: re.Pattern[str]) -> tuple[list[str], str]:
    """The programs in a reply, and the reply without them.

    `final` is read from the second part only, so a comment inside a program is
    never taken for an answer. Two kinds of fence are not programs: one around
    the answer itself, and a plain one after it, such as a table in a report.
    """
    programs: list[str] = []
    prose, end = "", 0
    for block in _CODE.finditer(text):
        prose += text[end : block.start()]
        end = block.end()
        plain = re.match(r"```[ \t]*\n", block.group())
        answer = re.match(r"\s*(?:SELECT|REPORT)\s*:", block.group(1))
        if answer or (plain and final.search(prose)):
            prose += block.group()
        else:
            programs.append(block.group(1))
            prose += "\n"
    return programs, prose + text[end:]


def first_named(answer: str, names: list[str]) -> str:
    """The menu name that comes first in `answer`, else `answer` as it is.

    The shared parser takes the longest one, which is wrong for a pick that goes
    on to explain itself ("a, rather than b").
    """
    found = [
        (match.start(), -len(name), name)
        for name in names
        if (match := re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", answer))
    ]
    return min(found)[2] if found else answer


class _AnalysingLLM:
    """Turns one selection call into a code-and-output dialogue."""

    # How a dialogue ends: the line that holds the answer, what the reminders
    # call it, and whether it must name a menu entry.
    final, final_name, picks_from_menu = _SELECT, "the SELECT line", True
    asks_again = True  # so the shared loop does not

    def __init__(
        self, llm: LLMCallable, run: CodeRunner, cell: Path, trace: Callable[..., None]
    ) -> None:
        self._llm, self._run, self._cell, self._trace = llm, run, cell, trace

    def record_selection_fallback(self) -> None:
        self._trace(event="fallback")
        recorder = getattr(self._llm, "record_selection_fallback", None)
        if recorder is not None:
            recorder()

    def __call__(self, *, messages: list[dict[str, str]], **kwargs: Any) -> Any:
        dialogue = list(messages)
        self._trace(event="purchase", prompt=messages[-1]["content"])
        menu = messages[-1]["content"].rpartition("Menu:\n")[2]
        names = [line.split(". ", 1)[-1].strip() for line in menu.splitlines() if line.strip()]
        runs, reminders, saved, answer = 0, 0, False, ""
        while True:
            text = _response_text(self._llm(messages=dialogue, **kwargs))
            self._trace(event="reply", text=text)
            blocks, prose = split_reply(text, self.final)
            picks = self.final.findall(prose)
            if blocks and runs < MAX_CODE_RUNS:
                runs += 1
                # All of them: a later block often corrects or extends the
                # first, and running only one would drop it without a word.
                program = "\n\n".join(blocks)
                output = clip(self._run(self._cell, program), OUTPUT_CHARS)
                self._trace(event="run", program=program, output=output)
                left = MAX_CODE_RUNS - runs
                ask = f"Output:\n{output}\n\n" + (
                    f"Runs left for this purchase: {left}."
                    if left
                    else "No runs left for this purchase. You may send one last program to "
                    "save notes or files; its output will not be shown. Then reply with "
                    f"{self.final_name}."
                )
            elif blocks and not saved:
                # The pilots' V4.1 runs kept trying to save their notes right
                # after the last run, and lost them.
                saved = True
                program = "\n\n".join(blocks)
                self._run(self._cell, program)
                self._trace(event="save", program=program)
                ask = f"Your program was run. Reply now with {self.final_name}."
            elif picks:
                answer = picks[-1]
                if self.picks_from_menu:
                    answer = first_named(answer, names)
                if not self.picks_from_menu or reminders >= MAX_REMINDERS or answer in names:
                    break
                # Usually one it already owns, planned in its notes. Without
                # this, the shared loop buys a random experiment instead.
                reminders += 1
                self._trace(event="reminder", invalid_pick=answer)
                ask = (
                    f"{answer} is not on the menu (it may be bought already). "
                    "Reply with the SELECT line, naming an experiment from the menu."
                )
            elif reminders < MAX_REMINDERS:
                # Neither a program nor a choice, e.g. raw tool-call markup.
                # Never passed on: a name inside it would be read as the pick.
                reminders += 1
                self._trace(event="reminder")
                # V4.1 sometimes writes its program inside its reasoning and
                # then replies with nothing (17 of 762 pilot replies).
                problem = (
                    "That was not a valid reply. "
                    if text.strip()
                    else "Your reply was empty: your reasoning is not visible to me. "
                )
                ask = problem + (
                    f"Reply with one ```python code block, or with {self.final_name}."
                    if runs < MAX_CODE_RUNS
                    else f"You have no runs left. Reply with {self.final_name}."
                )
            else:
                break
            dialogue = [
                *dialogue,
                {"role": "assistant", "content": text or "(empty)"},
                {"role": "user", "content": ask},
            ]
        return _as_response(answer)


def _as_response(answer: str) -> dict[str, Any]:
    return {"choices": [{"message": {"content": answer}}]}


class _ReportingLLM(_AnalysingLLM):
    """The same dialogue, ending in a report to the planner."""

    final, final_name, picks_from_menu = _REPORT, "your report, starting with REPORT:", False


class _MessagingPlanner:
    """The planner's calls: a pick for the shared loop, a message for the analyst.

    A reply without a valid pick is asked again, as often as the single data
    analyst's is.
    """

    asks_again = True  # so the shared loop does not

    def __init__(self, llm: LLMCallable, trace: Callable[..., None]) -> None:
        self._llm, self._trace = llm, trace
        self.message = ""

    def record_selection_fallback(self) -> None:
        self._trace(event="fallback")
        recorder = getattr(self._llm, "record_selection_fallback", None)
        if recorder is not None:
            recorder()

    def __call__(self, *, messages: list[dict[str, str]], **kwargs: Any) -> Any:
        prompt = messages[-1]["content"]
        names = [n.strip() for n in prompt.rpartition("Menu:\n")[2].splitlines() if n.strip()]
        dialogue = list(messages)
        for asked in range(MAX_REMINDERS + 1):
            text = _response_text(self._llm(messages=dialogue, **kwargs))
            self._trace(event="planner_reply", text=text)
            # The two lines may come as one.
            lines = re.sub(r"(?<=\S)[ \t]+(?=[*`]*MESSAGE\s*:)", "\n", text)
            answer = first_named((_SELECT.findall(lines) or [""])[-1], names)
            if asked == MAX_REMINDERS or answer in names:
                break
            self._trace(event="planner_reminder", invalid_pick=answer)
            dialogue = [
                *dialogue,
                {"role": "assistant", "content": text or "(empty)"},
                {
                    "role": "user",
                    "content": "That did not name an experiment from the menu (it may be "
                    "bought already). Reply with the SELECT line, naming one from the "
                    "menu, and the MESSAGE line.",
                },
            ]
        said = _MESSAGE.search(_SELECT.sub("", lines))
        self.message = clip(said.group(1).strip("`\n "), MESSAGE_CHARS) if said else ""
        self._trace(event="pick", prompt=prompt, text=answer, message=self.message)
        return _as_response(answer)


def data_analyst_agent(
    adapter: ContractedChamberAgent,
    model: str = "openrouter/deepseek/deepseek-v4-flash",
    seed: int = 0,
    pc_alpha: float = 0.05,
    *,
    llm: LLMCallable | None = None,
    temperature: float | None = _DEFAULT_TEMPERATURE,
    runner: CodeRunner = systemd_runner,
) -> pd.DataFrame:
    """The loop with full access to its data. See the module docstring."""
    return _analyse_and_buy(
        adapter,
        model,
        seed,
        pc_alpha,
        llm,
        temperature,
        runner,
        arm="data_analyst",
        prompt_builder=build_analyst_prompt,
    )


def data_analyst_goal_agent(
    adapter: ContractedChamberAgent,
    model: str = "openrouter/deepseek/deepseek-v4-flash",
    seed: int = 0,
    pc_alpha: float = 0.05,
    *,
    llm: LLMCallable | None = None,
    temperature: float | None = _DEFAULT_TEMPERATURE,
    runner: CodeRunner = systemd_runner,
) -> pd.DataFrame:
    """`data_analyst`, told how its purchases will be scored (`SCORING_GOAL`)."""
    return _analyse_and_buy(
        adapter,
        model,
        seed,
        pc_alpha,
        llm,
        temperature,
        runner,
        arm="data_analyst_goal",
        prompt_builder=build_goal_analyst_prompt,
    )


def planner_analyst_agents(
    adapter: ContractedChamberAgent,
    model: str = "openrouter/deepseek/deepseek-v4-flash",
    seed: int = 0,
    pc_alpha: float = 0.05,
    *,
    llm: LLMCallable | None = None,
    temperature: float | None = _DEFAULT_TEMPERATURE,
    runner: CodeRunner = systemd_runner,
) -> pd.DataFrame:
    """Two agents, one budget: an analyst reports on the data, a planner buys.

    They talk both ways: a report before each purchase, a message with it.

    The planner is the told loop plus the report; the analyst is the told data
    analyst minus the choice. Nothing is split and both see every purchase, so
    against `data_analyst_goal` only the division of labour differs.
    """
    return _analyse_and_buy(
        adapter,
        model,
        seed,
        pc_alpha,
        llm,
        temperature,
        runner,
        arm="planner_analyst_goal",
        prompt_builder=build_planner_with_report_prompt,
        separate_planner=True,
    )


def _analyse_and_buy(
    adapter: ContractedChamberAgent,
    model: str,
    seed: int,
    pc_alpha: float,
    llm: LLMCallable | None,
    temperature: float | None,
    runner: CodeRunner,
    *,
    arm: str,
    prompt_builder: Callable[..., list[dict[str, str]]],
    separate_planner: bool = False,
) -> pd.DataFrame:
    nodes = _node_names(adapter)
    budget = _intervention_budget(adapter)
    if budget <= 0 or not adapter.available_experiments():
        return _empty_adjacency(nodes)

    trace_dir = Path(os.environ.get(TRACE_ENV, "runs/traces"))
    trace_dir.mkdir(parents=True, exist_ok=True)
    tag = model.rsplit("/", 1)[-1]
    trace_file = trace_dir / f"{arm}-{tag}-{adapter.chamber}-k{budget}-s{seed}.jsonl"
    trace_file.unlink(missing_ok=True)  # a retried cell starts its trace again

    def trace(**record: Any) -> None:
        with trace_file.open("a") as f:
            f.write(json.dumps(record) + "\n")

    with tempfile.TemporaryDirectory(prefix="analyst-", ignore_cleanup_errors=True) as tmp:
        cell = Path(tmp)  # mode 0700
        work, data = cell / "work", cell / "data"
        work.mkdir()
        work.chmod(0o777)  # the unit runs as a throwaway user
        data.mkdir()
        # Twice, because each program runs as a different user: the second fails
        # if one program cannot change what an earlier one wrote.
        for _ in range(2):
            probe = runner(cell, _PROBE)
            if probe != "ready":
                raise RuntimeError(f"code sandbox is not usable: {probe[-500:]}")

        def notes(chosen: list[str], dfs: list[pd.DataFrame]) -> str | None:
            if dfs:
                # Measured variables only: the raw table also carries
                # bookkeeping columns such as `intervention` and `flag`.
                target = data / f"{len(dfs):02d}_{chosen[-1]}.csv"
                dfs[-1][nodes].to_csv(target, index=False)
            file = work / "notes.md"
            if file.is_symlink() or not file.is_file():  # never follow the agent's links
                return None
            return clip(file.read_text(errors="replace"), NOTES_CHARS)

        base = llm or _default_llm()
        analyst = _ReportingLLM(base, runner, cell, trace)
        planner = _MessagingPlanner(base, trace)
        menu = list(adapter.available_experiments())

        def report(chosen: list[str], dfs: list[pd.DataFrame]) -> str | None:
            remembered = notes(chosen, dfs)
            if not dfs:  # nothing to analyse yet
                return None
            extra: dict[str, Any] = {} if temperature is None else {"temperature": temperature}
            left = [name for name in menu if name not in chosen]
            response = analyst(
                model=model,
                messages=build_report_prompt(
                    left, budget - len(chosen), chosen, remembered, planner.message
                ),
                max_tokens=_SELECTION_MAX_TOKENS,
                extra_body={"reasoning": {"effort": selection_reasoning_effort()}},
                **extra,
            )
            text = clip(_response_text(response).strip("`\n "), REPORT_CHARS) or "(no report)"
            trace(event="report", text=text)
            return f"{text}\n\nYour last message to your partner:\n{planner.message or '(none)'}"

        _chosen, dfs = _llm_select_loop(
            adapter,
            planner if separate_planner else _AnalysingLLM(base, runner, cell, trace),
            model,
            seed,
            prompt_builder=prompt_builder,
            temperature=temperature,
            feedback_fn=report if separate_planner else notes,
        )
    if not dfs:
        return _empty_adjacency(nodes)
    return run_pc(pool_experiment_data(dfs, nodes), nodes, alpha=pc_alpha, seed=seed)

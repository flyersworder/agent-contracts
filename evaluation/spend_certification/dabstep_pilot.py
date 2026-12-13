"""Pilot 1: a spend-certification report for the DABStep four-arm runs.

The DABStep experiment in ``agentic-data-contracts`` compared four arms
(``schema_only``, ``manual_prompt``, ``contract_hollow``, ``contract``) on four
models under one uniform grant per run: ``TOKEN_BUDGET`` total tokens,
``tool_calls_limit=40`` and ``request_limit=50``. That makes it a comparison
that is budget-matched *by design*. This module asks what the recorded spend
says about that claim, at no LLM cost:

1. **Certification.** Each run is replayed as a one-node ``DelegationGraph``
   funded with the run's grant and charged its recorded spend, and the real
   ``verify()`` is called. No reimplemented inequality.
2. **Where the budget bound.** Share of runs that ended at a ceiling (a
   ``forced_answer``), per arm, and which dimension bound.
3. **Paired spend.** Per task, did the contract arm spend less than each
   comparator?
4. **Could the cap explain the gap?** A worst-case bound: score every
   cap-bound comparator run as correct and see whether the contract's lead
   survives. Spend is an outcome of the arm, not a covariate, so nothing here
   conditions on it; the bound only asks how much the ceiling could have cost.
5. **Balance.** Serving provider and quantization per arm, the DABStep
   analogue of the chamber pillar's BLAS-backend check.

Usage::

    uv run python -m evaluation.spend_certification.dabstep_pilot \\
        --results ../agentic-data-contracts/experiments/dabstep-contract-eval/results
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from agent_contracts.core.contract import Contract, ResourceConstraints
from agent_contracts.core.delegation_graph import ConservationViolationError, DelegationGraph

# The four-arm runs FINDINGS.md's headline table is built from (runs A-D).
RUNS: dict[str, str] = {
    "glm-5.3-flash": "glm-full.jsonl",
    "deepseek-v4-flash": "dsflash-full.jsonl",
    "gpt-5.6-sol": "sol-full.jsonl",
    "claude-sonnet-5": "sonnet5-full.jsonl",
}
ARMS = ("schema_only", "manual_prompt", "contract_hollow", "contract")
COMPARATORS = ARMS[:-1]

# `dce/agent.py`'s MAX_TOOL_CALLS. The rows record token_cap and request_limit
# but not the tool-call limit, so it is taken from the harness source.
MAX_TOOL_CALLS = 40
SCORED = ("correct", "incorrect")


@dataclass(frozen=True)
class Grant:
    tokens: int
    tool_calls: int
    iterations: int


def executed_tool_calls(trace: Path) -> int:
    """Tool calls that actually ran: ``tool-return`` parts in the trace.

    A results row's ``tool_calls`` lists every ``ToolCallPart`` the model
    REQUESTED, including calls the harness refused once ``tool_calls_limit``
    was reached. Counting requests reports a 205-call run that executed 16, so
    certification must read executions from the trace.
    """
    with gzip.open(trace, "rt") as fh:
        messages = json.load(fh)
    return sum(
        1 for m in messages for part in m.get("parts", []) if part.get("part_kind") == "tool-return"
    )


def load_run(path: Path) -> pd.DataFrame:
    """One row per (task, arm); a retried pair keeps its last row, as DABStep's loaders do."""
    rows: dict[tuple[str, str], dict] = {}
    with path.open() as fh:
        for line in fh:
            r = json.loads(line)
            rows[(r["task_id"], r["arm"])] = r
    df = pd.DataFrame(rows.values())
    df["tokens"] = df["input_tokens"] + df["output_tokens"]
    df["requested_tool_calls"] = df["tool_calls"].map(len)
    traces = path.parent.parent / "traces"
    df["n_tool_calls"] = df["trace_path"].map(lambda t: executed_tool_calls(traces / t))
    df["correct"] = df["verdict"].eq("correct")
    return df


def complete_case(df: pd.DataFrame) -> pd.DataFrame:
    """Tasks where every arm produced a scoreable verdict (run B's 279-task set)."""
    ok = df[df["verdict"].isin(SCORED)].groupby("task_id")["arm"].nunique()
    keep = ok[ok == len(ARMS)].index
    return df[df["task_id"].isin(keep)].copy()


def certify(grant: Grant, *, tokens: int, tool_calls: int, iterations: int) -> bool:
    """``verify()``'s verdict for one run: a root funding one agent node with the grant."""
    root = Contract(
        id="dabstep-run",
        name="DABStep run",
        resources=ResourceConstraints(
            tokens=grant.tokens,
            tool_invocations=grant.tool_calls,
            iterations=grant.iterations,
        ),
    )
    graph = DelegationGraph(root)
    graph.add_node("agent")
    graph.allocate(
        DelegationGraph.ROOT,
        "agent",
        tokens=grant.tokens,
        tool_invocations=grant.tool_calls,
        iterations=grant.iterations,
    )
    graph.seal()
    usage = graph.monitor_for("agent").usage
    usage.add_tokens(int(tokens))
    for _ in range(int(tool_calls)):
        usage.add_tool_invocation()
    for _ in range(int(iterations)):
        usage.add_iteration()
    try:
        graph.verify()
    except ConservationViolationError:
        return False
    return True


def annotate(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    grants = df.apply(
        lambda r: Grant(int(r["token_cap"]), MAX_TOOL_CALLS, int(r["request_limit"])), axis=1
    )
    df["certified"] = [
        certify(g, tokens=t, tool_calls=c, iterations=i)
        for g, t, c, i in zip(grants, df["tokens"], df["n_tool_calls"], df["turns"], strict=True)
    ]
    df["util_tokens"] = df["tokens"] / df["token_cap"]
    df["util_tools"] = df["n_tool_calls"] / MAX_TOOL_CALLS
    df["util_turns"] = df["turns"] / df["request_limit"]
    util = df[["util_tokens", "util_tools", "util_turns"]]
    df["utilisation"] = util.max(axis=1)
    df["binding_dim"] = util.idxmax(axis=1).str.removeprefix("util_")
    df["over_tools"] = (df["n_tool_calls"] - MAX_TOOL_CALLS).clip(lower=0)
    return df


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def model_report(model: str, df: pd.DataFrame) -> tuple[list[str], dict]:
    out: list[str] = [f"### {model} (n = {df['task_id'].nunique()} tasks)", ""]

    # 1-2. Certification, ceilings, spend.
    out += [
        "| arm | accuracy | certified | forced (cap-bound) | max executed calls "
        "| max requested calls | median tokens | median turns | median utilisation |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    by_arm = dict(list(df.groupby("arm")))
    for arm in ARMS:
        g = by_arm[arm]
        out.append(
            f"| `{arm}` | {_pct(g['correct'].mean())} | {_pct(g['certified'].mean())} "
            f"| {int(g['forced_answer'].sum())} | {int(g['n_tool_calls'].max())} "
            f"| {int(g['requested_tool_calls'].max())} | {int(g['tokens'].median()):,} "
            f"| {g['turns'].median():.0f} | {_pct(g['utilisation'].median())} |"
        )
    out.append("")

    # 3-4. Paired spend and the cap-explains bound, contract vs each comparator.
    wide = df.pivot(index="task_id", columns="arm")
    c_tok = wide["tokens"]["contract"]
    c_acc = wide["correct"]["contract"].mean()
    out += [
        "| contract vs | accuracy gap | tasks where contract spent fewer tokens "
        "| median token ratio (them / contract) | gap if every cap-bound run were correct |",
        "|---|---:|---:|---:|---:|",
    ]
    bounds: dict[str, float] = {}
    for arm in COMPARATORS:
        acc = wide["correct"][arm]
        forced_wrong = (wide["forced_answer"][arm].astype(bool) & ~acc.astype(bool)).sum()
        gap = c_acc - acc.mean()
        bound = c_acc - (acc.sum() + forced_wrong) / len(acc)
        bounds[arm] = bound
        ratio = (wide["tokens"][arm] / c_tok).median()
        fewer = (c_tok < wide["tokens"][arm]).mean()
        out.append(
            f"| `{arm}` | {100 * gap:+.1f} pp | {_pct(fewer)} | {ratio:.2f}x | {100 * bound:+.1f} pp |"
        )
    out.append("")

    # 5. Balance.
    serving = df.groupby("arm")[["provider_tag", "quantization"]].agg(lambda s: sorted(set(s)))
    balanced = serving.astype(str).nunique().max() == 1
    out.append(
        f"Serving balance: {'one provider and quantization across all arms' if balanced else 'IMBALANCED'}"
        f" ({serving.iloc[0]['provider_tag']}, {serving.iloc[0]['quantization']})."
    )
    out.append("")

    summary = {
        "certified": df["certified"].mean(),
        "over_tools": int((df["over_tools"] > 0).sum()),
        "refused": int((df["requested_tool_calls"] - df["n_tool_calls"]).clip(lower=0).sum()),
        "min_bound": min(bounds.values()),
        "forced_by_arm": Counter(df.loc[df["forced_answer"].astype(bool), "arm"]),
    }
    return out, summary


def build_report(results_dir: Path) -> str:
    lines = [
        "# Spend-certification pilot: DABStep four-arm runs",
        "",
        "Grant per run (uniform across arms and models, from the rows and `dce/agent.py`):",
        f"`token_cap` = 3,294,000 total tokens, `tool_calls_limit` = {MAX_TOOL_CALLS}, "
        "`request_limit` = 50. Each run is replayed as a one-node `DelegationGraph` and checked "
        "with the real `verify()`.",
        "",
    ]
    summaries = {}
    for model, fname in RUNS.items():
        df = load_run(results_dir / fname)
        if model == "deepseek-v4-flash":
            df = complete_case(df)
        df = annotate(df)
        section, summaries[model] = model_report(model, df)
        lines += section

    lines += ["## Across models", ""]
    for model, s in summaries.items():
        lines.append(
            f"- **{model}**: {_pct(s['certified'])} certified; {s['over_tools']} runs executed "
            f"more than {MAX_TOOL_CALLS} calls; {s['refused']} requested calls got no tool return (refused at the cap or rejected with a retry); "
            f"smallest worst-case contract lead {100 * s['min_bound']:+.1f} pp; "
            f"cap-bound runs by arm {dict(s['forced_by_arm'])}."
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description="DABStep spend-certification pilot")
    p.add_argument("--results", type=Path, required=True, help="DABStep results/ directory")
    p.add_argument("--out", type=Path, help="write the markdown report here as well")
    args = p.parse_args()
    report = build_report(args.results)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report)


if __name__ == "__main__":
    main()

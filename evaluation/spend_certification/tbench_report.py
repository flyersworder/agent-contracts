"""Spend-certification report on the Terminal-Bench 2.0 leaderboard, Opus 4.6 scaffolds.

Terminal-Bench 2.0 publishes every trial of every leaderboard submission
(``harborframework/terminal-bench-2-leaderboard`` on Hugging Face). On one model,
Claude Opus 4.6, about fourteen scaffolds were submitted, so the leaderboard is
a comparison of agent designs at a nominally fixed budget. The budget in this
benchmark is wall-clock time: each task declares ``[agent] timeout_sec``, a run
may replace it with ``override_timeout_sec``, cap it with ``max_timeout_sec``,
and scale it with ``agent_timeout_multiplier`` (or, when that is unset,
``timeout_multiplier``), and a run that exceeds it ends in ``AgentTimeoutError``.
The grant here follows Harbor's own formula (``Trial.__init__``). Tokens and dollars are reported by some scaffolds only.

Per scaffold, this reports:

1. **Grant.** Did every trial run under the task's standard timeout
   (multiplier 1, no override, no cap)? Did its agent phase finish within the
   grant it actually ran under, and within the standard one?
2. **Ceiling.** Share of trials that ended at the timeout, and their accuracy.
3. **Could the ceiling reorder the board?** Accuracy if every timed-out trial
   had been solved: a worst-case bound, not an estimate. For each pair of
   adjacent scaffolds, does the lower one overtake under that bound?
4. **Spend**, where reported: median tokens and dollars per trial, and dollars
   per solved trial.

Inputs: the downloaded ``submissions/terminal-bench/2.0`` result and config
files, and ``timeouts.json`` (task -> agent timeout at the benchmark commit).
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

TOLERANCE_SEC = 60.0  # teardown slack between the agent phase and the timeout firing


def _seconds(span: dict | None) -> float | None:
    if not span or not span.get("started_at") or not span.get("finished_at"):
        return None
    start = datetime.fromisoformat(span["started_at"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(span["finished_at"].replace("Z", "+00:00"))
    return (end - start).total_seconds()


def load_trials(root: Path, timeouts: dict[str, dict]) -> pd.DataFrame:
    # Submissions spell some task names differently ("install-windows-3-11"
    # for "install-windows-3.11"), so match on a dot-insensitive key.
    by_key = {k.replace(".", "-"): v for k, v in timeouts.items()}
    records = []
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        for result in sub.glob("*/*/result.json"):
            r = json.loads(result.read_text())
            if "task_name" not in r:  # a job-level result.json
                continue
            cfg = r.get("config") or {}
            agent_cfg = cfg.get("agent") or {}
            ar = r.get("agent_result") or {}
            meta = ar.get("metadata") or {}
            exc = r.get("exception_info") or {}
            vr = r.get("verifier_result") or {}
            reward = (vr.get("rewards") or {}).get("reward")
            # Some submissions prefix the dataset ("terminal-bench/<task>").
            task = r["task_name"].removeprefix("terminal-bench/").replace(".", "-")
            base = by_key.get(task.replace(".", "-"), {}).get("agent_timeout_sec")
            # Harbor: min(override or base, max or inf) * (agent multiplier if
            # set, else the global one). Reading only ``timeout_multiplier``
            # missed a 9x agent multiplier and reported it as a 1x grant.
            agent_mult = cfg.get("agent_timeout_multiplier")
            mult = agent_mult if agent_mult is not None else cfg.get("timeout_multiplier", 1.0)
            override = agent_cfg.get("override_timeout_sec")
            cap = agent_cfg.get("max_timeout_sec")
            limit = override if override is not None else base
            if limit is not None and cap is not None:
                limit = min(limit, cap)
            grant = limit * mult if limit is not None else None
            records.append(
                {
                    "scaffold": sub.name,
                    "job": result.parent.parent.name,
                    "task": task,
                    "reward": float(reward) if reward is not None else 0.0,
                    "verified": reward is not None,
                    "exception": exc.get("exception_type"),
                    "agent_sec": _seconds(r.get("agent_execution")),
                    "base_timeout": base,
                    "multiplier": mult,
                    "override": override,
                    "grant_sec": grant,
                    "standard_grant": (mult == 1.0 and override is None and cap is None),
                    "input_tokens": ar.get("n_input_tokens"),
                    "output_tokens": ar.get("n_output_tokens"),
                    "cost_usd": ar.get("cost_usd"),
                    "turns": meta.get("n_episodes"),
                }
            )
    df = pd.DataFrame(records)
    df["timed_out"] = df["exception"].fillna("").str.contains("Timeout")
    df["agent_timed_out"] = df["exception"].eq("AgentTimeoutError")
    df["solved"] = df["reward"] >= 1.0
    # NaN, not False, when a trial records no agent phase: missing timing is
    # unverifiable, which is a different finding from an overrun.
    df["within_grant"] = (df["agent_sec"] <= df["grant_sec"] + TOLERANCE_SEC).where(
        df["agent_sec"].notna() & df["grant_sec"].notna()
    )
    df["overran"] = df["within_grant"].eq(False) & ~df["timed_out"]
    # Against the task's STANDARD limit, whatever grant the trial ran under:
    # the level field on which the leaderboard compares scaffolds.
    df["beyond_standard"] = (df["agent_sec"] > df["base_timeout"] + TOLERANCE_SEC).fillna(
        False
    ) & ~df["timed_out"]
    if df["grant_sec"].isna().any():
        missing = sorted(df.loc[df["grant_sec"].isna(), "task"].unique())[:5]
        raise ValueError(f"no timeout for tasks such as {missing}: fix the task-name mapping")
    df["utilisation"] = df["agent_sec"] / df["grant_sec"]
    return df


def scaffold_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, g in df.groupby("scaffold"):
        tokens = g["input_tokens"].notna() & g["output_tokens"].notna() & (g["output_tokens"] > 0)
        cost = g["cost_usd"].notna() & (g["cost_usd"] > 0)
        to = g["agent_timed_out"]
        rows.append(
            {
                "scaffold": name,
                "trials": len(g),
                "tasks": g["task"].nunique(),
                "accuracy": g["solved"].mean(),
                "standard_grant": g["standard_grant"].mean(),
                "multipliers": ",".join(sorted({f"{m:g}" for m in g["multiplier"]})),
                "within_grant": g["within_grant"].mean(),
                "timing_missing": g["agent_sec"].isna().mean(),
                "overran_unstopped": int(g["overran"].sum()),
                "overran_solved": int((g["overran"] & g["solved"]).sum()),
                "timeout_rate": to.mean(),
                "acc_on_timeouts": g.loc[to, "solved"].mean() if to.any() else float("nan"),
                "worst_case_acc": (g["solved"] | to).mean(),
                "median_util": g["utilisation"].median(),
                "spend_reported": tokens.mean(),
                "median_tokens": (
                    g.loc[tokens, "input_tokens"] + g.loc[tokens, "output_tokens"]
                ).median(),
                "median_usd": g.loc[cost, "cost_usd"].median() if cost.any() else float("nan"),
                "usd_per_solve": (
                    g.loc[cost, "cost_usd"].sum() / g.loc[cost, "solved"].sum()
                    if cost.any() and g.loc[cost, "solved"].sum()
                    else float("nan")
                ),
                "other_exceptions": int((g["exception"].notna() & ~to).sum()),
            }
        )
    return pd.DataFrame(rows).sort_values("accuracy", ascending=False).reset_index(drop=True)


def reorderings(table: pd.DataFrame) -> list[str]:
    """Adjacent pairs where the lower scaffold overtakes if its timeouts were all solved."""
    out = []
    for i in range(len(table) - 1):
        hi, lo = table.iloc[i], table.iloc[i + 1]
        if lo["worst_case_acc"] > hi["accuracy"]:
            out.append(
                f"`{lo['scaffold']}` ({lo['accuracy']:.1%}, {lo['timeout_rate']:.1%} timed out) "
                f"could pass `{hi['scaffold']}` ({hi['accuracy']:.1%}): its worst-case bound is "
                f"{lo['worst_case_acc']:.1%}."
            )
    return out


def render(table: pd.DataFrame, df: pd.DataFrame) -> str:
    def pct(x: float) -> str:
        return "-" if pd.isna(x) else f"{x:.1%}"

    lines = [
        "# Spend-certification report: Terminal-Bench 2.0, Claude Opus 4.6 scaffolds",
        "",
        f"{len(df):,} trials across {df['scaffold'].nunique()} scaffolds and "
        f"{df['task'].nunique()} tasks. Budget = each task's agent timeout. "
        "Accuracy counts a trial solved at reward 1.0.",
        "",
        "| # | scaffold | trials | accuracy | standard grant | multiplier | within grant "
        "| timed out | acc. on timeouts | if timeouts solved | median time used "
        "| spend reported | median tokens | median $ | $ per solve |",
        "|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, r in table.iterrows():
        lines.append(
            f"| {i + 1} | `{r['scaffold']}` | {r['trials']} | {pct(r['accuracy'])} "
            f"| {pct(r['standard_grant'])} | {r['multipliers']} | {pct(r['within_grant'])} "
            f"| {pct(r['timeout_rate'])} | {pct(r['acc_on_timeouts'])} | {pct(r['worst_case_acc'])} "
            f"| {pct(r['median_util'])} | {pct(r['spend_reported'])} "
            f"| {'-' if pd.isna(r['median_tokens']) else f'{r["median_tokens"]:,.0f}'} "
            f"| {'-' if pd.isna(r['median_usd']) else f'{r["median_usd"]:.2f}'} "
            f"| {'-' if pd.isna(r['usd_per_solve']) else f'{r["usd_per_solve"]:.2f}'} |"
        )
    lines += [
        "",
        "## Did every trial stay within its grant?",
        "",
        "*Overran its grant*: the recorded agent phase exceeded the grant the trial "
        f"actually ran under by more than {TOLERANCE_SEC:.0f} s, with no timeout recorded. "
        "*Past the standard limit*: the same test against the task's standard (1x) "
        "timeout, which is what the board compares on; ranks below count those trials "
        "as failures. Timing missing = no agent phase recorded, so the trial cannot be "
        "checked either way.",
        "",
        "| scaffold | agent multiplier | timing missing | overran its grant "
        "| past standard limit | of which solved | max past standard (s) "
        "| accuracy | accuracy, past-standard failed | rank | rank, past-standard failed |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    adj = df.assign(adj=df["solved"] & ~df["beyond_standard"]).groupby("scaffold")
    ranks = pd.DataFrame({"acc": adj["solved"].mean(), "adj": adj["adj"].mean()})
    ranks["r"] = ranks["acc"].rank(ascending=False, method="min").astype(int)
    ranks["r_adj"] = ranks["adj"].rank(ascending=False, method="min").astype(int)
    for name, g in df.groupby("scaffold"):
        flagged = g["overran"].any() or g["beyond_standard"].any()
        if not flagged and not g["agent_sec"].isna().any() and g["standard_grant"].all():
            continue
        over = (g["agent_sec"] - g["base_timeout"])[g["beyond_standard"]]
        mults = ",".join(sorted({f"{m:g}x" for m in g["multiplier"]}))
        lines.append(
            f"| `{name}` | {mults} | {pct(g['agent_sec'].isna().mean())} "
            f"| {int(g['overran'].sum())} | {int(g['beyond_standard'].sum())} "
            f"| {int((g['beyond_standard'] & g['solved']).sum())} "
            f"| {'-' if over.empty else f'{over.max():,.0f}'} | {pct(ranks.loc[name, 'acc'])} "
            f"| {pct(ranks.loc[name, 'adj'])} | {ranks.loc[name, 'r']} | {ranks.loc[name, 'r_adj']} |"
        )
    lines += ["", "## Could the timeout reorder the board?", ""]
    lines += [f"- {s}" for s in reorderings(table)] or ["- No adjacent pair reorders."]
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description="Terminal-Bench 2.0 spend-certification report")
    p.add_argument("--data", type=Path, required=True, help=".../submissions/terminal-bench/2.0")
    p.add_argument("--timeouts", type=Path, required=True)
    p.add_argument("--out", type=Path)
    p.add_argument("--trials-csv", type=Path, help="also write the per-trial frame")
    args = p.parse_args()
    timeouts = json.loads(args.timeouts.read_text())["tasks"]
    df = load_trials(args.data, timeouts)
    table = scaffold_table(df)
    text = render(table, df)
    print(text)
    if args.out:
        args.out.write_text(text)
    if args.trials_csv:
        df.to_csv(args.trials_csv, index=False)


if __name__ == "__main__":
    main()

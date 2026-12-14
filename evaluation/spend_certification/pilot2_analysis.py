"""Analyse pilot 2: the 38 capped DeepSeek tasks at 40 vs 80 tool calls.

The contrast that answers the question is WITHIN this pilot and same-day:
``manual_prompt`` at cap80 minus ``manual_prompt`` at cap40. If the 40-call
limit cut ``manual_prompt`` short, raising it closes the gap to ``contract``;
if ``manual_prompt`` flounders on these tasks regardless, it does not. The
archived run is shown only for orientation: it ran on a different endpoint
and the tasks were selected on its failures, so comparing to it mixes
regression to the mean and provider change into the answer.

Uncertainty: repeats are averaged within each task first, then a percentile
bootstrap resamples TASKS (the unit that was selected), so repeats never
count as independent tasks.

Usage::

    uv run python -m evaluation.spend_certification.pilot2_analysis \\
        --pilot runs/spend-cert/pilot2
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

ARMS = ("manual_prompt", "contract")
SCORED = ("correct", "incorrect")
N_BOOT = 10_000


def executed_calls(trace: Path) -> int:
    with gzip.open(trace, "rt") as fh:
        messages = json.load(fh)
    return sum(
        1 for m in messages for p in m.get("parts", []) if p.get("part_kind") == "tool-return"
    )


def load(pilot: Path) -> pd.DataFrame:
    frames = []
    for path in sorted(pilot.glob("cap*-r*.jsonl")):
        cap, rep = path.stem.removeprefix("cap").split("-r")
        rows: dict[tuple[str, str], dict] = {}
        with path.open() as fh:
            for line in fh:
                r = json.loads(line)
                rows[(r["task_id"], r["arm"])] = r  # last row wins (retry pass)
        df = pd.DataFrame(rows.values())
        df["cap"] = int(cap)
        df["repeat"] = rep
        trace_root = pilot / "traces" / path.stem
        df["executed_calls"] = [
            executed_calls(trace_root / Path(t).name) if isinstance(t, str) else np.nan
            for t in df["trace_path"]
        ]
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out["correct"] = out["verdict"].eq("correct")
    out["scored"] = out["verdict"].isin(SCORED)
    return out


def task_means(df: pd.DataFrame) -> pd.DataFrame:
    """Per (task, cap, arm) accuracy, averaged over the repeats that scored."""
    s = df[df["scored"]]
    return s.groupby(["task_id", "cap", "arm"])["correct"].mean().unstack(["cap", "arm"])


def boot_ci(values: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    idx = rng.integers(0, len(values), size=(N_BOOT, len(values)))
    means = np.nanmean(values[idx], axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def report(pilot: Path, archive: Path | None) -> str:
    df = load(pilot)
    rng = np.random.default_rng(0)
    lines = ["# Pilot 2: 38 capped DeepSeek tasks, tool-call limit 40 vs 80", ""]

    health = df.groupby(["cap", "repeat"])["verdict"].value_counts().unstack(fill_value=0)
    lines += ["## Run health (rows per verdict)", "", health.to_markdown(), ""]

    lines += [
        "## Per condition",
        "",
        "| cap | arm | accuracy | forced (cap-bound) | median executed calls "
        "| max executed calls | median tokens | real USD |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    s = df[df["scored"]]
    for (cap, arm), g in s.groupby(["cap", "arm"]):
        tokens = (g["input_tokens"] + g["output_tokens"]).median()
        lines.append(
            f"| {cap} | `{arm}` | {g['correct'].mean():.1%} | {g['forced_answer'].mean():.1%} "
            f"| {g['executed_calls'].median():.0f} | {g['executed_calls'].max():.0f} "
            f"| {tokens:,.0f} | ${df[(df.cap == cap) & (df.arm == arm)]['usd'].sum():.2f} |"
        )
    lines.append("")

    tm = task_means(df)
    contrasts = {
        "manual: cap80 - cap40 (does more budget help?)": tm[(80, "manual_prompt")]
        - tm[(40, "manual_prompt")],
        "contract: cap80 - cap40": tm[(80, "contract")] - tm[(40, "contract")],
        "contract - manual at cap40": tm[(40, "contract")] - tm[(40, "manual_prompt")],
        "contract - manual at cap80": tm[(80, "contract")] - tm[(80, "manual_prompt")],
        "gap closure: (c-m)@40 - (c-m)@80": (tm[(40, "contract")] - tm[(40, "manual_prompt")])
        - (tm[(80, "contract")] - tm[(80, "manual_prompt")]),
    }
    lines += [
        "## Contrasts (per-task means, bootstrap over tasks, 95% interval)",
        "",
        "| contrast | estimate | 95% interval | tasks |",
        "|---|---:|---:|---:|",
    ]
    for name, v in contrasts.items():
        arr = v.dropna().to_numpy()
        lo, hi = boot_ci(arr, rng)
        lines.append(f"| {name} | {arr.mean():+.1%} | [{lo:+.1%}, {hi:+.1%}] | {len(arr)} |")
    lines.append("")

    if archive is not None:
        rows: dict[tuple[str, str], dict] = {}
        with archive.open() as fh:
            for line in fh:
                r = json.loads(line)
                rows[(r["task_id"], r["arm"])] = r
        ids = set(df["task_id"])
        arch = {a: np.mean([rows[(t, a)]["verdict"] == "correct" for t in ids]) for a in ARMS}
        lines += [
            "Archive, same 38 tasks, orientation only (baidu endpoint, selected on failure): "
            f"`manual_prompt` {arch['manual_prompt']:.1%}, `contract` {arch['contract']:.1%}.",
            "",
        ]
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser(description="DABStep pilot 2 analysis")
    p.add_argument("--pilot", type=Path, required=True)
    p.add_argument("--archive", type=Path, help="dsflash-full.jsonl, for orientation")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    text = report(args.pilot, args.archive)
    print(text)
    if args.out:
        args.out.write_text(text)


if __name__ == "__main__":
    main()

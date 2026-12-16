"""Figure: Terminal-Bench 2.0 agent time as a multiple of the standard limit.

Run from the agent-contracts repo root (it imports the Harbor adapter):

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/tbench_elapsed.py \
        runs/spend-cert/tbench-data/submissions/terminal-bench/2.0 \
        runs/spend-cert/tbench-tasks/timeouts.json \
        evaluation/spend_certification/paper_analysis/tbench_elapsed.pdf [--anon]

With --anon the top entry is labelled "top entry" (double-blind build).

Reads only certification records (elapsed time, applied and standard time limits,
score); prints the counts the caption relies on.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_figures import TBENCH_MODEL

TOP = "pilot-real__claude-opus-4-6"
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#0b0b0b", "#6b6b6b", "#e7e7e7"


def ratios(data, top: bool) -> list[tuple[float, bool, bool]]:
    out = []
    for r in data.records:
        if (r.arm == TOP) != top or r.standard_grant is None:
            continue
        std = r.standard_grant.limits["time_s"].value
        e = r.consumption.elapsed_s
        if e is None or not std:
            continue
        out.append((e / std, bool(r.score), e > std + harbor.TIME_TOLERANCE_S))
    return out


def ecdf(xs: list[float]) -> tuple[list[float], list[float]]:
    xs = sorted(xs)
    n = len(xs)
    return xs, [(i + 1) / n for i in range(n)]


def main(data_dir: str, timeouts: str, out: str, anon: bool = False) -> None:
    name = "Top entry" if anon else "Pilot"
    data = harbor.load(Path(data_dir), json.loads(Path(timeouts).read_text()), model=TBENCH_MODEL)
    top, rest = ratios(data, True), ratios(data, False)
    n_rest = len(
        {r.arm for r in data.records if r.arm != TOP and r.consumption.elapsed_s is not None}
    )
    print(f"other submissions recording time: {n_rest}")
    over = [s for _, s, past in top if past]
    print(f"top: {len(top)} trials with time, {len(over)} > 60 s past standard, {sum(over)} solved")
    print(f"others: {len(rest)} trials with time, {sum(p for *_, p in rest)} > 60 s past standard")

    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.size": 8,
            "axes.edgecolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.labelcolor": INK,
        }
    )
    fig, ax = plt.subplots(figsize=(3.3, 1.9))
    for vals, colour in ((rest, BLUE), (top, ORANGE)):
        x, y = ecdf([v for v, *_ in vals])
        ax.step(x, y, where="post", color=colour, lw=1.4)
    for xv, label in ((1, "standard limit"), (9, f"{name}'s limit")):
        ax.axvline(xv, color=MUTED, lw=0.8, ls=(0, (3, 2)))
        ax.text(xv * 1.06, 0.04, label, color=MUTED, fontsize=7, rotation=90, va="bottom")
    ax.set_xscale("log")
    ax.set_xlim(0.01, 12)
    ax.set_xticks([0.01, 0.1, 1, 10], ["0.01", "0.1", "1", "10"])
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("agent time / standard time limit")
    ax.set_ylabel("fraction of trials")
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.text(0.012, 0.88, f"{n_rest} other submissions", color=BLUE, fontsize=7)
    ax.text(1.7 if not anon else 1.25, 0.78, name, color=ORANGE, fontsize=7)
    fig.tight_layout(pad=0.3)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:4], anon="--anon" in sys.argv[4:])

"""Task-bootstrap 95% intervals for Table 1 (Terminal-Bench scores and ranks).

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/bootstrap.py \
        TBENCH_DATA TBENCH_TIMEOUTS

Scores are means over tasks (each task's scored trials averaged first), as in
C5. 'standard' scores a trial as a failure when its agent time exceeds the
standard grant plus tau. Tasks are resampled with replacement, the same draw
for every submission, 2,000 times (seed 0).
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_figures import TBENCH_MODEL

B = 2000
TAU = harbor.TIME_TOLERANCE_S


def per_task(data):
    orig, std = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    for r in data.records:
        if r.score is None:
            continue
        e = r.consumption.elapsed_s
        sg = r.standard_grant.limits["time_s"].value if r.standard_grant else None
        beyond = e is not None and sg is not None and e > sg + TAU
        orig[r.arm][r.task_id].append(r.score)
        std[r.arm][r.task_id].append(0.0 if beyond else r.score)
    return orig, std


def score(tbl, tasks):
    out = {}
    for arm, by in tbl.items():
        means = [sum(by[t]) / len(by[t]) for t in tasks if t in by]
        out[arm] = sum(means) / len(means)
    return out


def ranks(s):
    order = sorted(s, key=lambda a: -s[a])
    return {a: i + 1 for i, a in enumerate(order)}


def main(tb: str, timeouts: str) -> None:
    data = harbor.load(Path(tb), json.loads(Path(timeouts).read_text()), model=TBENCH_MODEL)
    orig, std = per_task(data)
    tasks = sorted({t for by in orig.values() for t in by})
    rng = random.Random(0)
    draws = {"orig": defaultdict(list), "std": defaultdict(list)}
    rdraws = {"orig": defaultdict(list), "std": defaultdict(list)}
    for _ in range(B):
        sample = [rng.choice(tasks) for _ in tasks]
        for name, tbl in (("orig", orig), ("std", std)):
            s = score(tbl, sample)
            rk = ranks(s)
            for a in s:
                draws[name][a].append(s[a])
                rdraws[name][a].append(rk[a])
    point = {"orig": score(orig, tasks), "std": score(std, tasks)}

    def ci(v):
        v = sorted(v)
        return v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]

    print(f"{len(tasks)} tasks, {B} draws")
    print("| arm | original [95% CI] (rank range) | standard [95% CI] (rank range) |")
    for a in sorted(point["orig"], key=lambda a: -point["orig"][a]):
        cells = []
        for name in ("orig", "std"):
            lo, hi = ci(draws[name][a])
            rlo, rhi = ci(rdraws[name][a])
            cells.append(f"{point[name][a]:.3f} [{lo:.3f}, {hi:.3f}] ({rlo}-{rhi})")
        print(f"| {a} | {cells[0]} | {cells[1]} |")

    top, second = "pilot-real__claude-opus-4-6", "Forge__Opus-4.6"
    drop = [o - t for o, t in zip(draws["orig"][top], draws["std"][top], strict=True)]
    lo, hi = ci(drop)
    print(
        f"top entry's drop under C5b: {point['orig'][top] - point['std'][top]:.3f} [{lo:.3f}, {hi:.3f}]"
    )
    for name in ("orig", "std"):
        d = [x - y for x, y in zip(draws[name][top], draws[name][second], strict=True)]
        lo, hi = ci(d)
        first = sum(r == 1 for r in rdraws[name][top]) / B
        print(
            f"{name}: top - Forge {point[name][top] - point[name][second]:+.3f} [{lo:+.3f}, {hi:+.3f}];"
            f" top ranked first in {first:.0%} of draws"
        )


if __name__ == "__main__":
    main(*sys.argv[1:3])

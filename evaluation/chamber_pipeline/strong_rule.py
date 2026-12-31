"""A coverage rule that always buys the strongest setting. No LLM calls.

Rules: docs/superpowers/specs/2026-12-31-full-strength-rule-prereg.md

    uv run python -m evaluation.chamber_pipeline.strong_rule build
    D=runs/strong-rule SOURCES=strong-rule-lt \
      ESTIMATOR=ges W=6 bash evaluation/chamber_pipeline/data_analyst_rescore.sh
    uv run python -m evaluation.chamber_pipeline.strong_rule analyze
"""

from __future__ import annotations

import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from scipy import stats

from .analyze_headroom import default_resolver
from .feedback_exo_analysis import show
from .ges_feedback_analysis import BACKEND
from .glm_high_effort_analysis import Interval, reading
from .goal_topology_analysis import by_design
from .rescore import parse_selection

if TYPE_CHECKING:
    from collections.abc import Callable

OUT, SOURCE = Path("runs/strong-rule"), "strong-rule-lt"
BUDGETS, PAIRS = (6, 15, 30), 100
RULE, STRONG = "rule", "rule_strong"
JUDGES = ("ges", "pc_exo")
#: Sweeps whose purchases together name the whole menu.
MENU = {
    "lt": "runs/goal-topology-sweep/goal-topology-lt-deepseek-v4.1-flash-1214.parquet",
    "wt": "runs/goal-wind-sweep/goal-wind-wt-deepseek-v4.1-flash-1214.parquet",
}
LOOP, TOLD, ANALYST = "llm_pc", "llm_pc_goal", "data_analyst_goal"
#: Every k=30 sweep compared with the rule: label, scores, arms.
AGENTS = (
    ("GLM high", "runs/glm-high-sweep/glm-high-lt-glm-5.3-flash", (LOOP, TOLD)),
    ("GLM low", "runs/goal-data-sweep/goal-data-lt-glm-5.3-flash", (LOOP, TOLD, ANALYST)),
    (
        "V4.1 low, 23 Dec",
        "runs/scoring-goal-sweep/scoring-goal-lt-deepseek-v4.1-flash-1214",
        (LOOP, TOLD, ANALYST),
    ),
    (
        "V4.1 low, 24 Dec",
        "runs/goal-topology-sweep/goal-topology-lt-deepseek-v4.1-flash-1214",
        (LOOP, TOLD, ANALYST),
    ),
)


def full_menu(chamber: str) -> list[str]:
    runs = pd.read_parquet(MENU[chamber], columns=["chosen_experiments"])
    names = {n for c in runs["chosen_experiments"].dropna() for n in parse_selection(c)}
    return sorted(n for n in names if not n.endswith("_weak"))


def by_variable(menu: list[str], variable: Callable[[str], str]) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for name in menu:
        groups[variable(name)].append(name)
    return dict(groups)


def paired(wide: pd.DataFrame, a: str, b: str) -> tuple[float, float, float]:
    d = (wide[a] - wide[b]).to_numpy()
    half = float(stats.t.ppf(0.975, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d)))
    return float(d.mean()), float(d.mean()) - half, float(d.mean()) + half


def pair(groups: dict[str, list[str]], k: int, rng: random.Random) -> tuple[list[str], list[str]]:
    """k variables in random order, at a random setting and at the strongest one."""
    variables = rng.sample(sorted(groups), k)
    # Sorted, a variable's settings read mid, strong; the weak one is not on this menu.
    return [rng.choice(groups[v]) for v in variables], [max(groups[v]) for v in variables]


def build() -> None:
    groups = by_variable(full_menu("lt"), default_resolver("lt"))
    assert len(groups) == 30
    rows = []
    for k in BUDGETS:
        for seed in range(PAIRS):
            lists = pair(groups, k, random.Random(f"strong-rule:{k}:{seed}"))
            for arm, chosen in zip((RULE, STRONG), lists, strict=True):
                base = {"chamber": "lt", "configuration": "standard", "status": "ok"}
                base |= {"budget_k": k, "seed": seed, "agent_name": arm}
                rows.append(base | {"chosen_experiments": ",".join(chosen)})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(OUT / f"{SOURCE}.parquet", index=False)


def strength(ges: Interval, exo: Interval) -> str:
    """The registered reading of S."""
    up, down = (sum(f(i) for i in (ges, exo)) for f in (lambda i: i[1] > 0, lambda i: i[2] < 0))
    if up == 2:
        return "HELPS"
    if down == 2:
        return "HURTS"
    return "DEPENDS ON THE ESTIMATOR" if up or down else "NOT SHOWN"


def load(file: Path, est: str) -> pd.DataFrame:
    d = pd.read_parquet(file)
    assert (d["rescore_blas_backend"] == BACKEND.get(est, "scipy-openblas")).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def analyze() -> None:
    s: dict[tuple[int, str], Interval] = {}
    a: dict[tuple[str, str], list[Interval]] = {}
    for rows in (1500, 300):
        for est in JUDGES:
            d = load(OUT / f"{SOURCE}-{est}-rows{rows}.parquet", est)
            print(f"\n===== lt {est} {rows} rows")
            for k in BUDGETS:
                wide = d[d["budget_k"] == k].pivot(
                    index="seed", columns="agent_name", values="f1_rescored"
                )
                assert wide.shape == (PAIRS, 2)
                got = paired(wide, STRONG, RULE)
                means = f"{wide[STRONG].mean():.3f} vs {wide[RULE].mean():.3f}"
                print(
                    f"  k={k:2d} strong - rule {got[0]:+.3f} [{got[1]:+.3f}, {got[2]:+.3f}]  {means}"
                )
                if rows == 1500:
                    s[k, est] = got
            strong = d[(d["budget_k"] == 30) & (d["agent_name"] == STRONG)][
                "f1_rescored"
            ].to_numpy()
            for label, source, arms in AGENTS:
                x = by_design(load(Path(f"{source}-{est}-rows{rows}.parquet"), est))
                for arm in arms:
                    interval = show(f"{label}: {arm} - strong rule", x[arm], strong)
                    if rows == 1500:
                        a.setdefault((label, arm), []).append(interval)
    print()
    verdict = {k: strength(s[k, "ges"], s[k, "pc_exo"]) for k in BUDGETS}
    for k, v in verdict.items():
        print(f"S, k={k}: {v}")
    readings = {key: reading(*pair_) for key, pair_ in a.items()}
    for key, r in readings.items():
        print("A,", *key, r)
    print("P1", verdict[30] == "HELPS")
    print("P2", verdict[15] == "HELPS")
    print("P3", s[6, "pc_exo"][1] > 0)
    print("P4", "BEATS THE RULE" not in readings.values())


if __name__ == "__main__":
    {"build": build, "analyze": analyze}[sys.argv[1]]()

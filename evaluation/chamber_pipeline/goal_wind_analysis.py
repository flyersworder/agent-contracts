"""Does stating the goal help on the wind tunnel? The rules of
docs/superpowers/specs/2026-12-28-goal-wind-tunnel-prereg.md.

    uv run python -m evaluation.chamber_pipeline.goal_wind_analysis

Written before any registered cell ran. GES scores are local/Accelerate, both PC
versions VPS/OpenBLAS; each contrast stays on one machine.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .analyze_headroom import default_resolver
from .data_analyst_analysis import V41
from .feedback_exo_analysis import archived_rule, show
from .feedback_ges_analysis import designs
from .feedback_ges_analysis import path as ges_path
from .ges_feedback_analysis import BACKEND, EXO_RUNS
from .goal_topology_analysis import by_design, team_reading
from .rescore import parse_selection

if TYPE_CHECKING:
    from collections.abc import Callable

    import numpy as np

OUT = Path("runs/goal-wind-sweep")
SOURCE, RULE_SOURCE, RULE = f"goal-wind-wt-{V41}", "m7-rule-wt", "wt_coverage_max"
K, RUNS, RULE_RUNS = 21, 50, 50
LOOP, NEUTRAL, TOLD, ANALYST, TEAM = (
    "llm_pc",
    "llm_pc_neutral",
    "llm_pc_goal",
    "data_analyst_goal",
    "team_goal",
)
ARMS = (LOOP, NEUTRAL, TOLD, ANALYST, TEAM)
CONTRASTS = (
    ("goal", TOLD, NEUTRAL),
    ("team", TEAM, TOLD),
    ("neutral", NEUTRAL, LOOP),
    ("goal_loop", TOLD, LOOP),
    ("analyst", ANALYST, TOLD),
)
JUDGES = ("ges", "pc_exo")  # the two that decide; plain PC is descriptive
#: (estimator, rows, suffix of the row sampling). Equal rows only where registered.
SETTINGS = (
    *((e, r, "") for r in (1500, 300) for e in (*JUDGES, "pc")),
    *((e, 1500, "-equal") for e in JUDGES),
)
BIG_TABLES = ("validate_hatch_mic", "validate_load_out_pressure_intake")

Interval = tuple[float, float, float]


def goal_reading(ges: Interval, exo: Interval) -> str:
    """The registered reading of told loop minus neutral paragraph."""
    if ges[2] < 0 and exo[2] < 0:
        return "IT HURTS"
    above = (ges[1] > 0) + (exo[1] > 0)
    return ("NOT SHOWN", "DEPENDS ON THE ESTIMATOR", "THE GOAL EFFECT CARRIES OVER")[above]


def load(source: str, est: str, rows: int, suffix: str, sizes: dict[str, int]) -> pd.DataFrame:
    d = pd.read_parquet(OUT / f"{source}-{est}-rows{rows}{suffix}.parquet")
    d = d[d["budget_k"] == K]
    assert (d["status"] == "ok").all() and (d["chamber"] == "wt").all()
    assert d.groupby("agent_name").size().to_dict() == sizes
    assert (d["rescore_blas_backend"] == BACKEND.get(est, "scipy-openblas")).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def covered(names: list[str], variable: Callable[[str], str]) -> int:
    """Distinct variables among the bought experiments."""
    return len({variable(n) for n in names})


def rule_scores(est: str, rows: int, suffix: str) -> np.ndarray:
    """The rule's lists, scored in this pass; uniform scores must equal the archive."""
    d = load(RULE_SOURCE, est, rows, suffix, {RULE: RULE_RUNS})
    now = by_design(d)[RULE]
    if not suffix:
        # The GES archive holds one score per set, the PC one per ordered list.
        if est == "ges":
            gap = abs(now.mean() - designs(ges_path(RULE_SOURCE, rows)).loc[K].mean())
        else:
            gap = abs(d["f1_rescored"].mean() - archived_rule(EXO_RUNS, "wt", K, rows, est).mean())
        assert gap < 1e-9, f"rule {est} {rows}: differs from the archive by {gap:.1e}"
    return now


def main() -> None:
    got: dict[tuple[str, str, str], Interval] = {}
    vs_rule: dict[tuple[str, str], Interval] = {}
    for est, rows, suffix in SETTINGS:
        rule = rule_scores(est, rows, suffix)
        x = by_design(load(SOURCE, est, rows, suffix, dict.fromkeys(ARMS, RUNS)))
        print(f"\n===== {est} {rows} rows{suffix}   rule {rule.mean():.3f} (n={len(rule)})")
        print("  " + "  ".join(f"{a} {x[a].mean():.3f} (n={len(x[a])})" for a in ARMS))
        for name, a, b in CONTRASTS:
            interval = show(f"{a} - {b}", x[a], x[b])
            if rows == 1500:
                got[name, est, suffix] = interval
        for a in ARMS:
            interval = show(f"{a} - rule", x[a], rule)
            if rows == 1500 and not suffix:
                vs_rule[a, est] = interval

    d = pd.read_parquet(OUT / f"{SOURCE}.parquet")
    variable = default_resolver("wt")
    bought = d["chosen_experiments"].map(parse_selection)
    n = bought.map(lambda names: covered(names, variable))
    first = ~pd.DataFrame({"arm": d["agent_name"], "set": bought.map(frozenset)}).duplicated()
    print("\n===== variables covered; how often the two large tables are bought")
    cover: dict[str, np.ndarray] = {}
    for a in ARMS:
        q = d["agent_name"] == a
        cover[a] = n[first & q].to_numpy(dtype=float)
        big = [bought[q].map(lambda names, t=t: t in names).mean() for t in BIG_TABLES]
        print(
            f"  {a:18s} {n[q].mean():.1f} per run, {cover[a].mean():.1f} over "
            f"{len(cover[a])} sets; " + ", ".join(f"{b:.0%}" for b in big)
        )
    p4 = show("told loop - neutral", cover[TOLD], cover[NEUTRAL])

    goal, goal_equal = (goal_reading(*(got["goal", j, s] for j in JUDGES)) for s in ("", "-equal"))
    team, team_equal = (team_reading(*(got["team", j, s] for j in JUDGES)) for s in ("", "-equal"))
    print(f"\nPRIMARY: {goal}   (equal rows: {goal_equal})")
    print(f"team: {team}   (equal rows: {team_equal})")
    print("P1", got["goal", "pc_exo", ""][1] > 0 and got["goal", "ges", ""][1] <= 0)
    print("P2", team != "THE TEAM GAINS")
    print("P3", not all(vs_rule[TOLD, j][1] > 0 for j in JUDGES))
    print("P4", p4[1] > 0)
    print("P5", vs_rule[ANALYST, "pc_exo"][1] <= 0)


if __name__ == "__main__":
    main()

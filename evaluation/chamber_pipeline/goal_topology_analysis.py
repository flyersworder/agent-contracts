"""With the goal stated, does a second agent help? The rules of
docs/superpowers/specs/2026-12-24-goal-topology-prereg.md.

    uv run python -m evaluation.chamber_pipeline.goal_topology_analysis

Written before any registered cell ran. GES scores are local/Accelerate, both PC
versions VPS/OpenBLAS; each contrast stays on one machine.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .data_analyst_analysis import V4, V41
from .feedback_exo_analysis import archived_rule, show
from .feedback_ges_analysis import designs, path
from .ges_feedback_analysis import BACKEND, EXO_RUNS
from .rescore import parse_selection
from .scoring_goal_analysis import variables_covered

if TYPE_CHECKING:
    import numpy as np

OUT = Path("runs/goal-topology-sweep")
LOOP, TOLD, NEUTRAL = "llm_pc", "llm_pc_goal", "llm_pc_neutral"
ANALYST, TEAM, TEAM_TOLD, PAIR = (
    "data_analyst_goal",
    "team",
    "team_goal",
    "planner_analyst_goal",
)
ARMS = {
    V41: (LOOP, NEUTRAL, TOLD, ANALYST, TEAM, TEAM_TOLD, PAIR),
    V4: (LOOP, TOLD, TEAM, TEAM_TOLD),
}
# (name, minuend, subtrahend); a contrast is shown when its model ran both arms.
CONTRASTS = (
    ("pair_loop", PAIR, TOLD),
    ("pair_analyst", PAIR, ANALYST),
    ("team", TEAM_TOLD, TOLD),
    ("goal", TOLD, NEUTRAL),
    ("neutral", NEUTRAL, LOOP),
    ("goal_loop", TOLD, LOOP),
    ("goal_team", TEAM_TOLD, TEAM),
    ("untold_team", TEAM, LOOP),
    ("pair_team", PAIR, TEAM_TOLD),
)
JUDGES = ("ges", "pc_exo")  # the two that decide; plain PC is descriptive

Interval = tuple[float, float, float]


def primary_reading(got: dict[tuple[str, str], Interval]) -> str:
    """`got[contrast, judge]` for the two contrasts with the single agents."""
    wins = [got["pair_loop", j][1] > 0 and got["pair_analyst", j][1] > 0 for j in JUDGES]
    return ("NO GAIN SHOWN", "PARTLY", "DIVIDING THE WORK HELPS")[sum(wins)]


def team_reading(ges: Interval, exo: Interval) -> str:
    above = (ges[1] > 0) + (exo[1] > 0)
    if above == 0 and ges[2] < 0 and exo[2] < 0:
        return "THE TEAM LOSES"
    return ("NO GAIN SHOWN", "DEPENDS ON THE ESTIMATOR", "THE TEAM GAINS")[above]


def load(model: str, est: str, rows: int) -> pd.DataFrame:
    d = pd.read_parquet(OUT / f"goal-topology-lt-{model}-{est}-rows{rows}.parquet")
    assert (d["status"] == "ok").all() and (d["budget_k"] == 30).all()
    assert d.groupby("agent_name").size().to_dict() == dict.fromkeys(ARMS[model], 30)
    assert (d["rescore_blas_backend"] == BACKEND.get(est, "scipy-openblas")).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def by_design(d: pd.DataFrame) -> dict[str, np.ndarray]:
    means = d.groupby(["agent_name", "selection_key"])["f1_rescored"].mean()
    return {str(a): g.to_numpy() for a, g in means.groupby(level=0)}


def main() -> None:
    got: dict[tuple[str, str, str], Interval] = {}
    for model, arms in ARMS.items():
        for rows in (1500, 300):
            for est in (*JUDGES, "pc"):
                if est == "ges":
                    rule = designs(path("m7-rule-lt30", rows)).loc[30].to_numpy()
                else:
                    rule = archived_rule(EXO_RUNS, "lt", 30, rows, est).to_numpy()
                x = by_design(load(model, est, rows))
                print(f"\n===== {model} {est} {rows} rows   rule {rule.mean():.3f}")
                print("  " + "  ".join(f"{a} {x[a].mean():.3f} (n={len(x[a])})" for a in arms))
                for name, a, b in CONTRASTS:
                    if a in x and b in x:
                        interval = show(f"{a} - {b}", x[a], x[b])
                        if rows == 1500:
                            got[model, name, est] = interval
                for a in arms:
                    show(f"{a} - rule", x[a], rule)

    cover: dict[tuple[str, str], np.ndarray] = {}
    for model, arms in ARMS.items():
        d = pd.read_parquet(OUT / f"goal-topology-lt-{model}.parquet")
        sets = d["chosen_experiments"].map(lambda c: frozenset(parse_selection(c)))
        n = sets.map(variables_covered)
        first = ~pd.DataFrame({"arm": d["agent_name"], "set": sets}).duplicated()
        print(f"\n===== variables covered, of 29: {model}")
        for a in arms:
            cover[model, a] = n[first & (d["agent_name"] == a)].to_numpy(dtype=float)
            print(
                f"  {a:22s} {n[d['agent_name'] == a].mean():.1f} per run, "
                f"{cover[model, a].mean():.1f} over {len(cover[model, a])} sets"
            )
    p2 = show("planner + analyst - analyst", cover[V41, PAIR], cover[V41, ANALYST])
    p4 = show("told team - told loop, V4.1", cover[V41, TEAM_TOLD], cover[V41, TOLD])

    primary = primary_reading(
        {(c, j): got[V41, c, j] for c in ("pair_loop", "pair_analyst") for j in JUDGES}
    )
    teams = {m: team_reading(got[m, "team", "ges"], got[m, "team", "pc_exo"]) for m in ARMS}
    goal_matters = all(got[V41, "goal", j][1] > 0 for j in JUDGES)
    lift = {(m, j): got[m, "goal_loop", j][0] for m in ARMS for j in JUDGES}
    print(f"\nPRIMARY: {primary}\nteam, told: {teams}\nthe goal matters: {goal_matters}")
    print("P1", primary != "DIVIDING THE WORK HELPS")
    print("P2", p2[1] > 0)
    print("P3", all(r != "THE TEAM GAINS" for r in teams.values()))
    print("P4", p4[2] < 0)
    print("P5", goal_matters)
    print("P6", all(0 < lift[V4, j] < lift[V41, j] for j in JUDGES))


if __name__ == "__main__":
    main()

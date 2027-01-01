"""Do the goal and data effects hold on GLM? The rules of
docs/superpowers/specs/2026-12-29-goal-data-glm-prereg.md.

    uv run python -m evaluation.chamber_pipeline.goal_data_glm_analysis [v41]

Written before any registered cell ran. `v41` reads the two V4.1 sweeps instead,
to check this code against their published figures. GES scores are
local/Accelerate, both PC versions VPS/OpenBLAS; each contrast stays on one machine.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .analyze_headroom import default_resolver
from .data_analyst_analysis import V41
from .feedback_exo_analysis import archived_rule, show
from .feedback_ges_analysis import designs, path
from .ges_feedback_analysis import BACKEND, EXO_RUNS
from .goal_topology_analysis import by_design
from .goal_wind_analysis import covered, rule_scores
from .rescore import parse_selection

if TYPE_CHECKING:
    import numpy as np

LOOP, NEUTRAL, TOLD, ANALYST = "llm_pc", "llm_pc_neutral", "llm_pc_goal", "data_analyst_goal"
ARMS = (LOOP, NEUTRAL, TOLD, ANALYST)
CONTRASTS = (
    ("goal", TOLD, NEUTRAL),
    ("data", ANALYST, TOLD),
    ("neutral", NEUTRAL, LOOP),
    ("goal_loop", TOLD, LOOP),
)
JUDGES = ("ges", "pc_exo")  # the two that decide; plain PC is descriptive
#: A larger gap in the share of runs with a random pick confounds a primary.
MAX_RANDOM_GAP = 0.10

Interval = tuple[float, float, float]


@dataclass(frozen=True)
class Sweep:
    """One testbed's records and scores."""

    chamber: str
    k: int
    runs: int
    out: Path
    source: str


GLM = {
    "lt": Sweep("lt", 30, 60, Path("runs/goal-data-sweep"), "goal-data-lt-glm-5.3-flash"),
    "wt": Sweep("wt", 21, 80, Path("runs/goal-data-sweep"), "goal-data-wt-glm-5.3-flash"),
}
CHECK = {
    "lt": Sweep("lt", 30, 30, Path("runs/goal-topology-sweep"), f"goal-topology-lt-{V41}"),
    "wt": Sweep("wt", 21, 50, Path("runs/goal-wind-sweep"), f"goal-wind-wt-{V41}"),
}


def settings(chamber: str) -> tuple[tuple[str, int, str], ...]:
    """(estimator, rows, suffix of the row sampling). Equal rows only on the wind tunnel."""
    uniform = tuple((e, r, "") for r in (1500, 300) for e in (*JUDGES, "pc"))
    return uniform + (tuple((e, 1500, "-equal") for e in JUDGES) if chamber == "wt" else ())


def reading(ges: Interval, exo: Interval) -> str:
    """The registered reading of a primary."""
    if ges[2] < 0 and exo[2] < 0:
        return "REVERSES"
    above = (ges[1] > 0) + (exo[1] > 0)
    return ("NOT SHOWN", "DEPENDS ON THE ESTIMATOR", "HOLDS")[above]


def confounded(random_a: pd.Series, random_b: pd.Series) -> bool:
    """Do two arms differ too much in the share of runs with a random pick?"""
    return bool(abs((random_a > 0).mean() - (random_b > 0).mean()) > MAX_RANDOM_GAP)


def load(s: Sweep, est: str, rows: int, suffix: str) -> pd.DataFrame:
    d = pd.read_parquet(s.out / f"{s.source}-{est}-rows{rows}{suffix}.parquet")
    d = d[d["agent_name"].isin(ARMS)]
    assert (d["status"] == "ok").all() and (d["chamber"] == s.chamber).all()
    assert (d["budget_k"] == s.k).all()
    assert d.groupby("agent_name").size().to_dict() == dict.fromkeys(ARMS, s.runs)
    assert (d["rescore_blas_backend"] == BACKEND.get(est, "scipy-openblas")).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def rule(chamber: str, est: str, rows: int, suffix: str) -> np.ndarray:
    """The archived rule lists, scored on the same machine as the arms."""
    if chamber == "wt":
        return rule_scores(est, rows, suffix)
    if est == "ges":
        return designs(path("m7-rule-lt30", rows)).loc[30].to_numpy()
    return archived_rule(EXO_RUNS, "lt", 30, rows, est).to_numpy()


def coverage(s: Sweep) -> dict[str, np.ndarray]:
    """Variables covered by each distinct set, per arm."""
    d = pd.read_parquet(s.out / f"{s.source}.parquet")
    variable = default_resolver(s.chamber)
    bought = d["chosen_experiments"].map(parse_selection)
    n = bought.map(lambda names: covered(names, variable))
    first = ~pd.DataFrame({"arm": d["agent_name"], "set": bought.map(frozenset)}).duplicated()
    got = {a: n[first & (d["agent_name"] == a)].to_numpy(dtype=float) for a in ARMS}
    print(f"\n===== {s.chamber}: variables covered")
    for a in ARMS:
        q = d["agent_name"] == a
        print(f"  {a:18s} {n[q].mean():.1f} per run, {got[a].mean():.1f} over {len(got[a])} sets")
    return got


def main(sweeps: dict[str, Sweep]) -> None:
    got: dict[tuple[str, str, str, str], Interval] = {}
    clean: dict[tuple[str, str], Interval] = {}
    beats: dict[tuple[str, str], list[bool]] = {}
    gaps: dict[str, bool] = {}
    primaries = {"lt": (TOLD, NEUTRAL), "wt": (ANALYST, TOLD)}
    for chamber, s in sweeps.items():
        a, b = primaries[chamber]
        for est, rows, suffix in settings(chamber):
            d, r = load(s, est, rows, suffix), rule(chamber, est, rows, suffix)
            x = by_design(d)
            print(f"\n===== {chamber} {est} {rows} rows{suffix}   rule {r.mean():.3f} (n={len(r)})")
            print("  " + "  ".join(f"{m} {x[m].mean():.3f} (n={len(x[m])})" for m in ARMS))
            for c, m, n in CONTRASTS:
                interval = show(f"{m} - {n}", x[m], x[n])
                if rows == 1500:
                    got[chamber, c, est, suffix] = interval
            for m in ARMS:
                interval = show(f"{m} - rule", x[m], r)
                if rows == 1500 and est in JUDGES:
                    beats.setdefault((chamber, m), []).append(interval[1] > 0)
            if rows == 1500 and not suffix and est in JUDGES:
                kept = by_design(d[d["n_selection_fallbacks"] == 0])
                clean[chamber, est] = show(f"{a} - {b}, no random pick", kept[a], kept[b])
                picks = d.groupby("agent_name")["n_selection_fallbacks"]
                gaps[chamber] = confounded(picks.get_group(a), picks.get_group(b))

    cover = coverage(sweeps["lt"])
    coverage(sweeps["wt"])
    p4 = show("lt: told loop - neutral, variables", cover[TOLD], cover[NEUTRAL])

    g = reading(*(got["lt", "goal", j, ""] for j in JUDGES))
    w = reading(*(got["wt", "data", j, ""] for j in JUDGES))
    w_equal = reading(*(got["wt", "data", j, "-equal"] for j in JUDGES))
    print(f"\nG, the goal, light tunnel: {g}   (confounded: {gaps['lt']})")
    print(f"D, the data, wind tunnel: {w}   (equal rows: {w_equal}; confounded: {gaps['wt']})")
    for chamber in sweeps:
        print(f"  without random picks: {reading(*(clean[chamber, j] for j in JUDGES))}")
    winners = [key for key, won in beats.items() if all(won)]
    print(f"above the rule in every setting that decides: {winners or 'none'}")
    print("P1", g == "HOLDS")
    print("P2", w != "HOLDS")
    print("P3", not winners)
    print("P4", p4[1] > 0)


if __name__ == "__main__":
    main(CHECK if sys.argv[1:] == ["v41"] else GLM)

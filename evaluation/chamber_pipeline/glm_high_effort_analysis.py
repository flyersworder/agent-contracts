"""Does GLM's loop beat the coverage rule at `high` effort? The rules of
docs/superpowers/specs/2026-12-30-glm-high-effort-prereg.md.

    uv run python -m evaluation.chamber_pipeline.glm_high_effort_analysis

Written before any registered cell ran. GES scores are local/Accelerate, both PC
versions VPS/OpenBLAS; each contrast stays on one machine.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .analyze_headroom import default_resolver
from .feedback_exo_analysis import show
from .ges_feedback_analysis import BACKEND
from .goal_data_glm_analysis import JUDGES, Interval, rule
from .goal_topology_analysis import by_design
from .goal_wind_analysis import covered
from .rescore import parse_selection

LOOP, TOLD, RULE = "llm_pc", "llm_pc_goal", "coverage_max_ms"
ARMS = (LOOP, TOLD, RULE)
RUNS, K, SEED_START = 100, 30, 1000
OUT, SOURCE = Path("runs/glm-high-sweep"), "glm-high-lt-glm-5.3-flash"
SETTINGS = tuple((e, r) for r in (1500, 300) for e in (*JUDGES, "pc"))
#: A larger share of runs with a random pick confounds an arm's reading.
MAX_RANDOM_SHARE = 0.10


def reading(ges: Interval, exo: Interval) -> str:
    """The registered reading of an arm against the rule."""
    if ges[2] < 0 and exo[2] < 0:
        return "LOSES"
    above = (ges[1] > 0) + (exo[1] > 0)
    return ("NOT SHOWN", "DEPENDS ON THE ESTIMATOR", "BEATS THE RULE")[above]


def load(est: str, rows: int) -> pd.DataFrame:
    d = pd.read_parquet(OUT / f"{SOURCE}-{est}-rows{rows}.parquet")
    assert (d["status"] == "ok").all() and (d["chamber"] == "lt").all()
    assert (d["budget_k"] == K).all()
    assert d.groupby("agent_name").size().to_dict() == dict.fromkeys(ARMS, RUNS)
    assert (d.loc[d["agent_name"] != RULE, "reasoning_effort"] == "high").all()
    assert (d["rescore_blas_backend"] == BACKEND.get(est, "scipy-openblas")).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def main() -> None:
    got: dict[tuple[str, str, str], Interval] = {}
    clean: dict[tuple[str, str], Interval] = {}
    confounded: dict[str, bool] = {}
    for est, rows in SETTINGS:
        d = load(est, rows)
        x = by_design(d)
        print(f"\n===== lt {est} {rows} rows")
        print("  " + "  ".join(f"{m} {x[m].mean():.3f} (n={len(x[m])})" for m in ARMS))
        for a, b in ((LOOP, RULE), (TOLD, RULE), (TOLD, LOOP)):
            interval = show(f"{a} - {b}", x[a], x[b])
            if rows == 1500:
                got[a, b, est] = interval
        archived = rule("lt", est, rows, "")
        for a in (LOOP, TOLD):
            show(f"{a} - archived rule lists", x[a], archived)
        if rows == 1500 and est in JUDGES:
            kept = by_design(d[d["n_selection_fallbacks"].fillna(0) == 0])
            for a in (LOOP, TOLD):
                clean[a, est] = show(f"{a} - rule, no random pick", kept[a], kept[RULE])
                picks = d.loc[d["agent_name"] == a, "n_selection_fallbacks"]
                confounded[a] = bool((picks > 0).mean() > MAX_RANDOM_SHARE)

    d = pd.read_parquet(OUT / f"{SOURCE}.parquet")
    n = d["chosen_experiments"].map(lambda s: covered(parse_selection(s), default_resolver("lt")))
    print("\nvariables covered per run:", n.groupby(d["agent_name"]).mean().round(1).to_dict())
    for a in (LOOP, TOLD):
        r = reading(*(got[a, RULE, j] for j in JUDGES))
        c = reading(*(clean[a, j] for j in JUDGES))
        print(f"{a}: {r}   (without random picks: {c}; confounded: {confounded[a]})")
    print("P1", got[LOOP, RULE, "pc_exo"][1] > 0)
    print("P2", got[LOOP, RULE, "ges"][1] > 0)
    print("P3", not all(got[TOLD, LOOP, j][1] > 0 for j in JUDGES))


if __name__ == "__main__":
    main()

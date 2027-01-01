"""Does the data analyst gain once it is told how it is scored? The rules of
docs/superpowers/specs/2026-12-23-scoring-goal-prereg.md.

    uv run python -m evaluation.chamber_pipeline.scoring_goal_analysis

Written before any cell of the sweep was scored. GES scores are
local/Accelerate, PC + exogeneity scores are VPS/OpenBLAS.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .data_analyst_analysis import by_design, interaction, load, reading
from .feedback_exo_analysis import archived_rule, show
from .feedback_ges_analysis import designs, path
from .ges_feedback_analysis import BACKEND, EXO_RUNS
from .rescore import parse_selection

if TYPE_CHECKING:
    import numpy as np

OUT = Path("runs/scoring-goal-sweep")
SOURCE = "scoring-goal-lt-deepseek-v4.1-flash-1214"
LOOP, LOOP_GOAL, DATA, DATA_GOAL = "llm_pc", "llm_pc_goal", "data_analyst", "data_analyst_goal"
ARMS = (LOOP, LOOP_GOAL, DATA, DATA_GOAL)

Interval = tuple[float, float, float]


def variables_covered(names: list[str]) -> int:
    """Distinct perturbed variables in a light-tunnel list, reference excluded."""
    targets = {re.sub(r"_(strong|mid|weak)$", "", n.removeprefix("uniform_")) for n in names}
    return len(targets - {"reference"})


def contrasts(x: dict[str, np.ndarray], rule: np.ndarray) -> dict[str, Interval]:
    out = {
        "primary": show("told: analyst - loop", x[DATA_GOAL], x[LOOP_GOAL]),
        "goal_analyst": show("goal effect on the analyst", x[DATA_GOAL], x[DATA]),
        "goal_loop": show("goal effect on the loop", x[LOOP_GOAL], x[LOOP]),
        "rule_analyst": show("told analyst - rule", x[DATA_GOAL], rule),
        "rule_loop": show("told loop - rule", x[LOOP_GOAL], rule),
        "replication": show("replication: analyst - loop", x[DATA], x[LOOP]),
    }
    i = interaction(x[DATA_GOAL], x[DATA], x[LOOP_GOAL], x[LOOP])
    print(f"  {'interaction (goal: analyst - loop)':44s} {i[0]:+.3f} [{i[1]:+.3f}, {i[2]:+.3f}]")
    return out


def main() -> None:
    got: dict[str, dict[str, Interval]] = {}
    for rows in (1500, 300):
        for est in ("ges", "pc_exo"):
            if est == "ges":
                rule = designs(path("m7-rule-lt30", rows)).loc[30].to_numpy()
            else:
                rule = archived_rule(EXO_RUNS, "lt", 30, rows, est).to_numpy()
            d = load(OUT / f"{SOURCE}-{est}-rows{rows}.parquet", est)
            assert set(d["agent_name"]) == set(ARMS)
            x = {a: by_design(d, a) for a in ARMS}
            print(f"\n===== {est} {rows} rows   rule {rule.mean():.3f}")
            print("  " + "  ".join(f"{a} {v.mean():.3f}" for a, v in x.items()))
            c = contrasts(x, rule)
            clean = d[d["n_selection_fallbacks"] == 0]
            show(
                "told: analyst - loop, no fallback pick",
                by_design(clean, DATA_GOAL),
                by_design(clean, LOOP_GOAL),
            )
            # Not registered; added when the trace audit showed 11 distinct sets
            # in the told loop's 30 lists, before any score was read. Lists
            # that hold the same experiments in another order count once.
            sets = d["chosen_experiments"].map(lambda s: ",".join(sorted(parse_selection(s))))
            y = {
                a: g.to_numpy()
                for a, g in d.groupby(["agent_name", sets])["f1_rescored"].mean().groupby(level=0)
            }
            print("  one value per set: " + "  ".join(f"{a} n={len(v)}" for a, v in y.items()))
            show("told: analyst - loop, per set", y[DATA_GOAL], y[LOOP_GOAL])
            show("goal effect on the loop, per set", y[LOOP_GOAL], y[LOOP])
            show("told loop - rule, per set", y[LOOP_GOAL], rule)
            if rows == 1500:
                got[est] = c

    print("\n===== variables covered, of 29")
    d = pd.read_parquet(OUT / f"{SOURCE}.parquet")
    n = d["chosen_experiments"].map(parse_selection).map(variables_covered)
    v = {a: n[d["agent_name"] == a].to_numpy(dtype=float) for a in ARMS}
    print(
        "  " + "  ".join(f"{a} {s.mean():.1f} ({s.min():.0f}-{s.max():.0f})" for a, s in v.items())
    )
    covered = show("goal effect on the analyst", v[DATA_GOAL], v[DATA])
    show("goal effect on the loop", v[LOOP_GOAL], v[LOOP])
    show("told: analyst - loop", v[DATA_GOAL], v[LOOP_GOAL])

    def read(key: str, gain: str) -> str:
        return reading(got["ges"][key], got["pc_exo"][key], gain)

    primary = read("primary", "DATA ACCESS HELPS")
    rule_reading = read("rule_analyst", "BEATS THE RULE")
    print(f"\nPRIMARY: {primary}")
    print("goal effect on the analyst:", read("goal_analyst", "HELPS"))
    print("goal effect on the loop:", read("goal_loop", "HELPS"))
    print("told analyst - rule:", rule_reading)
    print("told loop - rule:", read("rule_loop", "BEATS THE RULE"))
    print("P1", covered[1] > 0)
    print("P2", all(got[e]["goal_analyst"][0] > 0 for e in BACKEND))
    print("P3", primary != "DATA ACCESS HELPS")
    print("P4", rule_reading != "BEATS THE RULE")
    print("P5", all(got[e]["replication"][0] < 0 for e in BACKEND))


if __name__ == "__main__":
    main()

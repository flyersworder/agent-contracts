"""PC-written against GES-written coverage feedback: the rules of
docs/superpowers/specs/2026-12-22-ges-feedback-prereg.md.

    uv run python -m evaluation.chamber_pipeline.ges_feedback_analysis

Written before any score of the sweep was read. GES scores are
local/Accelerate, PC + exogeneity scores are VPS/OpenBLAS; each contrast stays
on one machine.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .feedback_exo_analysis import CAPS, archived_rule, show
from .feedback_ges_analysis import designs, path
from .rescore import parse_selection

OUT = Path("runs/ges-feedback-2026-12-22")
EXO_RUNS = Path("runs/feedback-exo-2026-12-21")
SOURCE = "m7-ges-feedback-lt"
ARMS = ("ges_feedback", "adaptive_feedback", "llm_pc")
BACKEND = {"ges": "accelerate", "pc_exo": "scipy-openblas"}
STRONG_LIGHTS = ("uniform_red_strong", "uniform_blue_strong")

Interval = tuple[float, float, float]


def load(est: str, rows: int) -> pd.DataFrame:
    """One row per (arm, distinct design)."""
    d = pd.read_parquet(OUT / f"{SOURCE}-{est}-rows{rows}.parquet")
    assert (d["status"] == "ok").all() and (d["budget_k"] == 30).all()
    assert d.groupby("agent_name").size().to_dict() == dict.fromkeys(ARMS, 30)
    assert (d["rescore_blas_backend"] == BACKEND[est]).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return (
        d.groupby(["agent_name", "selection_key"])
        .agg(f1=("f1_rescored", "mean"), fallbacks=("n_selection_fallbacks", "min"))
        .reset_index()
    )


def verdict(gate: Interval, d: Interval, ges_loop: Interval) -> str:
    """The registered reading; each argument is (difference, low, high)."""
    if gate[2] >= 0:
        return "GATE FAILED: no loss to explain, primary not read"
    if d[1] > 0:
        return "PARTLY" if ges_loop[2] < 0 else "MATCHING EXPLAINS THE LOSS"
    if d[2] < 0:
        return "REVERSED"
    size = "excludes" if d[2] < -gate[0] else "does not exclude"
    return f"NOT SUPPORTED (the interval {size} an effect the size of the loss)"


def contrasts(f: pd.DataFrame, rule: pd.Series) -> dict[str, Interval]:
    x = {a: f.loc[f["agent_name"] == a, "f1"].to_numpy() for a in ARMS}
    print("  " + "  ".join(f"{a} {v.mean():.3f} (n={len(v)})" for a, v in x.items()))
    out = {
        "D": show("ges_feedback - adaptive_feedback", x["ges_feedback"], x["adaptive_feedback"]),
        "gate": show("adaptive_feedback - llm_pc", x["adaptive_feedback"], x["llm_pc"]),
        "ges_loop": show("ges_feedback - llm_pc", x["ges_feedback"], x["llm_pc"]),
    }
    for a in ARMS:
        show(f"{a} - rule", x[a], rule.to_numpy())
    return out


def main() -> None:
    for est in ("ges", "pc_exo"):
        for rows in CAPS:
            f = load(est, rows)
            if est == "ges":
                rule = designs(path("m7-rule-lt30", rows)).loc[30]
            else:
                rule = archived_rule(EXO_RUNS, "lt", 30, rows, est)
            print(f"\n== {est} {rows} rows  rule {rule.mean():.3f}")
            got = contrasts(f, rule)
            if est == "ges" and rows == 1500:
                print("  PRIMARY:", verdict(got["gate"], got["D"], got["ges_loop"]))
            print("  not registered: only lists with no fallback pick")
            contrasts(f[f["fallbacks"] == 0], rule)

    d = pd.read_parquet(OUT / f"{SOURCE}-ges-rows1500.parquet")
    lists = d["chosen_experiments"].map(parse_selection)
    print("\n== P4: share of lists that buy the entry")
    for entry in STRONG_LIGHTS:
        rate = lists.map(lambda names, e=entry: e in names).groupby(d["agent_name"]).mean()
        print(f"  {entry:22s} " + "  ".join(f"{a} {rate[a]:.2f}" for a in ARMS))
    print("fallback picks:", d.groupby("agent_name")["n_selection_fallbacks"].sum().to_dict())


if __name__ == "__main__":
    main()

"""Does an agent that analyses its data choose better experiments? The rules of
docs/superpowers/specs/2026-12-22-data-analyst-prereg.md.

    uv run python -m evaluation.chamber_pipeline.data_analyst_analysis

Written before any score of the sweep was read. GES scores are
local/Accelerate, PC + exogeneity scores are VPS/OpenBLAS; each contrast stays
on one machine.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from .feedback_exo_analysis import archived_rule, show
from .feedback_ges_analysis import designs, path
from .ges_feedback_analysis import BACKEND, EXO_RUNS
from .ges_feedback_analysis import OUT as DEC22
from .rescore import parse_selection

if TYPE_CHECKING:
    import numpy as np

OUT = Path("runs/data-analyst-sweep")
V4, V41 = "deepseek-v4-flash-0731", "deepseek-v4.1-flash-1214"
ARMS = {V41: ("data_analyst", "llm_pc", "adaptive_feedback"), V4: ("data_analyst", "llm_pc")}
ENTRIES = ("uniform_red_strong", "uniform_blue_strong")

Interval = tuple[float, float, float]


def load(file: Path, est: str) -> pd.DataFrame:
    d = pd.read_parquet(file)
    assert (d["status"] == "ok").all() and (d["budget_k"] == 30).all()
    assert (d.groupby("agent_name").size() == 30).all()
    assert (d["rescore_blas_backend"] == BACKEND[est]).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def by_design(d: pd.DataFrame, arm: str) -> np.ndarray:
    d = d[d["agent_name"] == arm]
    return d.groupby("selection_key")["f1_rescored"].mean().to_numpy()


def reading(ges: Interval, exo: Interval, gain: str = "DATA ACCESS HELPS") -> str:
    """The registered reading of one contrast under the two estimators."""
    above = (ges[1] > 0) + (exo[1] > 0)
    return ("NO GAIN SHOWN", "DEPENDS ON THE ESTIMATOR", gain)[above]


def interaction(a1: np.ndarray, l1: np.ndarray, a0: np.ndarray, l0: np.ndarray) -> Interval:
    """(a1 - l1) - (a0 - l0) with a 95% interval, Welch-Satterthwaite df."""
    from scipy import stats

    parts = [x.var(ddof=1) / len(x) for x in (a1, l1, a0, l0)]
    se = sum(parts) ** 0.5
    df = sum(parts) ** 2 / sum(
        p**2 / (len(x) - 1) for p, x in zip(parts, (a1, l1, a0, l0), strict=True)
    )
    d = float(a1.mean() - l1.mean() - a0.mean() + l0.mean())
    h = float(stats.t.ppf(0.975, df)) * se
    return d, d - h, d + h


def main() -> None:
    primary: dict[tuple[str, str], Interval] = {}
    means: dict[tuple[str, str], float] = {}
    p4: Interval | None = None
    for rows in (1500, 300):
        for est in ("ges", "pc_exo"):
            if est == "ges":
                rule = designs(path("m7-rule-lt30", rows)).loc[30].to_numpy()
            else:
                rule = archived_rule(EXO_RUNS, "lt", 30, rows, est).to_numpy()
            print(f"\n===== {est} {rows} rows   rule {rule.mean():.3f} (n={len(rule)})")
            cells: dict[tuple[str, str], np.ndarray] = {}
            for model, arms in ARMS.items():
                d = load(OUT / f"data-analyst-lt-{model}-{est}-rows{rows}.parquet", est)
                x = {a: by_design(d, a) for a in arms}
                if model == V4:
                    old = load(DEC22 / f"m7-ges-feedback-lt-{est}-rows{rows}.parquet", est)
                    x["adaptive_feedback"] = by_design(old, "adaptive_feedback")
                cells |= {(model, a): v for a, v in x.items()}
                print(f" {model}  " + "  ".join(f"{a} {v.mean():.3f}" for a, v in x.items()))
                al = show("analyst - loop", x["data_analyst"], x["llm_pc"])
                ar = show("analyst - rule", x["data_analyst"], rule)
                af = show("analyst - coverage feedback", x["data_analyst"], x["adaptive_feedback"])
                show("loop - rule", x["llm_pc"], rule)
                show("coverage feedback - loop", x["adaptive_feedback"], x["llm_pc"])
                clean = d[d["n_selection_fallbacks"] == 0]
                show(
                    "analyst - loop, no fallback pick",
                    by_design(clean, "data_analyst"),
                    by_design(clean, "llm_pc"),
                )
                if model == V41:
                    one = d[d["providers_used"] == "Doubleword"]
                    show(
                        "analyst - loop, one provider (expl.)",
                        by_design(one, "data_analyst"),
                        by_design(one, "llm_pc"),
                    )
                if rows == 1500:
                    means[model, est] = float(x["data_analyst"].mean())
                    if model == V41:
                        primary["loop", est], primary["rule", est] = al, ar
                        if est == "ges":
                            p4 = af
            c = cells
            i = interaction(
                c[V41, "data_analyst"], c[V41, "llm_pc"], c[V4, "data_analyst"], c[V4, "llm_pc"]
            )
            print(f" MODEL (V4.1 gain - V4 gain) {i[0]:+.3f} [{i[1]:+.3f}, {i[2]:+.3f}]")

    r1 = reading(primary["loop", "ges"], primary["loop", "pc_exo"])
    r2 = reading(primary["rule", "ges"], primary["rule", "pc_exo"], "BEATS THE RULE")
    p3 = all(means[V41, e] >= means[V4, e] for e in BACKEND)
    assert p4 is not None
    print(f"\nPRIMARY (V4.1, 1500 rows), analyst - loop: {r1}\nanalyst - rule: {r2}")
    print("P1", r1 != "DATA ACCESS HELPS", "P2", r2 != "BEATS THE RULE", "P3", p3)
    print(f"P4 point {p4[0] > 0}, interval above zero {p4[1] > 0}")

    print("\n== share of lists that buy the strong light entry")
    for model in ARMS:
        d = pd.read_parquet(OUT / f"data-analyst-lt-{model}.parquet")
        lists = d["chosen_experiments"].map(parse_selection)
        for entry in ENTRIES:
            rate = lists.map(lambda names, e=entry: e in names).groupby(d["agent_name"]).mean()
            print(f"  {model} {entry} " + "  ".join(f"{a} {v:.2f}" for a, v in rate.items()))


if __name__ == "__main__":
    main()

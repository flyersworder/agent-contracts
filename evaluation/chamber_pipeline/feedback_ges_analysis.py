"""Feedback arms under GES: the rules of
docs/superpowers/specs/2026-12-22-feedback-ges-rescore-prereg.md.

    uv run python -m evaluation.chamber_pipeline.feedback_ges_analysis

Reads the outputs of `feedback_ges_rescore.sh`. Sources not scored yet are
skipped and named.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .feedback_exo_analysis import CAPS, SOURCES, show

OUT = Path("runs/feedback-ges-2026-12-22")
RULE = {"lt": "m7-rule-lt30", "wt": "m7-rule-wt"}
#: Local/Accelerate GES scores at 1500 rows from before this registration.
ARCHIVE = {
    "m7-rule-lt30": "runs/rescored-rule-lt30-mac-ges-rows1500.parquet",
    "m7-blackboard-feedback-lt": "runs/rescored-bbfb-lt-ges-rows1500.parquet",
}
NEW_LT = ("m7-effect-lt", "m7-adaptive-lt")


def path(source: str, rows: int) -> Path:
    return OUT / f"{source}-ges-rows{rows}.parquet"


def designs(file: Path | str) -> pd.Series:
    """GES F1 per (budget, arm, distinct design)."""
    d = pd.read_parquet(file)
    d = d[(d["status"] == "ok") & d["chosen_experiments"].notna()]
    assert (d["rescore_blas_backend"] == "accelerate").all()
    assert (d["n_pc_seeds"] == 9).all()
    f1 = d.groupby(["budget_k", "agent_name", "selection_key"])["f1_rescored"].mean()
    assert not f1.isna().any()
    return f1


def wiring_check() -> None:
    for source, old in ARCHIVE.items():
        a, b = designs(path(source, 1500)), designs(old)
        assert a.index.equals(b.index), f"{source}: designs differ"
        gap = float((a - b).abs().max())
        assert gap < 1e-9, f"{source}: max gap {gap}"
        print(f"wiring check: {source}, {len(a)} designs equal the archived GES scores")


def primary_verdict(uppers: list[float]) -> str:
    """Registered reading of coverage feedback - rule on the two new LT runs."""
    below = sum(u < 0 for u in uppers)
    return {0: "ONE RUN", len(uppers): "A PATTERN"}.get(below, "MIXED")


def main() -> None:
    wiring_check()
    uppers = {}
    for rows in CAPS:
        for source, (chamber, arms) in SOURCES.items():
            if not (path(source, rows).exists() and path(RULE[chamber], rows).exists()):
                print(f"\n== {source} {rows} rows: not scored yet")
                continue
            f1, rule = designs(path(source, rows)), designs(path(RULE[chamber], rows))
            for k in f1.index.unique("budget_k"):
                r = rule.loc[k].to_numpy()
                loop = f1.loc[k, "llm_pc"].to_numpy()
                means = "  ".join(f"{a} {f1.loc[k, a].mean():.3f}" for a in arms)
                print(f"\n== {source} k={k} {rows} rows  rule {r.mean():.3f}  {means}")
                for arm in arms:
                    x = f1.loc[k, arm].to_numpy()
                    _, _, hi = show(f"{arm} - rule", x, r)
                    if arm == "adaptive_feedback" and source in NEW_LT and rows == 1500:
                        uppers[source] = hi
                    if arm != "llm_pc":
                        show(f"{arm} - llm_pc", x, loop)
    if len(uppers) == len(NEW_LT):
        print("\nPRIMARY:", primary_verdict(list(uppers.values())))


if __name__ == "__main__":
    main()

r"""Feedback arms under plain PC and PC + manipulable exogeneity.

Reads the outputs of `feedback_exo_rescore.sh` and applies the rules in
docs/superpowers/specs/2026-12-21-feedback-exo-rescore-prereg.md:

    uv run python -m evaluation.chamber_pipeline.feedback_exo_analysis \
        runs/feedback-exo-2026-12-21

`runs_dir` must also hold (or link to) `estimator-probe-2026-09-25/`. Sources
that have not been scored yet are skipped and named. The contrasts under
"NOT REGISTERED" were chosen after the registered results were seen.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
from scipy import stats

from .lownego_analysis import welch

if TYPE_CHECKING:
    import numpy as np

CAPS = (300, 1500)
MODES = {"pc": "plain", "pc_exo": "exo"}
SOURCES = {
    "m7-effect-lt": ("lt", ("effect_feedback", "adaptive_feedback", "llm_pc")),
    "m7-adaptive-lt": ("lt", ("adaptive_feedback", "llm_pc")),
    "m7-blackboard-feedback-lt": (
        "lt",
        ("adaptive_feedback", "blackboard_feedback", "shared_blackboard", "llm_pc"),
    ),
    "m7-adaptive-wt": ("wt", ("adaptive_feedback", "llm_pc")),
    "m7-adaptive-wt2": ("wt", ("adaptive_feedback", "llm_pc")),
}
RULE = {"lt": "coverage_max_ms", "wt": "wt_coverage_max"}
#: Which designs belong to which arm. Its `f1` column is the plain-PC 300-row
#: corpus value repeated in every setting, so scores never come from here.
DESIGNS = "estimator-probe-2026-09-25/designs-1662.parquet"
#: The VPS score of each design under each (cap, mode).
SCORES = "estimator-probe-2026-09-25/vps-exo-pass.jsonl"


def path(runs: Path, source: str, est: str, rows: int) -> Path:
    return runs / f"fbexo-{source}-{est}-rows{rows}.parquet"


def load(runs: Path, source: str, rows: int) -> pd.DataFrame:
    """One row per (budget, arm, distinct design), both estimators side by side."""
    keys = ["budget_k", "agent_name", "selection_key"]
    out = None
    for est in MODES:
        d = pd.read_parquet(path(runs, source, est, rows))
        d = d[(d["status"] == "ok") & d["chosen_experiments"].notna()]
        assert (d["rescore_blas_backend"] == "scipy-openblas").all()
        assert (d["n_pc_seeds"] == 9).all()
        g = d.groupby(keys)[["f1_rescored", "f1_skeleton_rescored"]].mean()
        g.columns = pd.Index([est, f"{est}_skel"])
        out = g if out is None else out.join(g, how="outer", validate="1:1")
    assert out is not None and not out.isna().any().any()
    return out.reset_index()


def archived_rule(runs: Path, chamber: str, k: int, rows: int, est: str) -> pd.Series:
    """Archived VPS F1 of the rule's lists, indexed by design."""
    d = pd.read_parquet(runs / DESIGNS)
    d = d[(d["chamber"] == chamber) & (d["budget_k"] == k) & (d["agent_name"] == RULE[chamber])]
    v = pd.read_json(runs / SCORES, lines=True)
    v = v[(v["chamber"] == chamber) & (v["cap"] == rows) & (v["mode"] == MODES[est])]
    assert (v["blas"] == "scipy-openblas").all()
    out = v.set_index("design_key")["f1"].reindex(d["design_key"].unique())
    assert len(out) and not out.isna().any()
    return out


def wiring_check(runs: Path) -> None:
    """The rule lists re-scored in this pass must equal the archived VPS scores."""
    for rows in CAPS:
        for est in MODES:
            d = pd.read_parquet(path(runs, "m7-coverage-ms", est, rows))
            here = d[d["agent_name"] == "coverage_max_ms"].set_index("design_key")["f1_rescored"]
            there = archived_rule(runs, "lt", 30, rows, est)
            assert len(here) == 30 and set(here.index) == set(there.index), "rule lists differ"
            gap = float((here - there).abs().max())
            assert gap < 1e-9, f"{est} {rows}: max gap {gap}"
    print("wiring check: 30 rule lists x 4 settings equal the archived VPS scores\n")


def show(label: str, a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    diff, lo, hi, mde = welch(a, b)
    mark = "R" if abs(diff) > mde else " "
    print(f"  {label:44s} {diff:+.3f} [{lo:+.3f}, {hi:+.3f}] MDE {mde:.3f} {mark}")
    return diff, lo, hi


def primary_verdict(gain: tuple[float, float, float], exo: tuple[float, float, float]) -> str:
    """The registered reading of G and of effect - loop under pc_exo."""
    if gain[1] > 0:
        return "PARTLY" if exo[2] < 0 else "THE ESTIMATOR EXPLAINS THE LOSS"
    return "REFUTED" if gain[2] < 0 else "NOT SHOWN"


def main(runs: Path) -> None:
    wiring_check(runs)
    for source, (chamber, arms) in SOURCES.items():
        if not all(path(runs, source, e, r).exists() for e in MODES for r in CAPS):
            print(f"== {source}: not scored yet\n")
            continue
        for rows in CAPS:
            f = load(runs, source, rows)
            for k in sorted(f["budget_k"].unique()):
                sub = {a: f[(f["budget_k"] == k) & (f["agent_name"] == a)] for a in arms}
                n = "/".join(str(len(sub[a])) for a in arms)
                print(f"== {source}  {chamber} k={k}  {rows} rows  designs {n}")
                for a in arms:
                    print(
                        f"  {a:20s} pc {sub[a]['pc'].mean():.3f}  exo {sub[a]['pc_exo'].mean():.3f}"
                    )
                got: dict[str, tuple[float, float, float]] = {}
                pairs = [(a, "llm_pc") for a in arms if a != "llm_pc"]
                if "effect_feedback" in arms:
                    pairs.append(("effect_feedback", "adaptive_feedback"))
                for a, b in pairs:
                    for col in ("pc", "pc_exo", "pc_skel", "pc_exo_skel"):
                        got[f"{a}-{b}:{col}"] = show(
                            f"{a} - {b} {col}", sub[a][col].to_numpy(), sub[b][col].to_numpy()
                        )
                    got[f"{a}-{b}:G"] = show(
                        f"  G: change in {a} - {b}",
                        (sub[a]["pc_exo"] - sub[a]["pc"]).to_numpy(),
                        (sub[b]["pc_exo"] - sub[b]["pc"]).to_numpy(),
                    )
                for a in arms:
                    for est in MODES:
                        show(
                            f"{a} - rule {est}",
                            sub[a][est].to_numpy(),
                            archived_rule(runs, chamber, int(k), rows, est).to_numpy(),
                        )
                if source == "m7-effect-lt" and rows == 300:
                    key = "effect_feedback-llm_pc"
                    print("  PRIMARY:", primary_verdict(got[f"{key}:G"], got[f"{key}:pc_exo"]))
                print()


def unregistered(runs: Path, ges_runs: Path) -> None:
    """Checks added after the registered results: not predictions, not tests of them."""
    print("NOT REGISTERED")
    lt = ("m7-effect-lt", "m7-adaptive-lt", "m7-blackboard-feedback-lt")
    for rows in CAPS:
        f = pd.concat([load(runs, s, rows) for s in lt])
        rule = archived_rule(runs, "lt", 30, rows, "pc_exo").to_numpy()
        fb = f[f["agent_name"] == "adaptive_feedback"]["pc_exo"].to_numpy()
        loop = f[f["agent_name"] == "llm_pc"]["pc_exo"].to_numpy()
        print(f"== three LT runs together, {rows} rows, pc_exo")
        show("adaptive_feedback - rule", fb, rule)
        show("adaptive_feedback - llm_pc", fb, loop)
        ring = load(runs, lt[2], rows).set_index("agent_name")
        for est in MODES:
            show(
                f"blackboard_feedback - adaptive_feedback {est}",
                ring.loc["blackboard_feedback", est].to_numpy(),
                ring.loc["adaptive_feedback", est].to_numpy(),
            )

    tests = []
    for source, (chamber, arms) in SOURCES.items():
        for rows in CAPS:
            f = load(runs, source, rows)
            for k in sorted(f["budget_k"].unique()):
                rule = archived_rule(runs, chamber, int(k), rows, "pc_exo").to_numpy()
                for arm in (a for a in arms if a.endswith("_feedback")):
                    x = f[(f["budget_k"] == k) & (f["agent_name"] == arm)]["pc_exo"].to_numpy()
                    p = float(stats.ttest_ind(x, rule, equal_var=False).pvalue)
                    tests.append((p, f"{source} k={k} {rows} {arm}", x.mean() - rule.mean()))
    print(f"== feedback - rule under pc_exo, Holm over all {len(tests)} contrasts")
    worst = 0.0
    for i, (p, label, diff) in enumerate(sorted(tests)):
        worst = min(1.0, max(worst, p * (len(tests) - i)))
        print(f"  {label:58s} {diff:+.3f}  Holm p {worst:.4f}")

    # Both files were scored on the same Mac (Accelerate); never mix with the VPS.
    arms_ges = pd.read_parquet(ges_runs / "rescored-bbfb-lt-ges-rows1500.parquet")
    rule_ges = pd.read_parquet(ges_runs / "rescored-rule-lt30-mac-ges-rows1500.parquet")
    for d in (arms_ges, rule_ges):
        assert (d["rescore_blas_backend"] == "accelerate").all()
    g = arms_ges.groupby(["agent_name", "design_key"])["f1_rescored"].mean()
    r = rule_ges.groupby("design_key")["f1_rescored"].mean().to_numpy()
    print("== GES, LT k=30, 1500 rows (the blackboard-feedback run only)")
    for arm in ("adaptive_feedback", "blackboard_feedback"):
        show(f"{arm} - llm_pc", g[arm].to_numpy(), g["llm_pc"].to_numpy())
        show(f"{arm} - rule", g[arm].to_numpy(), r)


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/feedback-exo-2026-12-21")
    main(root)
    unregistered(root, Path("runs"))

"""One pass or a loop, told the goal or not, at `low` or `high` effort. The rules of
docs/superpowers/specs/2026-12-31-loop-goal-effort-prereg.md.

    uv run python -m evaluation.chamber_pipeline.loop_goal_effort_analysis prepare
    (score with data_analyst_rescore.sh)
    uv run python -m evaluation.chamber_pipeline.loop_goal_effort_analysis analyze

Written before any registered cell ran. GES scores are local/Accelerate, both PC
versions VPS/OpenBLAS; each contrast stays on one machine.
"""

from __future__ import annotations

import random
import sys
from itertools import product
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
from scipy import stats

from .analyze_headroom import default_resolver
from .ges_feedback_analysis import BACKEND
from .glm_high_effort_analysis import MAX_RANDOM_SHARE, Interval, reading
from .goal_topology_analysis import by_design
from .goal_wind_analysis import covered
from .rescore import parse_selection
from .strong_rule import OUT as RULE_DIR
from .strong_rule import RULE, STRONG, strength
from .strong_rule import SOURCE as RULE_SOURCE

if TYPE_CHECKING:
    from collections.abc import Callable

OUT = Path("runs/loop-goal-sweep")
SOURCES = {e: f"loop-goal-{e}-lt-deepseek-v4.1-flash-1214" for e in ("low", "high")}
#: arm -> (is a loop, is told the goal)
ARMS = {
    "one_shot": (0, 0),
    "one_shot_goal": (0, 1),
    "llm_pc": (1, 0),
    "llm_pc_goal": (1, 1),
}
RUNS, K = 50, 30
JUDGES = ("ges", "pc_exo")
SETTINGS = tuple((e, r) for r in (1500, 300) for e in (*JUDGES, "pc"))
#: A tie is called one only when both intervals stay inside this margin.
MARGIN = 0.015

Cell = tuple[int, int, int]  # loop, told, high effort
FACTORS = ("loop", "goal", "effort")
CELLS: tuple[Cell, ...] = tuple((a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1))


def weights(*factors: int) -> dict[Cell, float]:
    """The contrast of one factor's main effect, or of an interaction.

    Each is an average of differences, so it is on the scale of F1.
    """
    out = {}
    for cell in CELLS:
        sign = np.prod([1 if cell[f] else -1 for f in factors])
        out[cell] = float(sign) / 2 ** (3 - len(factors))
    return out


def simple(factor: int, fixed: dict[int, int]) -> dict[Cell, float]:
    """One factor's effect with the other two held at the given levels."""
    return {
        c: (1.0 if c[factor] else -1.0) for c in CELLS if all(c[f] == v for f, v in fixed.items())
    }


def contrast[C](x: dict[C, np.ndarray], w: dict[C, float]) -> Interval:
    """A weighted sum of cell means with its Welch-Satterthwaite 95% interval.

    A cell whose runs all bought one list has no spread between lists; it enters
    as a fixed value.
    """
    d = float(sum(v * x[c].mean() for c, v in w.items()))
    varied = [
        (v**2 * x[c].var(ddof=1) / len(x[c]), len(x[c])) for c, v in w.items() if len(x[c]) > 1
    ]
    var = sum(p for p, _ in varied)
    if not var > 0:
        raise ValueError("no spread between lists in any cell")
    df = var**2 / sum(p**2 / (n - 1) for p, n in varied)
    half = float(stats.t.ppf(0.975, df) * np.sqrt(var))
    return d, d - half, d + half


def verdict(ges: Interval, exo: Interval) -> str:
    """The registered reading: `strength`'s, with a tie named when it is bounded."""
    got = strength(ges, exo)
    inside = all(i[1] > -MARGIN and i[2] < MARGIN for i in (ges, exo))
    return "NO MEANINGFUL DIFFERENCE" if got == "NOT SHOWN" and inside else got


def load(effort: str, est: str, rows: int) -> pd.DataFrame:
    d = pd.read_parquet(OUT / f"{SOURCES[effort]}-{est}-rows{rows}.parquet")
    assert (d["status"] == "ok").all() and (d["budget_k"] == K).all()
    assert d.groupby("agent_name").size().to_dict() == dict.fromkeys(ARMS, RUNS)
    assert (d["reasoning_effort"] == effort).all()
    assert (d["rescore_blas_backend"] == BACKEND.get(est, "scipy-openblas")).all()
    assert (d["n_pc_seeds"] == 9).all() and not d["f1_rescored"].isna().any()
    return d


def prepare() -> None:
    """Put each one-pass list in its run's own random order.

    A list bought in one call has no order; the harness buys it in menu order.
    Order alone moves one list's score by about 0.01 (sd), and one pass often
    repeats a list, so a single order would turn that noise into a fixed error.
    """
    for source in SOURCES.values():
        d = pd.read_parquet(OUT / "raw" / f"{source}.parquet")
        for i in d.index[d["agent_name"].str.startswith("one_shot")]:
            names = parse_selection(d.at[i, "chosen_experiments"])
            random.Random(f"one-pass-order:{d.at[i, 'seed']}").shuffle(names)
            d.at[i, "chosen_experiments"] = ",".join(names)
        d.to_parquet(OUT / f"{source}.parquet", index=False)


def by_run(d: pd.DataFrame) -> dict[str, np.ndarray]:
    return {str(a): g["f1_rescored"].to_numpy() for a, g in d.groupby("agent_name")}


def cells(
    frames: dict[str, pd.DataFrame],
    unit: Callable[[pd.DataFrame], dict[str, np.ndarray]] = by_run,
) -> dict[Cell, np.ndarray]:
    return {
        (*ARMS[arm], int(effort == "high")): f1
        for effort, d in frames.items()
        for arm, f1 in unit(d).items()
    }


def name(cell: Cell) -> str:
    loop, told, high = cell
    return f"{('one pass', 'loop')[loop]}{', told' * told} ({('low', 'high')[high]})"


def line(label: str, i: Interval) -> Interval:
    print(f"  {label:44s} {i[0]:+.3f} [{i[1]:+.3f}, {i[2]:+.3f}]")
    return i


def analyze() -> None:
    main_effects: dict[tuple[str, str], Interval] = {}
    clean: dict[tuple[str, str], Interval] = {}
    lists: dict[tuple[str, str], Interval] = {}
    rules: dict[tuple[Cell, str, str], Interval] = {}
    for est, rows in SETTINGS:
        frames = {e: load(e, est, rows) for e in SOURCES}
        x = cells(frames)
        per_list = cells(frames, by_design)
        print(f"\n===== lt {est} {rows} rows")
        for c in sorted(x):
            n = len(per_list[c])
            print(
                f"  {name(c):24s} {x[c].mean():.3f}  {n} distinct list(s),"
                f" mean over them {per_list[c].mean():.3f}"
            )
        for f, label in enumerate(FACTORS):
            i = line(f"{label}, averaged over the other two", contrast(x, weights(f)))
            if rows == 1500:
                main_effects[label, est] = i
            i = line(f"{label}, over distinct lists", contrast(per_list, weights(f)))
            if rows == 1500:
                lists[label, est] = i
        for a, b in ((0, 1), (0, 2), (1, 2)):
            line(f"{FACTORS[a]} x {FACTORS[b]}", contrast(x, weights(a, b)))
        for f in range(3):
            others = [g for g in range(3) if g != f]
            for levels in product((0, 1), repeat=2):
                fixed = dict(zip(others, levels, strict=True))
                where = ", ".join(f"{FACTORS[g]}={v}" for g, v in fixed.items())
                line(f"{FACTORS[f]} at {where}", contrast(x, simple(f, fixed)))
        if est in JUDGES:
            r = pd.read_parquet(RULE_DIR / f"{RULE_SOURCE}-{est}-rows{rows}.parquet")
            for rule in (RULE, STRONG):
                f1 = r[(r["budget_k"] == K) & (r["agent_name"] == rule)]["f1_rescored"].to_numpy()
                for c in sorted(x):
                    pair = {"version": x[c], "rule": f1}
                    i = line(f"{name(c)} - {rule}", contrast(pair, {"version": 1.0, "rule": -1.0}))
                    if rows == 1500:
                        rules[c, rule, est] = i
            if rows == 1500:
                kept = cells({e: d[d["n_selection_fallbacks"] == 0] for e, d in frames.items()})
                if len(kept) == len(CELLS):
                    for f, label in enumerate(FACTORS):
                        clean[label, est] = contrast(kept, weights(f))

    resolver = default_resolver("lt")
    strong = pd.read_parquet(RULE_DIR / f"{RULE_SOURCE}.parquet")
    strong = strong[(strong["budget_k"] == K) & (strong["agent_name"] == STRONG)]
    strong_set = set(parse_selection(strong["chosen_experiments"].iloc[0]))
    print("\nper run: variables covered (reference included), strong entries, share buying exactly")
    print("the full-strength list, share with at least 29 of its 30 entries,")
    print("random picks, replies asked again, output tokens, cost")
    for effort, source in SOURCES.items():
        d = pd.read_parquet(OUT / f"{source}.parquet")
        for arm, g in d.groupby("agent_name"):
            bought = [parse_selection(s) for s in g["chosen_experiments"]]
            n_strong = np.mean([sum(n.endswith("_strong") for n in b) for b in bought])
            same = np.mean([strong_set == set(b) for b in bought])
            near = np.mean([len(strong_set & set(b)) >= K - 1 for b in bought])
            share = float((g["n_selection_fallbacks"] > 0).mean())
            print(
                f"  {effort:4s} {arm:14s} {np.mean([covered(b, resolver) for b in bought]):.1f}"
                f"  {n_strong:.1f}  {same:.0%}  {near:.0%}  {g['n_selection_fallbacks'].sum():.0f}"
                f"  {g['n_selection_reminders'].sum():.0f}  {g['tokens_out'].mean():.0f}"
                f"  ${g['cost_usd'].mean():.4f}{'  CONFOUNDED' * (share > MAX_RANDOM_SHARE)}"
            )
    print()
    got = {k: verdict(*(main_effects[k, j] for j in JUDGES)) for k in FACTORS}
    for label in FACTORS:
        without = "cannot be computed: a version has a random pick in every run"
        if all((label, j) in clean for j in JUDGES):
            without = verdict(*(clean[label, j] for j in JUDGES))
        print(f"{label}: {got[label]}   (without random picks: {without})")
        print(f"  over distinct lists: {verdict(*(lists[label, j] for j in JUDGES))}")
    against = {
        (c, r): reading(*(rules[c, r, j] for j in JUDGES)) for c in CELLS for r in (RULE, STRONG)
    }
    for (c, rule), v in against.items():
        print(f"{name(c)} against {rule}: {v}")
    print("P1", got["loop"] != "HELPS")
    print("P2", got["goal"] == "HELPS")
    print("P3", got["effort"] == "HELPS")
    print("P4", not any(v == "BEATS THE RULE" for (_, r), v in against.items() if r == STRONG))


if __name__ == "__main__":
    {"prepare": prepare, "analyze": analyze}[sys.argv[1]]()

"""Do the missing strong light experiments cause the GES loss of coverage feedback?

Pre-registered in docs/superpowers/specs/2026-12-22-strong-light-swap-prereg.md.

    uv run python -m evaluation.chamber_pipeline.strong_light_swap build
    bash evaluation/chamber_pipeline/strong_light_swap.sh
    uv run python -m evaluation.chamber_pipeline.strong_light_swap analyze
"""

from __future__ import annotations

import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from .menu_taxonomy import experiment_variable
from .oracle_probe import LT_SOURCE_VARIABLES
from .rescore import design_key, parse_selection

RUNS = Path("runs")
OUT = RUNS / "strong-light-swap-2026-12-22"
SOURCES = ("m7-effect-lt", "m7-adaptive-lt", "m7-blackboard-feedback-lt")
LIGHTS = ("red", "blue")
REFERENCE = "uniform_reference"
LOSS = 0.071  # loop - coverage feedback, GES, 1500 rows, mean of the three runs


def entry(light: str, strength: str) -> str:
    return f"uniform_{light}_{strength}"


def swap_in(names: list[str], rng: random.Random) -> tuple[list[str], list[str]] | None:
    """The list with its missing red/blue lights added at `strong` and at `mid`.

    Each replaces, in position, an experiment on a non-light variable that the
    list still buys at least twice. None if the list needs no swap, already
    holds a needed `mid` entry, or has too few such experiments.
    """
    missing = [c for c in LIGHTS if entry(c, "strong") not in names]
    if not missing or any(entry(c, "mid") in names for c in missing):
        return None
    counts = Counter(experiment_variable(e) for e in names if e != REFERENCE)
    order = [i for i, e in enumerate(names) if e != REFERENCE]
    rng.shuffle(order)
    slots: list[int] = []
    for i in order:
        variable = experiment_variable(names[i])
        if len(slots) == len(missing):
            break
        if variable not in LT_SOURCE_VARIABLES and counts[variable] > 1:
            counts[variable] -= 1
            slots.append(i)
    if len(slots) < len(missing):
        return None
    strong, mild = list(names), list(names)
    for i, light in zip(slots, missing, strict=True):
        strong[i], mild[i] = entry(light, "strong"), entry(light, "mid")
    return strong, mild


def weaken(names: list[str]) -> list[str] | None:
    """The list with strong red/blue replaced by `mid`; None if not applicable."""
    held = [c for c in LIGHTS if entry(c, "strong") in names]
    if not held or any(entry(c, "mid") in names for c in held):
        return None
    to = {entry(c, "strong"): entry(c, "mid") for c in held}
    return [to.get(e, e) for e in names]


def build() -> None:
    rows, skipped = [], Counter[str]()
    for source in SOURCES:
        d = pd.read_parquet(RUNS / f"{source}.parquet")
        d = d[(d["status"] == "ok") & (d["budget_k"] == 30)]
        for arm, tag in (("adaptive_feedback", "fb"), ("llm_pc", "loop")):
            for r in d[d["agent_name"] == arm].itertuples():
                names = parse_selection(r.chosen_experiments)
                pair = f"{source}/{arm}/{r.seed}"
                if tag == "fb":
                    pairs = swap_in(names, random.Random(pair))
                    new = None if pairs is None else {"strong": pairs[0], "mild": pairs[1]}
                else:
                    weak = weaken(names)
                    new = None if weak is None else {"mild": weak}
                if new is None:
                    skipped[tag] += 1
                    continue
                for label, lst in {"original": names, **new}.items():
                    assert len(set(lst)) == len(names) == 30
                    rows.append(
                        {
                            "chamber": "lt",
                            "configuration": "standard",
                            "status": "ok",
                            "budget_k": 30,
                            "agent_name": f"{tag}_{label}",
                            "pair": pair,
                            "n_swapped": len(set(new["mild"]) - set(names)),
                            "chosen_experiments": ",".join(lst),
                        }
                    )
    OUT.mkdir(parents=True, exist_ok=True)
    out = pd.DataFrame(rows)
    out.to_parquet(OUT / "lists.parquet", index=False)
    print(out.groupby("agent_name")["n_swapped"].agg(["size", "mean"]).round(2).to_string())
    print("left out:", dict(skipped))


def paired(label: str, diff: pd.Series) -> tuple[float, float, float]:
    half = stats.t.ppf(0.975, len(diff) - 1) * diff.std(ddof=1) / np.sqrt(len(diff))
    mean = float(diff.mean())
    print(f"  {label:26s} {mean:+.3f} [{mean - half:+.3f}, {mean + half:+.3f}] n={len(diff)}")
    return mean, float(mean - half), float(mean + half)


def analyze() -> None:
    lists = pd.read_parquet(OUT / "lists.parquet")
    lists["design_key"] = [
        design_key("lt", "standard", parse_selection(x)) for x in lists["chosen_experiments"]
    ]
    for est in ("ges", "pc_exo"):
        for rows in (1500, 300):
            file = OUT / f"{est}-rows{rows}-bykey.parquet"
            if not file.exists():
                print(f"== {est} {rows} rows: not scored yet")
                continue
            by = pd.read_parquet(file)
            assert set(by["blas_backend"]) == {"accelerate"}
            assert set(by["rescore_pc_max_rows"]) == {rows}
            assert (by.groupby("design_key").size() == 9).all()
            f1 = lists["design_key"].map(by.groupby("design_key")["f1"].mean())
            assert not f1.isna().any()
            w = lists.assign(f1=f1).pivot(index="pair", columns="agent_name", values="f1")
            fb, loop = w.dropna(subset=["fb_original"]), w.dropna(subset=["loop_original"])
            print(f"== {est} {rows} rows", w.mean().round(3).to_dict())
            main = paired("fb_strong - fb_mild", fb["fb_strong"] - fb["fb_mild"])
            gain = paired("fb_strong - original", fb["fb_strong"] - fb["fb_original"])
            paired("fb_mild - original", fb["fb_mild"] - fb["fb_original"])
            paired("loop_mild - original", loop["loop_mild"] - loop["loop_original"])
            if est == "ges" and rows == 1500:
                verdict = (
                    "SUPPORTED" if main[1] > 0 else "REVERSED" if main[2] < 0 else "NOT SUPPORTED"
                )
                share = " ".join(f"{x / LOSS:.0%}" for x in gain)
                print(f"  PRIMARY: {verdict}; share of the loss (mean, low, high): {share}")


if __name__ == "__main__":
    {"build": build, "analyze": analyze}[sys.argv[1]]()

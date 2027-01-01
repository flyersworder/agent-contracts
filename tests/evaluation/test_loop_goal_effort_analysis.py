"""The contrasts of `loop_goal_effort_analysis`, on cells with known means."""

from __future__ import annotations

import re
from itertools import product
from pathlib import Path

import numpy as np
import pytest

from evaluation.chamber_pipeline.loop_goal_effort_analysis import (
    ARMS,
    RUNS,
    SOURCES,
    contrast,
    simple,
    verdict,
    weights,
)
from evaluation.chamber_pipeline.orchestrator import get_spec

NOISE = np.array([-0.01, 0.0, 0.01, 0.02, -0.02])


def cells(f) -> dict:
    return {c: f(*c) + NOISE for c in product((0, 1), repeat=3)}


def test_main_effects_recover_additive_effects_and_no_interaction() -> None:
    x = cells(lambda loop, told, high: 0.5 + 0.01 * loop + 0.04 * told + 0.02 * high)
    for f, size in enumerate((0.01, 0.04, 0.02)):
        d, lo, hi = contrast(x, weights(f))
        assert d == pytest.approx(size) and lo < size < hi
    for pair in ((0, 1), (0, 2), (1, 2)):
        assert contrast(x, weights(*pair))[0] == pytest.approx(0)


def test_an_interaction_is_the_difference_between_two_simple_effects() -> None:
    x = cells(lambda loop, told, high: 0.5 + 0.03 * loop * told + 0.05 * high)
    gain = [np.mean([contrast(x, simple(0, {1: t, 2: h}))[0] for h in (0, 1)]) for t in (0, 1)]
    assert gain == pytest.approx([0, 0.03])
    assert contrast(x, weights(0, 1))[0] == pytest.approx(gain[1] - gain[0])


def test_a_simple_contrast_is_welchs_interval() -> None:
    from scipy import stats

    x = cells(lambda loop, told, high: 0.5 + 0.02 * loop)
    x[1, 1, 1] = np.array([0.5, 0.56, 0.49, 0.58])
    want = stats.ttest_ind(x[1, 1, 1], x[0, 1, 1], equal_var=False).confidence_interval()
    assert contrast(x, simple(0, {1: 1, 2: 1}))[1:] == pytest.approx((want.low, want.high))


def test_a_cell_with_one_list_enters_as_a_fixed_value() -> None:
    x = cells(lambda loop, told, high: 0.5 + 0.2 * loop)
    x[0, 0, 0] = np.array([0.5])
    d, lo, hi = contrast(x, weights(0))
    assert d == pytest.approx(0.2) and 0 < lo < d < hi
    with pytest.raises(ValueError, match="no spread"):
        contrast({0: np.array([0.5]), 1: np.array([0.6])}, {0: -1.0, 1: 1.0})


def test_prepare_reorders_one_pass_lists_and_nothing_else(tmp_path, monkeypatch) -> None:
    import pandas as pd

    from evaluation.chamber_pipeline import loop_goal_effort_analysis as module

    monkeypatch.setattr(module, "OUT", tmp_path)
    (tmp_path / "raw").mkdir()
    names = ",".join(f"uniform_{c}" for c in "abcdefghij")
    raw = pd.DataFrame(
        [{"agent_name": a, "seed": s, "chosen_experiments": names} for a in ARMS for s in (1, 2)]
    )
    for source in SOURCES.values():
        raw.to_parquet(tmp_path / "raw" / f"{source}.parquet")
    module.prepare()
    for source in SOURCES.values():
        d = pd.read_parquet(tmp_path / f"{source}.parquet").set_index(["agent_name", "seed"])
        got = d["chosen_experiments"]
        assert all(sorted(g.split(",")) == names.split(",") for g in got)
        assert (got[["llm_pc", "llm_pc_goal"]] == names).all()
        one = got["one_shot"]
        assert len({names, one[1], one[2]}) == 3


def test_the_readings() -> None:
    up, tie, wide = (0.02, 0.01, 0.03), (0.0, -0.01, 0.01), (0.0, -0.03, 0.03)
    assert verdict(up, up) == "HELPS"
    assert verdict(up, tie) == "DEPENDS ON THE ESTIMATOR"
    assert verdict(tie, tie) == "NO MEANINGFUL DIFFERENCE"
    assert verdict(tie, wide) == "NOT SHOWN"


def test_the_arms_exist() -> None:
    assert [get_spec(a).name for a in ARMS] == list(ARMS)


def test_the_launch_script_runs_the_registered_design() -> None:
    from evaluation.chamber_pipeline import loop_goal_effort_analysis as module

    text = (Path(module.__file__).parent / "data_analyst_sweep.sh").read_text()
    block = text[text.index("loop_goal() {") : text.index("case ${1:-} in")]
    assert f"arms={','.join(ARMS)}" in block and "REMINDERS=2" in block
    match = re.search(r"for start in ([\d ]+); do", block)
    assert match is not None
    starts = [int(s) for s in match[1].split()]
    assert starts == list(range(1900, 1900 + RUNS, 10))
    assert '"loop-goal-$e" 10 "$start" "$w" 0.5 lt' in block
    v41 = re.search(r"v41=(\S+)", block)
    assert v41 is not None
    assert {e: f"loop-goal-{e}-lt-{v41[1]}" for e in ("low", "high")} == SOURCES
    assert "runs/loop-goal-[lh] loop-goal" in text  # the pilot's cost is not counted

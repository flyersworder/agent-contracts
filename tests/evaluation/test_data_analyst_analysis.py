"""Decision rules of the data-analyst analysis, on made-up numbers."""

import numpy as np
import pytest

from evaluation.chamber_pipeline.data_analyst_analysis import interaction, reading
from evaluation.chamber_pipeline.scoring_goal_analysis import variables_covered

UP, TIE, DOWN = (0.05, 0.01, 0.09), (0.01, -0.02, 0.04), (-0.05, -0.09, -0.01)


@pytest.mark.parametrize(
    ("ges", "exo", "want"),
    [
        (UP, UP, "DATA ACCESS HELPS"),
        (UP, TIE, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, UP, "DEPENDS ON THE ESTIMATOR"),
        (TIE, TIE, "NO GAIN SHOWN"),
        (DOWN, DOWN, "NO GAIN SHOWN"),
    ],
)
def test_reading(ges, exo, want):
    assert reading(ges, exo) == want


def test_interaction_recovers_a_planted_difference_with_nominal_coverage():
    rng = np.random.default_rng(0)
    hit = 0
    for _ in range(400):
        a1, l1, a0, l0 = (rng.normal(m, 0.05, 30) for m in (0.60, 0.50, 0.52, 0.50))
        d, lo, hi = interaction(a1, l1, a0, l0)
        assert lo < d < hi
        hit += lo < 0.08 < hi
    assert 0.92 < hit / 400 < 0.98


def test_variables_covered_counts_targets_not_entries():
    names = ["uniform_reference", "uniform_red_mid", "uniform_red_strong", "uniform_l_11_mid"]
    assert variables_covered(names) == 2
    assert variables_covered(["uniform_osr_angle_1_weak", "uniform_osr_angle_2_weak"]) == 2

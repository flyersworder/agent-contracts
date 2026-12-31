"""The full-strength rule's lists and readings, on made-up data."""

import random

import pytest

from evaluation.chamber_pipeline.strong_rule import pair, strength

UP, TIE, DOWN = (0.05, 0.01, 0.09), (0.01, -0.02, 0.04), (-0.05, -0.09, -0.01)
GROUPS = {
    "red": ["uniform_red_mid", "uniform_red_strong"],
    "l_11": ["uniform_l_11_mid"],
    "reference": ["uniform_reference"],
}


def test_pairs_share_variables_and_order_and_differ_only_in_strength():
    seen = set()
    for seed in range(20):
        plain, strong = pair(GROUPS, 3, random.Random(seed))
        assert [n.rsplit("_", 1)[0] for n in plain] == [n.rsplit("_", 1)[0] for n in strong]
        assert set(strong) == {"uniform_red_strong", "uniform_l_11_mid", "uniform_reference"}
        seen |= set(plain)
    assert "uniform_red_mid" in seen and "uniform_red_strong" in seen


@pytest.mark.parametrize(
    ("ges", "exo", "want"),
    [
        (UP, UP, "HELPS"),
        (DOWN, DOWN, "HURTS"),
        (UP, DOWN, "DEPENDS ON THE ESTIMATOR"),
        (UP, TIE, "DEPENDS ON THE ESTIMATOR"),
        (TIE, DOWN, "DEPENDS ON THE ESTIMATOR"),
        (TIE, TIE, "NOT SHOWN"),
    ],
)
def test_strength_reading(ges, exo, want):
    assert strength(ges, exo) == want

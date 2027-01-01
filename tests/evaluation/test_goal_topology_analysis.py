"""Decision rules of the goal-topology analysis, on made-up numbers."""

import pytest

from evaluation.chamber_pipeline.goal_topology_analysis import primary_reading, team_reading

UP, TIE, DOWN = (0.05, 0.01, 0.09), (0.01, -0.02, 0.04), (-0.05, -0.09, -0.01)


@pytest.mark.parametrize(
    ("loop_ges", "analyst_ges", "loop_exo", "analyst_exo", "want"),
    [
        (UP, UP, UP, UP, "DIVIDING THE WORK HELPS"),
        (UP, UP, UP, TIE, "PARTLY"),
        (UP, UP, DOWN, UP, "PARTLY"),
        # One win under each estimator, but never over both single agents.
        (UP, TIE, TIE, UP, "NO GAIN SHOWN"),
        (UP, TIE, UP, TIE, "NO GAIN SHOWN"),
    ],
)
def test_primary_needs_both_single_agents(loop_ges, analyst_ges, loop_exo, analyst_exo, want):
    got = {
        ("pair_loop", "ges"): loop_ges,
        ("pair_analyst", "ges"): analyst_ges,
        ("pair_loop", "pc_exo"): loop_exo,
        ("pair_analyst", "pc_exo"): analyst_exo,
    }
    assert primary_reading(got) == want


@pytest.mark.parametrize(
    ("ges", "exo", "want"),
    [
        (UP, UP, "THE TEAM GAINS"),
        (UP, DOWN, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, DOWN, "THE TEAM LOSES"),
        (DOWN, TIE, "NO GAIN SHOWN"),
        (TIE, TIE, "NO GAIN SHOWN"),
    ],
)
def test_team_reading(ges, exo, want):
    assert team_reading(ges, exo) == want

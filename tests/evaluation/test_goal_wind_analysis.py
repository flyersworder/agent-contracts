"""Decision rules and counting of the wind-tunnel goal analysis, on made-up numbers."""

import subprocess
from pathlib import Path

import pytest

from evaluation.chamber_pipeline.analyze_headroom import variable_resolver
from evaluation.chamber_pipeline.goal_wind_analysis import SETTINGS, covered, goal_reading

UP, TIE, DOWN = (0.05, 0.01, 0.09), (0.01, -0.02, 0.04), (-0.05, -0.09, -0.01)
SCRIPT = Path("evaluation/chamber_pipeline/data_analyst_sweep.sh")


@pytest.mark.parametrize(
    ("ges", "exo", "want"),
    [
        (UP, UP, "THE GOAL EFFECT CARRIES OVER"),
        (UP, TIE, "DEPENDS ON THE ESTIMATOR"),
        (TIE, UP, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, UP, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, DOWN, "IT HURTS"),
        (DOWN, TIE, "NOT SHOWN"),
        (TIE, TIE, "NOT SHOWN"),
    ],
)
def test_goal_reading(ges, exo, want):
    assert goal_reading(ges, exo) == want


def test_repeats_of_one_variable_count_once():
    variable = variable_resolver("wt", ["load_in", "load_out", "osr_1", "hatch"])
    names = ["validate_load_in", "validate_load_in_mic", "validate_load_out", "validate_osr_1"]
    assert covered(names, variable) == 3


def test_equal_rows_are_scored_at_the_primary_cap_under_both_judges():
    assert {(e, r) for e, r, s in SETTINGS if s} == {("ges", 1500), ("pc_exo", 1500)}


def test_sweep_script_parses_and_launches_the_registered_design():
    subprocess.run(["bash", "-n", str(SCRIPT)], check=True)
    line = next(x for x in SCRIPT.read_text().splitlines() if "goal-wind 50" in x)
    assert "goal-wind 50 500 6 0.75 wt" in line

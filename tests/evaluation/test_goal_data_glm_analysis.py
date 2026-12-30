"""Decision rules of the GLM goal and data analysis, on made-up numbers."""

from pathlib import Path

import pandas as pd
import pytest

from evaluation.chamber_pipeline.goal_data_glm_analysis import (
    ARMS,
    GLM,
    confounded,
    reading,
    settings,
)

UP, TIE, DOWN = (0.05, 0.01, 0.09), (0.01, -0.02, 0.04), (-0.05, -0.09, -0.01)
SCRIPT = Path("evaluation/chamber_pipeline/data_analyst_sweep.sh")


@pytest.mark.parametrize(
    ("ges", "exo", "want"),
    [
        (UP, UP, "HOLDS"),
        (UP, TIE, "DEPENDS ON THE ESTIMATOR"),
        (TIE, UP, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, UP, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, DOWN, "REVERSES"),
        (DOWN, TIE, "NOT SHOWN"),
        (TIE, TIE, "NOT SHOWN"),
    ],
)
def test_reading(ges, exo, want):
    assert reading(ges, exo) == want


def test_random_picks_confound_only_above_ten_points():
    none, one, two = (pd.Series([3] * n + [0] * (10 - n)) for n in (0, 1, 2))
    assert not confounded(none, one)
    assert confounded(two, none)


def test_equal_rows_only_on_the_wind_tunnel():
    assert not [x for x in settings("lt") if x[2]]
    assert {x[:2] for x in settings("wt") if x[2]} == {("ges", 1500), ("pc_exo", 1500)}


def test_the_launch_script_runs_the_design_the_analysis_expects():
    text = SCRIPT.read_text()
    block = text[text.index("  launch-glm)") : text.index(";;", text.index("  launch-glm)"))]
    assert f"arms={','.join(ARMS)}" in block
    assert block.count("REMINDERS=2") == 2
    assert f"goal-data {GLM['lt'].runs} 700 4 0.5 lt" in block
    assert f"goal-data {GLM['wt'].runs} 700 4 0.75 wt" in block

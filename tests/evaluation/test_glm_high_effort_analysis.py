"""Decision rules of the GLM high-effort analysis, on made-up numbers."""

from pathlib import Path

import pytest

from evaluation.chamber_pipeline.glm_high_effort_analysis import (
    ARMS,
    RUNS,
    SEED_START,
    SOURCE,
    reading,
)

UP, TIE, DOWN = (0.05, 0.01, 0.09), (0.01, -0.02, 0.04), (-0.05, -0.09, -0.01)
SCRIPT = Path("evaluation/chamber_pipeline/data_analyst_sweep.sh")


@pytest.mark.parametrize(
    ("ges", "exo", "want"),
    [
        (UP, UP, "BEATS THE RULE"),
        (UP, TIE, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, UP, "DEPENDS ON THE ESTIMATOR"),
        (DOWN, DOWN, "LOSES"),
        (DOWN, TIE, "NOT SHOWN"),
        (TIE, TIE, "NOT SHOWN"),
    ],
)
def test_reading(ges, exo, want):
    assert reading(ges, exo) == want


def test_the_launch_script_runs_the_registered_design():
    text = SCRIPT.read_text()
    block = text[text.index("  launch-glm-high)") :]
    block = block[: block.index(";;")]
    assert f"arms={','.join(ARMS)}" in block
    assert "EFFORT=high REMINDERS=2" in block
    assert f"glm-high {RUNS} {SEED_START} 8 0.5 lt" in block
    assert "watch 5 8 runs/glm-high-lt-" in block
    assert SOURCE == "glm-high-lt-glm-5.3-flash"
    # Every other sweep stays at the corpus's `low`, but for the one that
    # compares efforts (its batches and its pilot).
    assert '--selection-effort "${EFFORT:-low}"' in text
    assert block.count("EFFORT=") == 1
    assert text.count("EFFORT=$e ") == 2 and text.count("EFFORT=") == 3

"""The registered decision rule of the GES-feedback sweep."""

from __future__ import annotations

import pytest

from evaluation.chamber_pipeline.ges_feedback_analysis import verdict

LOSS = (-0.07, -0.10, -0.04)


@pytest.mark.parametrize(
    ("gate", "d", "ges_loop", "expected"),
    [
        ((-0.02, -0.05, 0.01), (0.05, 0.02, 0.08), (0.0, -0.02, 0.02), "GATE FAILED"),
        (LOSS, (0.06, 0.03, 0.09), (-0.01, -0.03, 0.01), "MATCHING EXPLAINS THE LOSS"),
        (LOSS, (0.03, 0.01, 0.05), (-0.04, -0.06, -0.02), "PARTLY"),
        (LOSS, (0.00, -0.04, 0.04), LOSS, "NOT SUPPORTED (the interval excludes"),
        (LOSS, (0.04, -0.01, 0.09), LOSS, "NOT SUPPORTED (the interval does not exclude"),
        (LOSS, (-0.05, -0.08, -0.02), LOSS, "REVERSED"),
    ],
)
def test_verdict_follows_the_registration(
    gate: tuple[float, float, float],
    d: tuple[float, float, float],
    ges_loop: tuple[float, float, float],
    expected: str,
) -> None:
    assert verdict(gate, d, ges_loop).startswith(expected)

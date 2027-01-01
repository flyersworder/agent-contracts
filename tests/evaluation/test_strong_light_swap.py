"""The list surgery behind the strong-light swap test."""

from __future__ import annotations

import random

from evaluation.chamber_pipeline.menu_taxonomy import experiment_variable
from evaluation.chamber_pipeline.strong_light_swap import swap_in, weaken

BASE = [
    "uniform_reference",
    "uniform_osr_c_weak",
    "uniform_osr_c_mid",
    "uniform_t_ir_1_mid",
    "uniform_t_ir_1_strong",
    "uniform_pol_1_mid",
    "uniform_pol_1_strong",
    "uniform_t_vis_2_mid",
]


def variables(names: list[str]) -> set[str]:
    return {experiment_variable(e) for e in names if e != "uniform_reference"}


def test_swap_adds_both_lights_without_losing_a_variable() -> None:
    for seed in range(20):
        got = swap_in(BASE, random.Random(seed))
        assert got is not None
        strong, mild = got
        assert len(strong) == len(mild) == len(set(strong)) == len(BASE)
        assert set(strong) - set(BASE) == {"uniform_red_strong", "uniform_blue_strong"}
        assert set(mild) - set(BASE) == {"uniform_red_mid", "uniform_blue_mid"}
        assert variables(strong) == variables(mild) == variables(BASE) | {"red", "blue"}
        # Same removals, same positions; the lights' own duplicates stay.
        assert [a == b for a, b in zip(strong, BASE, strict=True)] == [
            a == b for a, b in zip(mild, BASE, strict=True)
        ]
        assert {"uniform_reference", "uniform_pol_1_mid", "uniform_pol_1_strong"} <= set(strong)


def test_swap_is_refused_when_it_cannot_be_clean() -> None:
    rng = random.Random(0)
    assert swap_in([*BASE, "uniform_red_mid"], rng) is None  # mild version already held
    assert swap_in(BASE[:2] + BASE[3:4] + BASE[-1:], rng) is None  # nothing to spare
    assert swap_in([*BASE, "uniform_red_strong", "uniform_blue_strong"], rng) is None


def test_weaken_changes_strength_only() -> None:
    names = [*BASE, "uniform_red_strong", "uniform_green_strong"]
    weak = weaken(names)
    assert weak is not None and variables(weak) == variables(names)
    assert weak == [*BASE, "uniform_red_mid", "uniform_green_strong"]
    assert weaken(BASE) is None
    assert weaken([*names, "uniform_red_mid"]) is None

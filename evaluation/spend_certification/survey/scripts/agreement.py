"""How often the two passes gave the same answer, by question.

uv run python -m evaluation.spend_certification.survey.scripts.agreement
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ANSWERS = Path(__file__).parent.parent / "answers"
QUESTIONS = ("outcome", *(f"q{i}" for i in range(1, 8)))
MAIN_FILES = {"g1", "g2", "g3", "g4"}  # g5 to g7 hold the less-cited sample
# In the sample's files, but part of the main survey since protocol 3.1.
JOINED_LATER = {"APEX-Agents", "BioMysteryBench"}


def short(name: str) -> str:
    """The passes write some names out differently after the first word."""
    return "SWE-bench Pro" if "SWE-bench Pro" in name else name.split()[0]


def load(which: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(main survey, less-cited sample) of pass ``a`` or ``b``."""
    main: dict[str, Any] = {}
    sample: dict[str, Any] = {}
    for path in sorted(ANSWERS.glob(f"{which}_g*.json")):
        for answer in json.loads(path.read_text()):
            name = short(answer["benchmark"])
            in_main = path.stem.rpartition("_")[2] in MAIN_FILES or name in JOINED_LATER
            (main if in_main else sample)[name] = answer
    return main, sample


def value(answer: dict[str, Any], question: str) -> str:
    got = answer[question]
    return got if isinstance(got, str) else got["answer"]


def agreement(a: dict[str, Any], b: dict[str, Any], question: str) -> tuple[int, float]:
    """(benchmarks with the same answer, Cohen's kappa)."""
    if a.keys() != b.keys():
        raise ValueError(f"not in both passes: {sorted(a.keys() ^ b.keys())}")
    pairs = [(value(a[k], question), value(b[k], question)) for k in a]
    n, same = len(pairs), sum(x == y for x, y in pairs)
    left, right = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    chance = sum(left[v] * right[v] for v in left) / n**2
    return same, 1.0 if chance == 1 else (same / n - chance) / (1 - chance)


def main() -> None:
    passes = zip(load("a"), load("b"), strict=True)
    for title, (a, b) in zip(("main survey", "less-cited sample"), passes, strict=True):
        print(f"{title}: {len(a)} benchmarks")
        for question in QUESTIONS:
            same, kappa = agreement(a, b, question)
            print(f"  {question}: same answer on {same}, kappa {kappa:.2f}")


if __name__ == "__main__":
    main()

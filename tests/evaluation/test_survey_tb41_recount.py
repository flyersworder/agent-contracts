"""The published Terminal-Bench 4.1 recount gives the counts reported for it."""

from __future__ import annotations

import collections
import json
import re
from pathlib import Path

from evaluation.spend_certification.survey.scripts import certify_cases

RECOUNT = Path(certify_cases.__file__).parent.parent / "run_data" / "tb41_recount.jsonl"
HARBOR_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def kind(trial: dict) -> str:
    """What one sampled trial shows about the agent's own running time."""
    if trial.get("error"):
        return "not downloadable"
    span = trial.get("agent_execution") or {}
    return "agent times" if span.get("started_at") and span.get("finished_at") else "no agent times"


def by_entry() -> dict[str, list[str]]:
    entries: dict[str, list[str]] = collections.defaultdict(list)
    for line in RECOUNT.read_text().splitlines():
        trial = json.loads(line)
        entries[trial["row"]].append(kind(trial))
    return entries


def test_two_trials_were_sampled_from_each_of_the_73_entries() -> None:
    entries = by_entry()
    assert len(entries) == 73
    assert {len(kinds) for kinds in entries.values()} == {2}


def test_recount_gives_the_reported_split() -> None:
    split = collections.Counter(tuple(sorted(kinds)) for kinds in by_entry().values())
    assert split == {
        ("agent times", "agent times"): 15,
        ("agent times", "no agent times"): 1,
        ("no agent times", "no agent times"): 22,
        ("not downloadable", "not downloadable"): 35,
    }


def test_published_recount_holds_no_harbor_identifier() -> None:
    assert not HARBOR_ID.search(RECOUNT.read_text())

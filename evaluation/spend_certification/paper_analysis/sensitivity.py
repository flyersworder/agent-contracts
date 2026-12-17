"""Sensitivity of the Terminal-Bench verdicts to the time tolerance and to rule 3.

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/sensitivity.py \
        TBENCH_DATA TBENCH_TIMEOUTS

(a) Tolerance tau in {0, 30, 60, 120} s: violated trials per submission and the
    top entry's re-scored rank at the standard limit (C5b).
(b) Rule 3 relaxed: timestamps without a timezone read as one zone, i.e. the
    elapsed time the earlier pilot computed (naive stamps taken as UTC), for
    trials whose time is otherwise unverifiable. Reports the resulting verdicts
    for the submissions that record naive stamps.
(c) How pessimistic the worst case is: how often the other submissions with
    checkable times solved a trial that was stopped at its limit, the top
    entry's score if its over-limit trials were solved at that rate, and its
    rank among the submissions with checkable times.
"""

from __future__ import annotations

import dataclasses
import math
import sys
from collections import Counter
from pathlib import Path

from agent_contracts.certification import certify_runs, compare_arms
from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_figures import load_tbench, tbench_config

TOP = "pilot-real__claude-opus-4-6"


def verdicts(data, tau):
    cfg = dataclasses.replace(tbench_config(data), time_tolerance_s=tau)
    report = certify_runs(data, cfg)
    by_arm: dict[str, Counter] = {}
    for c in report.certificates:
        by_arm.setdefault(c.record.arm, Counter())[c.verdict.value] += 1
    std = compare_arms(data, cfg).c5["standard"]
    return by_arm, std


def same_zone(data):
    """Fill elapsed time from the pilot's naive-as-UTC reading where it is missing."""
    out, filled, keys = [], Counter(), set()
    for r in data.records:
        raw = r.provenance.get("legacy_elapsed_s")
        if r.consumption.elapsed_s is None and raw not in (None, "None"):
            s = float(raw)
            if math.isfinite(s) and s >= 0:
                r = dataclasses.replace(
                    r, consumption=dataclasses.replace(r.consumption, elapsed_s=s)
                )
                filled[r.arm] += 1
                keys.add(r.key)
        out.append(r)
    # The adapter flags each naive stamp as an ingestion issue on time; drop
    # exactly those flags for the trials just given a time.
    issues = tuple(i for i in data.issues if not (i.key in keys and "naive" in i.message))
    dropped = len(data.issues) - len(issues)
    print(f"  ingestion issues dropped: {dropped}")
    return dataclasses.replace(data, records=tuple(out), issues=issues), filled


def rank(scores, arm, value=None):
    """1 + the number of other arms scoring higher than ``arm`` (or than ``value``)."""
    own = scores[arm] if value is None else value
    return 1 + sum(v > own + 1e-12 for a, v in scores.items() if a != arm)


def middle_estimate(data, top=TOP, tau=harbor.TIME_TOLERANCE_S):
    """Credit the top entry's over-limit trials at the others' stopped-but-solved rate."""
    cfg = dataclasses.replace(tbench_config(data), time_tolerance_s=tau)
    by_arm, std = verdicts(data, tau)
    checkable = {a for a, v in by_arm.items() if v["unverifiable"] < sum(v.values())}
    stopped = [r for r in data.records if r.arm in checkable - {top} and r.stops]
    solved = sum(r.score == 1 for r in stopped)
    rate = solved / len(stopped)
    # A task's score is the mean of its trials, so each trial weighs 1/(its task's trials).
    own = [r for r in data.records if r.arm == top]
    trials = Counter(r.task_id for r in own)
    beyond = [
        r
        for r in own
        if r.consumption.elapsed_s is not None
        and r.consumption.elapsed_s > r.standard_grant.limits["time_s"].value + tau
    ]
    score = std.scores[top] + sum(rate / trials[r.task_id] for r in beyond) / len(trials)
    original = compare_arms(data, cfg).c5["original"].scores
    return {
        "stopped": len(stopped),
        "solved": solved,
        "score": score,
        "rank": rank(std.scores, top, score),
        "checkable": len(checkable),
        "checkable_ranks": tuple(
            rank({a: v for a, v in s.items() if a in checkable}, top)
            for s in (original, std.scores)
        ),
    }


def main(tb: str, timeouts: str) -> None:
    data = load_tbench(Path(tb), Path(timeouts))
    print("(a) tolerance")
    for tau in (0.0, 30.0, 60.0, 120.0):
        by_arm, std = verdicts(data, tau)
        viol = {a: c["violated"] for a, c in sorted(by_arm.items()) if c["violated"]}
        print(
            f"  tau={tau:5.0f}s violated={viol} top standard rank={std.ranks.get(TOP)}"
            f" ({std.scores.get(TOP, float('nan')):.4f})"
        )
    print("(b) rule 3 relaxed (naive stamps read as one zone), tau=60 s")
    relaxed, filled = same_zone(data)
    print(f"  trials given a time: {dict(filled)}")
    by_arm, std = verdicts(relaxed, harbor.TIME_TOLERANCE_S)
    for arm in sorted(filled):
        print(f"  {arm}: {dict(by_arm[arm])}, standard rank {std.ranks.get(arm)}")
    print(f"  top standard rank={std.ranks.get(TOP)}")
    print("(c) how pessimistic the worst case is")
    m = middle_estimate(data)
    print(
        f"  other checkable submissions: {m['solved']} of {m['stopped']} stopped trials solved"
        f" ({m['solved'] / m['stopped']:.1%})"
    )
    print(f"  top at that rate: {m['score']:.4f}, rank {m['rank']} of {len(by_arm)}")
    was, now = m["checkable_ranks"]
    print(f"  top among the {m['checkable']} checkable: rank {was} as recorded, {now} re-scored")


if __name__ == "__main__":
    main(*sys.argv[1:3])

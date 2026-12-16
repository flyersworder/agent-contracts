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
"""

from __future__ import annotations

import dataclasses
import json
import math
import sys
from collections import Counter
from pathlib import Path

from agent_contracts.certification import certify_runs, compare_arms
from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_figures import TBENCH_MODEL

TOP = "pilot-real__claude-opus-4-6"


def verdicts(data, tau):
    cfg = harbor.config(attempt="last", missing="exclude")
    cfg = dataclasses.replace(cfg, time_tolerance_s=tau)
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


def main(tb: str, timeouts: str) -> None:
    data = harbor.load(Path(tb), json.loads(Path(timeouts).read_text()), model=TBENCH_MODEL)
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


if __name__ == "__main__":
    main(*sys.argv[1:3])

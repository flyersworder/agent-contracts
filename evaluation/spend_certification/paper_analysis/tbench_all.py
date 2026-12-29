"""Certify every Terminal-Bench 2.0 submission, not only the ranking set.

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/tbench_all.py \
        TBENCH_DATA TBENCH_TIMEOUTS [VIOLATIONS.csv]

Prints:

- the verdicts per submission, and which submissions ran with a grant other
  than the standard one (R7);
- the derived grant checked against Harbor itself: when Harbor stops an agent,
  its error message states the limit it enforced. Only that number is read from
  the message;
- the verdict counts at tolerance 0/30/60/120 s, and at 60 s when trials whose
  timestamps lack a timezone are treated as unverifiable.

The CSV lists every violated trial. "Violated" means that the agent time
exceeded the grant as derived by the harbor adapter; it does not say why, and a
late stop can be the harness's doing rather than the submitter's.
"""

from __future__ import annotations

import csv
import dataclasses
import json
import re
import sys
from collections import Counter
from pathlib import Path

from agent_contracts.certification import certify_runs, compare_arms
from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_analysis.sensitivity import zones_required
from evaluation.spend_certification.paper_figures import limit_settings, tbench_config

STATED = re.compile(r"timed out after (\d+(?:\.\d+)?) seconds")
COLUMNS = (
    "submission",
    "task",
    "trial",
    "limit_s",
    "agent_time_s",
    "excess_s",
    "label",
    "score",
)


def stated_limit(result: dict) -> float | None:
    """The limit in Harbor's own agent-timeout message, if the trial has one."""
    exc = result.get("exception_info")
    if not isinstance(exc, dict) or exc.get("exception_type") != "AgentTimeoutError":
        return None
    m = STATED.search(str(exc.get("exception_message") or ""))
    return float(m.group(1)) if m else None


def check_stated(root: Path, data) -> None:
    agree, differ, arms = 0, [], set()
    for r in data.records:
        stated = stated_limit(json.loads((root / r.run_id / "result.json").read_text()))
        if stated is None:
            continue
        arms.add(r.arm)
        if stated == r.grant.limits["time_s"].value:
            agree += 1
        else:
            differ.append(r.run_id)
    print(
        f"limit stated by Harbor: {agree + len(differ)} trials in {len(arms)} submissions, "
        f"{agree} equal to the derived grant, {len(differ)} different {differ[:10]}"
    )


def violations(report) -> list[dict[str, object]]:
    rows = []
    for c in report.certificates:
        if c.verdict.value != "violated":
            continue
        r = c.record
        limit, used = r.grant.limits["time_s"].value, r.consumption.elapsed_s
        rows.append(
            {
                "submission": r.arm,
                "task": r.task_id,
                "trial": r.run_id.rsplit("/", 1)[1],
                "limit_s": f"{limit:.0f}",
                "agent_time_s": f"{used:.1f}",
                "excess_s": f"{used - limit:.1f}",
                "label": c.label.value,
                "score": "" if r.score is None else f"{r.score:g}",
            }
        )
    return sorted(rows, key=lambda x: (x["submission"], x["task"], x["trial"]))


def main(tb: str, timeouts: str, out: str | None = None) -> None:
    root = Path(tb)
    data = harbor.load(root, json.loads(Path(timeouts).read_text()), model="all")
    cfg = tbench_config(data)
    report = certify_runs(data, cfg)
    by_arm: dict[str, Counter] = {}
    r7: Counter = Counter()
    for c in report.certificates:
        by_arm.setdefault(c.record.arm, Counter())[c.verdict.value] += 1
        r7[c.record.arm] += any(f.check == "R7" for f in c.findings)
    total = sum(by_arm.values(), Counter())
    print(f"{len(data.records)} trials, {len(by_arm)} submissions: {dict(total)}\n")
    print("| submission | certified | violated | unverifiable | non-standard grant |")
    print("|---|---|---|---|---|")
    for arm, v in sorted(by_arm.items()):
        print(f"| {arm} | {v['certified']} | {v['violated']} | {v['unverifiable']} | {r7[arm]} |")
    blank = [a for a, v in by_arm.items() if v["unverifiable"] == sum(v.values())]
    print(f"\nentirely unverifiable: {len(blank)} submissions")
    print(f"non-standard grants: { {a: n for a, n in r7.items() if n} }")
    print(f"settings that change a time limit: {dict(limit_settings(root, sorted(by_arm)))}")
    check_stated(root, data)

    rows = violations(report)
    labels = Counter(str(r["label"]) for r in rows)
    over = [float(str(r["excess_s"])) for r in rows]
    c5 = compare_arms(data, cfg).c5
    a, b = c5["original"].ranks, c5["applied"].ranks
    print(
        f"violations: {len(rows)} in {len({r['submission'] for r in rows})} submissions, "
        f"{dict(labels)}; {sum(x <= 600 for x in over)} within ten minutes of the limit, "
        f"longest {max(over, default=0) / 3600:.1f} h past it; "
        f"solved {sum(r['score'] == '1' for r in rows)}"
    )
    print(
        f"ranks moved by counting them as failures: { {k: (a[k], b[k]) for k in a if a[k] != b[k]} }"
    )
    for tau in (0.0, 30.0, 60.0, 120.0):
        rep = certify_runs(data, dataclasses.replace(cfg, time_tolerance_s=tau))
        bad = [c.record.arm for c in rep.certificates if c.verdict.value == "violated"]
        print(f"tolerance {tau:.0f} s: {len(bad)} violations in {len(set(bad))} submissions")
    strict, dropped = zones_required(data)
    zoned = certify_runs(strict, cfg)
    bad = [c.record.arm for c in zoned.certificates if c.verdict.value == "violated"]
    blank_runs = sum(c.verdict.value == "unverifiable" for c in zoned.certificates)
    print(
        f"timezones required, tolerance {harbor.TIME_TOLERANCE_S:.0f} s: {len(bad)} violations in "
        f"{len(set(bad))} submissions, {blank_runs} trials unverifiable "
        f"({sum(dropped.values())} trials in {len(dropped)} submissions have no timezone)"
    )
    if out:
        with Path(out).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main(*sys.argv[1:4])

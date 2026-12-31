"""Compare an entry's published outcomes with its own evaluation reports.

Run from the agent-contracts repo root, on the data swebench_fetch.py wrote:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/swebench_reports.py \
        DATA [ENTRY ...]

By default it reads the one entry whose ``per_instance_details.json`` marks every
run unresolved (Gemini 3 Pro, high). Prints both counts, and the outcome in the
reports of every run that cost more than its limit.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from evaluation.spend_certification.swebench_fetch import WORKERS, get, submission_url

DEFAULT = ("20260226_mini-v2.0.0_gemini-3-pro-high",)
COST_LIMIT = 3.0


def resolved(report: object) -> bool | None:
    """The report's verdict: at the top level, or under the one instance id it covers."""
    if not isinstance(report, dict):
        return None
    if isinstance(report.get("resolved"), bool):
        return report["resolved"]
    inner = [v["resolved"] for v in report.values() if isinstance(v, dict) and "resolved" in v]
    return inner[0] if len(inner) == 1 and isinstance(inner[0], bool) else None


def outcome(entry: str, iid: str) -> bool | None:
    body = get(f"{submission_url(entry)}/{iid}/report.json")
    return None if body is None else resolved(json.loads(body))


def main(data: str, *entries: str) -> None:
    for entry in entries or DEFAULT:
        path = Path(data) / "entries" / entry / "per_instance_details.json"
        runs = json.loads(path.read_text())
        with ThreadPoolExecutor(WORKERS) as pool:
            found = dict(zip(runs, pool.map(partial(outcome, entry), runs), strict=True))
        print(f"{entry}: {len(runs)} runs")
        print(f"  published file: {sum(bool(v['resolved']) for v in runs.values())} resolved")
        print(f"  evaluation reports: {dict(Counter(map(str, found.values())))} (None: no report)")
        over = [i for i, v in runs.items() if (v.get("cost") or 0) > COST_LIMIT]
        print(f"  over ${COST_LIMIT:.0f}: {dict(Counter(str(found[i]) for i in over))}")


if __name__ == "__main__":
    main(*sys.argv[1:])

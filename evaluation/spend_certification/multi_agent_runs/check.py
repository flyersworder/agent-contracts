"""Recompute the paper's multi-agent verdicts from ``runs.csv``.

    PYTHONPATH=. uv run python -m evaluation.spend_certification.multi_agent_runs.check

Loading a run rebuilds its delegation graph with the chamber pipeline, whose imports
contact the network once (see ``adapters/chamber.py``).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING, Any

import pandas as pd

from agent_contracts.certification.checks import certify_run
from evaluation.spend_certification.adapters import chamber
from evaluation.spend_certification.paper_figures import C95_NEGOTIATE_RAN

if TYPE_CHECKING:
    from agent_contracts.certification import Certificate

RUNS = Path(__file__).with_name("runs.csv")


def load_runs(path: Path = RUNS) -> pd.DataFrame:
    return pd.read_csv(path)


def certify(runs: pd.DataFrame) -> list[Certificate]:
    """One certificate per run, against the allocations the run was given."""
    certs: list[Certificate] = []
    for (testbed, _, _), group in runs.groupby(["chamber", "budget_k", "agent_name"]):
        data = chamber.load(
            group,
            chamber=str(testbed),
            c95_negotiate=C95_NEGOTIATE_RAN,
            calibration_source="paper",
        )
        if data.issues:
            raise ValueError(f"{len(data.issues)} runs could not be read: {data.issues[0]}")
        certs += [certify_run(record) for record in data.records]
    return certs


def summary(certs: list[Certificate]) -> dict[str, Any]:
    over = [c for c in certs if c.verdict.value == "violated"]
    shares = [e.excess / e.limit for c in over for e in c.excesses]
    totals = [c.record.consumption.tokens / c.record.grant.limits["tokens"].value for c in over]
    return {
        "verdicts": dict(Counter(c.verdict.value for c in certs)),
        "excesses": dict(Counter((e.node, e.dimension) for c in over for e in c.excesses)),
        "median_overspend": median(shares) if shares else None,
        "max_overspend": max(shares, default=None),
        "max_run_total": max(totals, default=None),
    }


def main() -> None:
    runs = load_runs()
    for audited, group in runs.groupby("audited", sort=False):
        print(f"{'audited' if audited else 'not audited'}: {len(group)} runs")
        for key, value in summary(certify(group)).items():
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()

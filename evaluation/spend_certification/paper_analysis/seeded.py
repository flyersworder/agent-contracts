"""Seeded-fault validation: inject known faults and check every verdict.

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/seeded.py \
        TBENCH_DATA TBENCH_TIMEOUTS

Single-run faults are injected into copies of N real Terminal-Bench trials that
certify cleanly (seeded sample). The graph case is a synthetic fan-in run with
the multi-agent corpus's shape: one scout overspends its allocation while the
run total stays within the grant.
"""

from __future__ import annotations

import dataclasses
import random
import sys
from collections import Counter
from pathlib import Path

from agent_contracts.certification import GraphSpec, IngestionResult, certify_runs
from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Derivation,
    Grant,
    IngestionIssue,
    Limit,
    Stop,
    StopStatus,
)
from evaluation.spend_certification.adapters import harbor
from evaluation.spend_certification.paper_figures import load_tbench

N = 100
TAU = harbor.TIME_TOLERANCE_S


def _time(rec, elapsed, **kw):
    return dataclasses.replace(
        rec, consumption=dataclasses.replace(rec.consumption, elapsed_s=elapsed), **kw
    )


def _with_time_limit(grant: Grant, value: float) -> Grant:
    limits = dict(grant.limits)
    limits["time_s"] = Limit(bound=Bound.FINITE, value=value)
    return dataclasses.replace(grant, limits=limits)


FAULTS = {
    # name: (mutate(rec, g) -> (rec, issues), expected verdict, expected label or None)
    "over limit, no stop": (
        lambda r, g: (_time(r, g + TAU + 1, stops=()), ()),
        "violated",
        "no stop recorded",
    ),
    "over limit, stopped late": (
        lambda r, g: (
            _time(
                r,
                g + TAU + 1,
                stops=(Stop(dimension="time_s", phase="agent", source_event="seeded"),),
            ),
            (),
        ),
        "violated",
        "stopped late",
    ),
    "over limit, stops not reported": (
        lambda r, g: (_time(r, g + TAU + 1, stops=(), stop_status=StopStatus.NOT_REPORTED), ()),
        "violated",
        "stop status unknown",
    ),
    "at limit + tolerance": (lambda r, g: (_time(r, g + TAU), ()), "certified", None),
    "time not recorded": (lambda r, g: (_time(r, None), ()), "unverifiable", None),
    "time flagged at ingestion": (
        lambda r, g: (
            r,
            (
                IngestionIssue(
                    source=r.source,
                    message="seeded: time unusable at ingestion",
                    key=r.key,
                    dimensions=frozenset({"time_s"}),
                ),
            ),
        ),
        "unverifiable",
        None,
    ),
}


def single_run_faults(data: IngestionResult) -> None:
    cfg = harbor.config(attempt="last", missing="exclude")
    base = certify_runs(data, cfg)
    # Only the attempts the comparison selects (the report keeps every attempt).
    clean = [
        c.record
        for c in base.certificates
        if c.record.key in base.selected
        and c.verdict.value == "certified"
        and c.record.grant.limits["time_s"].bound is Bound.FINITE
    ]
    print(f"attempts in report: {len(base.certificates)}, selected: {len(base.selected)}")
    sample = random.Random(0).sample(clean, N)
    print(f"sample: {N} of {len(clean)} certified trials (seed 0), tau={TAU:.0f}s")
    print("| fault | expected | observed | label |")
    for name, (mutate, want, want_label) in FAULTS.items():
        recs, issues = [], []
        for r in sample:
            m, iss = mutate(r, r.grant.limits["time_s"].value)
            recs.append(m)
            issues.extend(iss)
        rep = certify_runs(
            dataclasses.replace(data, records=tuple(recs), issues=tuple(issues)), cfg
        )
        got = Counter(c.verdict.value for c in rep.certificates)
        labels = Counter(
            str(c.label.value) if c.label is not None else "-" for c in rep.certificates
        )
        ok = got[want] == N and (want_label is None or labels[want_label] == N)
        print(
            f"| {name} | {want}{'/' + want_label if want_label else ''} | {dict(got)} | {dict(labels)} | {'OK' if ok else 'MISMATCH'}"
        )
    # Larger grant than the standard one: certified against the applied grant,
    # flagged by R7, and counted by C5(b) once the run exceeds the standard grant.
    recs = []
    for r in sample:
        g = r.grant.limits["time_s"].value
        recs.append(
            _time(
                r,
                2 * g,
                grant=_with_time_limit(r.grant, 9 * g),
                standard_grant=_with_time_limit(r.grant, g),
            )
        )
    rep = certify_runs(dataclasses.replace(data, records=tuple(recs), issues=()), cfg)
    got = Counter(c.verdict.value for c in rep.certificates)
    r7 = sum(any(f.check == "R7" for f in c.findings) for c in rep.certificates)
    print(
        f"| grant 9x standard, run at 2x | certified + R7 | {dict(got)} | R7 flagged {r7} | "
        f"{'OK' if got['certified'] == N and r7 == N else 'MISMATCH'}"
    )


def tokens_grant(value: int) -> Grant:
    na = Limit(bound=Bound.NOT_APPLICABLE)
    limits = dict.fromkeys(("cost_usd", "tool_invocations", "iterations", "time_s"), na)
    limits["tokens"] = Limit(bound=Bound.FINITE, value=value)
    return Grant(limits=limits, derivation=Derivation(adapter="seeded@1", formula="fixture"))


def fan_in() -> None:
    """root funds two scouts; both scouts fund one aggregator (the corpus's shape)."""
    from tests.certification.conftest import make_record

    edges = (
        ("root", "scout_a", {"tokens": 400}),
        ("root", "scout_b", {"tokens": 400}),
        ("scout_a", "agg", {"tokens": 200}),
        ("scout_b", "agg", {"tokens": 200}),
    )
    cases = {
        # node consumption; scout_a may use 400 - 200 = 200
        "within every allocation": {"root": 100, "scout_a": 200, "scout_b": 150, "agg": 300},
        "scout A overspends, total within grant": {
            "root": 100,
            "scout_a": 250,
            "scout_b": 150,
            "agg": 300,
        },
        "aggregator overspends, total over grant": {
            "root": 200,
            "scout_a": 200,
            "scout_b": 200,
            "agg": 500,
        },
    }
    print("\nfan-in graph, grant 1000 tokens")
    print("| case | total | graph verdict (excess at) | total-only verdict |")
    for name, used in cases.items():
        total = sum(used.values())
        spec = GraphSpec(
            nodes=("scout_a", "scout_b", "agg"),
            edges=edges,
            consumption={n: Consumption(tokens=v) for n, v in used.items()},
        )
        common = {
            "grant": tokens_grant(1000),
            "consumption": Consumption(tokens=total),
            "stops": (),
        }
        with_graph = make_record(graph=spec, **common)
        total_only = make_record(**common)
        rep = certify_runs(
            IngestionResult(records=(with_graph,), issues=(), source_counts={}, adapters={}),
            harbor.config(attempt="last", missing="exclude"),
        )
        rep2 = certify_runs(
            IngestionResult(records=(total_only,), issues=(), source_counts={}, adapters={}),
            harbor.config(attempt="last", missing="exclude"),
        )
        c, c2 = rep.certificates[0], rep2.certificates[0]
        at = sorted({(e.node, e.dimension) for e in c.excesses})
        print(f"| {name} | {total} | {c.verdict.value} {at} | {c2.verdict.value} |")


def main(tb: str, timeouts: str) -> None:
    data = load_tbench(Path(tb), Path(timeouts))
    single_run_faults(data)
    mixed_detection()
    fan_in()


def mixed_detection() -> None:
    """The adapter's own check on a span where only one stamp has a timezone."""
    zoned = {"started_at": "2026-01-01T10:00:00+00:00", "finished_at": "2026-01-01T10:20:00+00:00"}
    naive = {"started_at": "2026-01-01T10:00:00", "finished_at": "2026-01-01T10:20:00"}
    mixed = {**naive, "finished_at": zoned["finished_at"]}
    for name, span in (("both zoned", zoned), ("neither zoned", naive), ("one zoned", mixed)):
        print(f"adapter, {name}: {harbor._elapsed(span)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])

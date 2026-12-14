"""A loadable record never makes certification raise (fix waves 7 and 8).

A seeded generator builds random graph records over the values that broke
before: ints up to 2**53, floats up to the largest finite double, time limits
and elapsed times, ``node_limits``, floors on every dimension, per-tool counts
and limits, stops and standard grants. Each batch is written and loaded; every
record is certified at every time tolerance, and the batch is certified,
compared and rendered under each configuration in ``_CONFIGS``. Nothing may
raise. Ported from the wave-7 review's fuzzers.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any

import pytest

from agent_contracts.certification import (
    Bound,
    CertificationConfig,
    Consumption,
    Limit,
    Stop,
    certify_runs,
    compare_arms,
    load_records,
    write_records,
)
from agent_contracts.certification.checks import certify_run
from agent_contracts.certification.render import to_json, to_markdown
from tests.certification.test_graph import ROOT, grant_with, graph_record

if TYPE_CHECKING:
    from pathlib import Path

_B = 2**53
_MAX = 1.7976931348623157e308
_FLOATS = (
    0.0, 0.1, 1e-9, 2.0, 2.0**53, 2.0**54, 1e300, 1e308, _MAX,
    5e-324, 1e-300, 9.999999999e5, 1e6, 3.3000000000000003,
)  # fmt: skip
_INTS = (0, 1, 2, _B - 1, _B)
_COUNTS = (0, 1, 5, 10**30, 2**64)
_TOLERANCES = (0.0, 1e-9, _B, 1e308)


class _Gen:
    def __init__(self, seed: int) -> None:
        self.rnd = random.Random(seed)

    def cost(self) -> int | float:
        return self.rnd.choice(_FLOATS + _INTS)

    def count(self) -> int:
        return self.rnd.choice(_COUNTS)

    def maybe(self, f: Any, p: float = 0.8) -> Any:
        return f() if self.rnd.random() < p else None

    def limit(self, kind: str) -> Limit:
        if self.rnd.random() < 0.6:
            return Limit(bound=Bound.FINITE, value=self.cost() if kind == "f" else self.count())
        return Limit(bound=self.rnd.choice([Bound.UNBOUNDED, Bound.UNKNOWN, Bound.NOT_APPLICABLE]))

    def consumption(self, tools: list[str]) -> Consumption:
        rnd = self.rnd
        per_tool = {t: self.count() for t in tools if rnd.random() < 0.7}
        total = sum(per_tool.values())
        ti = total if rnd.random() < 0.5 else self.maybe(self.count)
        cov = rnd.choice(
            ["partial", "exhaustive"] if per_tool else ["absent", "partial", "exhaustive"]
        )
        if per_tool and (cov == "exhaustive" or (ti is not None and total > ti)):
            ti = total
        kw: dict[str, Any] = {
            "tokens": self.maybe(self.count),
            "cost_usd": self.maybe(self.cost),
            "tool_invocations": ti,
            "iterations": self.maybe(self.count),
            "elapsed_s": self.maybe(self.cost),
            "per_tool": per_tool,
            "per_tool_coverage": cov,
        }
        cands = [
            d for d in ("tokens", "cost_usd", "tool_invocations", "iterations") if kw[d] is not None
        ]
        if kw["elapsed_s"] is not None:
            cands.append("time_s")
        cands += [f"tool:{t}" for t in per_tool]
        lower = frozenset(x for x in cands if rnd.random() < 0.2)
        if lower and cov == "exhaustive":
            kw["per_tool_coverage"] = "partial"
        kw["lower_bound"] = lower
        return Consumption(**kw)

    def record(self, i: int) -> Any:
        rnd = self.rnd
        tools = rnd.sample(["bash", "web", "edit"], rnd.randint(0, 2))
        nodes = tuple(f"n{j}" for j in range(rnd.randint(1, 4)))
        everyone = (ROOT, *nodes)
        edges: list[tuple[str, str, dict[str, Any]]] = []
        for j, target in enumerate(nodes):
            for source in everyone[: j + 1]:
                first = source == ROOT and not any(e[1] == target for e in edges)
                if first or rnd.random() < 0.3:
                    a: dict[str, Any] = {}
                    for dim, make in (
                        ("tokens", self.count),
                        ("cost_usd", self.cost),
                        ("tool_invocations", self.count),
                        ("iterations", self.count),
                    ):
                        if rnd.random() < 0.85:
                            a[dim] = make()
                    for tool in tools:
                        if rnd.random() < 0.5:
                            a[f"tool:{tool}"] = self.count()
                    edges.append((source, target, a))
        limits = {
            "tokens": self.limit("c"),
            "cost_usd": self.limit("f"),
            "tool_invocations": self.limit("c"),
            "iterations": self.limit("c"),
            "time_s": self.limit("f"),
        }
        for tool in tools:
            if rnd.random() < 0.5:
                limits[f"tool:{tool}"] = self.limit("c")
        consumption = {x: self.consumption(tools) for x in everyone if rnd.random() < 0.9}
        node_limits: dict[str, dict[str, Any]] = {}
        if rnd.random() < 0.3:
            for x in rnd.sample(everyone, rnd.randint(1, len(everyone))):
                node_limits[x] = {"cost_usd": self.cost(), "tokens": self.count()}
        total = self.consumption(tools) if rnd.random() < 0.7 else Consumption()
        stops: tuple[Stop, ...] = ()
        if rnd.random() < 0.2:
            dim = rnd.choice(["cost_usd", "time_s", "tokens", "unknown"])
            stops = (Stop(dimension=dim, phase="agent", source_event="e"),)
        standard = None
        if rnd.random() < 0.2:
            standard = grant_with(cost_usd=Limit(bound=Bound.FINITE, value=self.cost()))
        return graph_record(
            nodes=nodes,
            edges=tuple(edges),
            consumption=consumption,
            grant=grant_with(**limits),
            total=total,
            node_limits=node_limits or None,
            history=("release a",) if rnd.random() < 0.05 else (),
            run_id=f"r{i}",
            task_id=f"t{i % 7}",
            arm=rnd.choice(["A", "B"]),
            repeat=str(i),
            stops=stops,
            score=rnd.choice([None, 0.0, 1.0, 0.5]),
            standard_grant=standard,
        )


def _batch(seed: int, n: int) -> list[Any]:
    gen = _Gen(seed)
    built = []
    for i in range(n):
        try:
            built.append(gen.record(i))
        except (ValueError, TypeError):
            continue  # not a loadable record: the loader refuses it too
    return built


# Seeds 8 and 11 reproduced both crash sites before fix wave 8; the configs vary
# every tolerance under one attempt/missing pair, and every attempt/missing
# setting once, which keeps the test near a few seconds per seed.
_CONFIGS = (
    *((tol, "last", "exclude") for tol in _TOLERANCES),
    (0.0, "first", "as_failure"),
    (0.0, "last", "complete_case"),
)


@pytest.mark.parametrize("seed", [0, 2, 4, 8, 11, 13])
def test_a_loaded_record_never_makes_certification_raise(tmp_path: Path, seed: int) -> None:
    built = _batch(seed, 200)
    assert len(built) > 100
    path = tmp_path / "f.jsonl"
    tolerance = random.Random(seed).choice([0, _B, 1e308])
    write_records(
        path, built, adapter="test@1", adapter_version="1", recommended_time_tolerance_s=tolerance
    )
    data = load_records(path)
    assert len(data.records) == len(built)
    for rec in data.records:
        for tol in _TOLERANCES:
            certify_run(rec, time_tolerance_s=tol)
    for tol, attempt, missing in _CONFIGS:
        cfg = CertificationConfig(attempt=attempt, missing=missing, time_tolerance_s=tol)
        report = certify_runs(data, cfg)
        to_markdown(report)
        to_json(report)
        comparison = compare_arms(data, cfg)
        to_markdown(comparison)
        to_json(comparison)

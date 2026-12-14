"""The chamber adapter, on synthetic fan-in frames.

Calling ``load`` / ``corrected`` / ``legacy`` imports ``recertify``, whose import chain
contacts the network (pre-existing chamber-pipeline behaviour; ``test_recertify.py``
incurs it too). Only the module import is offline, and `test_adapter_import_offline`
pins that.

Never run the opt-in test with -l/--showlocals; it prints counts only.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from agent_contracts.certification import Bound, IngestionError
from agent_contracts.certification.checks import Verdict, certify_run
from agent_contracts.core.delegation_graph import DelegationGraph
from evaluation.spend_certification.adapters import chamber

LT_NEGOTIATE = 4138
WT_NEGOTIATE = 6102
SRC = "test constant"


def frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    base = {
        "agent_name": "fan_in_homog",
        "budget_k": 30,
        "seed": 0,
        "model_id": "deepseek/deepseek-v4-flash",
        "scout_a_tokens": 10,
        "scout_b_tokens": 10,
        "aggregator_tokens": 10,
    }
    return pd.DataFrame([{**base, **r} for r in rows])


def graph(chamber_id: str, arm: str, k: int, negotiate: int):
    from evaluation.chamber_pipeline import recertify

    return recertify._graph(chamber_id, k, arm, negotiate)


def ceiling(chamber_id: str, arm: str, k: int, negotiate: int, node: str) -> int:
    g = graph(chamber_id, arm, k, negotiate)
    return int(g.in_flow(node).tokens or 0) - int(g.out_flow(node).tokens or 0)


def load_one(df: pd.DataFrame, **over: Any):
    kw: dict[str, Any] = {
        "chamber": "lt",
        "c95_negotiate": LT_NEGOTIATE,
        "calibration_source": SRC,
    }
    kw.update(over)
    return chamber.load(df, **kw)


def test_over_tokens_violated() -> None:
    cap = ceiling("lt", "fan_in_homog", 30, LT_NEGOTIATE, "scout_a")
    data = load_one(frame([{"scout_a_tokens": cap + 5}]))
    cert = certify_run(data.records[0])
    assert cert.verdict is Verdict.VIOLATED
    assert cert.label is not None and cert.label.value == "stop status unknown"
    assert {(e.node, e.dimension) for e in cert.excesses} == {("scout_a", "tokens")}


def test_within_tokens_unverifiable() -> None:
    data = load_one(frame([{}]))
    rec = data.records[0]
    cert = certify_run(rec)
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert not cert.excesses
    assert ("scout_a", "tool:intervene") in cert.unverifiable
    assert ("scout_a", "tool:*") in cert.unverifiable
    assert rec.grant.limits["tool_invocations"].bound is Bound.UNBOUNDED


def test_asymmetric_scouts() -> None:
    data = load_one(frame([{"agent_name": "fan_in_spec"}]))
    rec = data.records[0]
    g = graph("lt", "fan_in_spec", 30, LT_NEGOTIATE)
    root = g.in_flow(DelegationGraph.ROOT).tokens
    assert rec.grant.limits["tokens"].value == root
    assert rec.graph is not None
    scout_sum = sum(a["tokens"] for s, t, a in rec.graph.edges if s == "root")
    assert root is not None and root > scout_sum
    assert rec.graph.consumption["root"].tokens == 0
    assert rec.grant.limits["tool:intervene"].value == 30
    assert rec.grant.limits["tool:observe"].value == 0
    zero_edges = [a for s, t, a in rec.graph.edges if t == "aggregator"]
    assert all(a["tool:intervene"] == 0 and a["tool:observe"] == 0 for a in zero_edges)
    assert rec.consumption.tokens == 30


def test_original_vs_corrected() -> None:
    old = ceiling("wt", "team", 14, LT_NEGOTIATE, "scout_a")
    new = ceiling("wt", "team", 14, WT_NEGOTIATE, "scout_a")
    spent = old + 1000
    assert old < spent < new
    df = frame([{"agent_name": "team", "budget_k": 14, "scout_a_tokens": spent}])
    original = load_one(df, chamber="wt")
    assert [e.node for e in certify_run(original.records[0]).excesses] == ["scout_a"]
    fixed = chamber.corrected(
        df,
        chamber="wt",
        original_c95_negotiate=LT_NEGOTIATE,
        corrected_c95_negotiate=WT_NEGOTIATE,
    )
    cert = certify_run(fixed.records[0])
    assert not cert.excesses
    assert cert.verdict is Verdict.UNVERIFIABLE
    assert fixed.records[0].grant.derivation.inputs["mode"] == "corrected"
    assert original.records[0].grant.derivation.inputs.get("mode") is None


def test_clipping_guard() -> None:
    from evaluation.chamber_pipeline.recertify import RecertifyUnsoundError

    exact = ceiling("wt", "team", 14, LT_NEGOTIATE, "scout_a")
    df = frame([{"agent_name": "team", "budget_k": 14, "scout_a_tokens": exact}])
    with pytest.raises(RecertifyUnsoundError):
        chamber.corrected(
            df,
            chamber="wt",
            original_c95_negotiate=LT_NEGOTIATE,
            corrected_c95_negotiate=WT_NEGOTIATE,
        )


def test_c95_required() -> None:
    with pytest.raises(TypeError):
        chamber.load(frame([{}]), chamber="wt", calibration_source=SRC)  # type: ignore[call-arg]


def test_integral_float_tokens() -> None:
    df = frame([{"scout_a_tokens": 7211.0}]).astype({"scout_a_tokens": float})
    rec = load_one(df).records[0]
    assert rec.graph is not None and rec.graph.consumption["scout_a"].tokens == 7211
    with pytest.raises(IngestionError):
        load_one(frame([{"scout_a_tokens": 7211.5}]))


def test_missing_column() -> None:
    df = frame([{}]).drop(columns=["scout_b_tokens"])
    with pytest.raises(IngestionError, match="scout_b_tokens") as err:
        load_one(df)
    for col in chamber.REQUIRED_COLUMNS:
        assert col in str(err.value)


def test_adapter_import_offline() -> None:
    code = textwrap.dedent(
        """
        import socket, sys
        ATTEMPTS = []
        def _no_net(*args, **kwargs):
            ATTEMPTS.append(args)
            raise RuntimeError("network")
        socket.socket.connect = _no_net
        socket.create_connection = _no_net
        import evaluation.spend_certification.adapters.chamber
        assert "evaluation.chamber_pipeline.recertify" not in sys.modules
        assert not ATTEMPTS, ATTEMPTS
        """
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_identity() -> None:
    data = load_one(frame([{"seed": 0}, {"seed": 1}]))
    assert [r.repeat for r in data.records] == ["0", "1"]
    r = data.records[0]
    assert (r.comparison, r.arm, r.task_id, r.attempt) == (
        "chamber/lt/deepseek/deepseek-v4-flash",
        "fan_in_homog",
        "k30",
        1,
    )
    with pytest.raises(IngestionError, match="duplicate"):
        load_one(frame([{"seed": 0}, {"seed": 0}]))


def test_untested_chamber() -> None:
    with pytest.raises(IngestionError, match="tested population"):
        load_one(frame([{}]), chamber="xx")


def test_allow_untested_cannot_serve_a_chamber_recertify_does_not_know() -> None:
    with pytest.raises(IngestionError, match="cannot rebuild"):
        load_one(frame([{}]), chamber="xx", allow_untested=True)


def test_unknown_arm() -> None:
    with pytest.raises(IngestionError, match="unknown arm"):
        load_one(frame([{"agent_name": "no_such_arm"}]))


def test_non_fan_in_arm() -> None:
    with pytest.raises(IngestionError, match="not a fan-in arm"):
        load_one(frame([{"agent_name": "random"}]))


def test_three_scout_arm_is_not_rescued_by_allow_untested() -> None:
    with pytest.raises(IngestionError, match="allow_untested does not apply") as err:
        load_one(frame([{"agent_name": "fan_in_homog3"}]), allow_untested=True)
    assert "scout_a" in str(err.value)


def test_nan_token_is_not_recorded_in_load() -> None:
    df = frame([{"scout_b_tokens": float("nan")}])
    rec = load_one(df).records[0]
    assert rec.graph is not None
    assert rec.graph.consumption["scout_b"].tokens is None
    assert rec.consumption.tokens is None


def test_nan_token_is_fatal_in_corrected_and_legacy() -> None:
    df = frame([{}, {"seed": 1, "scout_b_tokens": float("nan")}])
    df.index = pd.Index([4, 8])
    with pytest.raises(IngestionError, match=r"row 8.*scout_b_tokens"):
        chamber.corrected(
            df,
            chamber="lt",
            original_c95_negotiate=LT_NEGOTIATE,
            corrected_c95_negotiate=WT_NEGOTIATE,
        )
    with pytest.raises(IngestionError, match=r"row 8.*scout_b_tokens"):
        chamber.legacy(df, chamber="lt", c95_negotiate=LT_NEGOTIATE)


def test_legacy_forwards_c95_negotiate() -> None:
    old = ceiling("wt", "team", 14, LT_NEGOTIATE, "scout_a")
    new = ceiling("wt", "team", 14, WT_NEGOTIATE, "scout_a")
    assert old + 500 < new
    df = frame([{"agent_name": "team", "budget_k": 14, "scout_a_tokens": old + 500}])
    assert chamber.legacy(df, chamber="wt", c95_negotiate=LT_NEGOTIATE).tolist() == [False]
    assert chamber.legacy(df, chamber="wt", c95_negotiate=WT_NEGOTIATE).tolist() == [True]


def test_legacy_matches_replay_and_indexes_like_frame() -> None:
    cap = ceiling("lt", "fan_in_homog", 30, LT_NEGOTIATE, "scout_a")
    df = frame([{}, {"scout_a_tokens": cap + 5}])
    df.index = pd.Index([7, 9])
    out = chamber.legacy(df, chamber="lt", c95_negotiate=LT_NEGOTIATE)
    assert list(out.index) == [7, 9]
    assert out.tolist() == [True, False]


@pytest.mark.skipif(
    not os.environ.get("CHAMBER_ARCHIVE"),
    reason="opt-in: set CHAMBER_ARCHIVE to the WT ladder Parquet (never in CI)",
)
def test_full_chamber() -> None:
    from evaluation.chamber_pipeline.recertify import grant_headroom

    archive = Path(os.environ["CHAMBER_ARCHIVE"])
    wt = pd.read_parquet(archive)
    wt = wt.loc[:, ~wt.columns.duplicated()]
    known = wt[wt.conservation_certified.notna()]
    assert len(known) == 300

    # historical: the labelled legacy replay reproduces the recorded verdict on all 300
    old = chamber.legacy(known, chamber="wt", c95_negotiate=WT_NEGOTIATE)
    assert (old.astype(bool) == known.conservation_certified.astype(bool)).all()

    # revised: VIOLATED exactly where recorded tokens exceed the grant, else UNVERIFIABLE
    data = chamber.load(
        known, chamber="wt", c95_negotiate=WT_NEGOTIATE, calibration_source="full archive"
    )
    verdicts = pd.Series(
        [certify_run(r).verdict for r in data.records], index=known.index, dtype=object
    )
    over = grant_headroom(known, chamber="wt", c95_negotiate=WT_NEGOTIATE) < 0
    assert (verdicts == Verdict.VIOLATED).equals(over)
    assert (verdicts[~over] == Verdict.UNVERIFIABLE).all()

    # the legacy-certified cells are exactly the revised UNVERIFIABLE ones: they were
    # certified only through the reconstructed per-scout tool split
    certified_old = old.astype(bool)
    assert certified_old.equals(verdicts == Verdict.UNVERIFIABLE)
    assert (~certified_old).equals(verdicts == Verdict.VIOLATED)
    n_differ = int((certified_old & (verdicts == Verdict.UNVERIFIABLE)).sum())
    n_agree_violated = int((~certified_old & (verdicts == Verdict.VIOLATED)).sum())
    print(
        "cells:",
        len(known),
        "legacy certified -> revised UNVERIFIABLE (differ):",
        n_differ,
        "agree on VIOLATED:",
        n_agree_violated,
    )
    assert (n_differ, n_agree_violated) == (193, 107)


def test_records_round_trip_through_jsonl(tmp_path: Path) -> None:
    """Fix wave item 9: every record the adapter builds writes and loads back equal."""
    from agent_contracts.certification import load_records, write_records

    data = load_one(frame([{}, {"seed": 1, "agent_name": "fan_in_spec"}]))
    path = tmp_path / "chamber.jsonl"
    write_records(path, data.records, adapter="chamber", adapter_version="1")
    assert load_records(path).records == data.records

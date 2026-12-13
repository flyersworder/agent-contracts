"""Shared builders for certification tests."""

from __future__ import annotations

from typing import Any

import pytest

from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Derivation,
    Grant,
    Limit,
    RunRecord,
    StopStatus,
)


def make_grant(**limits: float | int) -> Grant:
    """A fully finite grant; keyword overrides replace individual limits."""
    values: dict[str, float | int] = {
        "tokens": 1000,
        "cost_usd": 1.0,
        "tool_invocations": 40,
        "iterations": 10,
        "time_s": 600,
    }
    values.update(limits)
    return Grant(
        limits={k: Limit(bound=Bound.FINITE, value=v) for k, v in values.items()},
        derivation=Derivation(adapter="test@1", formula="fixture"),
    )


def make_record(**overrides: Any) -> RunRecord:
    """A fully observed single-node record, within every finite limit."""
    fields: dict[str, Any] = {
        "run_id": "run-1",
        "comparison": "cmp",
        "arm": "a",
        "task_id": "t1",
        "repeat": "0",
        "attempt": 1,
        "grant": make_grant(),
        "consumption": Consumption(
            tokens=500,
            cost_usd=0.5,
            tool_invocations=10,
            iterations=3,
            elapsed_s=100.0,
        ),
        "score": 1.0,
        "stop_status": StopStatus.OBSERVED,
        "source": "fixture:1",
    }
    fields.update(overrides)
    return RunRecord(**fields)


@pytest.fixture(name="make_record")
def _make_record_fixture() -> Any:
    return make_record

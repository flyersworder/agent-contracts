"""Saved mini-SWE-agent trajectories, written in the generic JSONL record format.

Usage::

    python -m evaluation.spend_certification.live_demo.records OUT.jsonl ARM=DIR [ARM=DIR ...]

``DIR`` is the output directory of mini's SWE-bench runner for one arm: one
``<instance>/<instance>.traj.json`` per task.

Everything comes from the run's OWN trajectory (``DefaultAgent.serialize``,
mini-SWE-agent 3.1.0):

- the grant from ``info.config.agent``: ``cost_limit`` bounds ``cost_usd``,
  ``step_limit`` bounds model calls (``iterations``), ``wall_time_limit_seconds``
  bounds ``time_s``; mini reads a limit of 0 as none. Tokens and tool calls have
  no limit;
- the cost as the sum of the cost each call recorded (a reply, or a format
  error, which is billed too), plus what ``BoundedAgent`` charged at worst case
  for attempts whose outcome it could not know (``info.bounded.assumed_cost_usd``;
  the recorded cost is then an upper bound). The sum must equal
  ``info.model_stats.instance_cost``, the total the agent stopped on; if it
  does not, the cost is not recorded and an issue says so;
- the calls from ``info.model_stats.api_calls``;
- the stop from ``info.exit_status``. ``LimitsExceeded`` is a stop on the
  dimension the exit message names (``stop_dimension``, written by
  ``BoundedAgent``), else on the limit that the recorded spend reached.

A trajectory records no start time, so elapsed time is not recorded: a run with
a wall-time limit is unverifiable on time. Runs are not graded here (score null).
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ADAPTER = "mini-swe-agent-trajectory@1"
ADAPTER_VERSION = "1"
COMPARISON = "live-demo"
FORMULA = (
    "limits from the run's own trajectory (info.config.agent): cost_limit, step_limit, "
    "wall_time_limit_seconds, 0 = none; no token or tool-call limit"
)
HEADER: dict[str, Any] = {
    "kind": "header",
    "format": "agent-contracts/run-records",
    "version": "1",
    "adapter": ADAPTER,
    "adapter_version": ADAPTER_VERSION,
    "notes": ["mini-SWE-agent trajectories; each run's grant and spend are read from its own file"],
}
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
TOLERANCE = 1e-9  # USD: the per-call costs are summed in a different order than the agent's


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _limit(value: object, *, count: bool) -> dict[str, Any]:
    number = _number(value)
    if number is None or number < 0:
        return {"bound": "unknown"}
    if number == 0:
        return {"bound": "unbounded"}
    if count:
        return (
            {"bound": "finite", "value": int(number)}
            if number == int(number)
            else {"bound": "unknown"}
        )
    return {"bound": "finite", "value": number}


def _issue(key: dict[str, str], source: str, message: str, dimensions: list[str]) -> dict[str, Any]:
    issue = {
        "source": source,
        "message": message,
        "key": {**key, "attempt": 1},
        "dimensions": dimensions,
    }
    return {"kind": "issue", "issue": issue}


def _stop_dimension(
    exit_extra: Mapping[str, Any], limits: Mapping[str, Any], cost: float | None, calls: int | None
) -> str:
    named = exit_extra.get("stop_dimension")
    if named in ("cost_usd", "iterations", "time_s"):
        return str(named)
    c, s = limits["cost_usd"], limits["iterations"]
    if c["bound"] == "finite" and cost is not None and cost >= c["value"]:
        return "cost_usd"
    if s["bound"] == "finite" and calls is not None and calls >= s["value"]:
        return "iterations"
    return "unknown"


def record_from_trajectory(
    trajectory: Mapping[str, Any],
    *,
    arm: str,
    task_id: str,
    source: str,
    comparison: str = COMPARISON,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """(record line, issue lines) for one saved trajectory."""
    info = _mapping(trajectory.get("info"))
    config = _mapping(info.get("config"))
    agent = _mapping(config.get("agent"))
    stats = _mapping(info.get("model_stats"))
    messages = trajectory.get("messages")
    messages = messages if isinstance(messages, list) else []
    key = {"comparison": comparison, "arm": arm, "task_id": task_id, "repeat": "0"}
    issues: list[dict[str, Any]] = []

    limits = {
        "tokens": {"bound": "unbounded"},
        "tool_invocations": {"bound": "unbounded"},
        "cost_usd": _limit(agent.get("cost_limit"), count=False),
        "iterations": _limit(agent.get("step_limit"), count=True),
        "time_s": _limit(agent.get("wall_time_limit_seconds"), count=False),
    }

    per_call = [_number(_mapping(_mapping(m).get("extra")).get("cost")) for m in messages]
    assumed = _number(_mapping(info.get("bounded")).get("assumed_cost_usd")) or 0.0
    summed = math.fsum([assumed, *(c for c in per_call if c is not None)])
    total = _number(stats.get("instance_cost"))
    raw_calls = _number(stats.get("api_calls"))
    calls = (
        int(raw_calls)
        if raw_calls is not None and raw_calls >= 0 and raw_calls == int(raw_calls)
        else None
    )
    cost: float | None = total
    if total is None or abs(summed - total) > TOLERANCE:
        cost = None
        issues.append(
            _issue(
                key,
                source,
                "per-call costs do not add up to the run total (info.model_stats.instance_cost); cost not recorded",
                ["cost_usd"],
            )
        )
    elif total == 0 and calls != 0:
        cost = None
        issues.append(
            _issue(
                key,
                source,
                "cost recorded as $0 for a run with model calls; not a recorded cost",
                ["cost_usd"],
            )
        )

    status = info.get("exit_status")
    status = status if isinstance(status, str) and status else None
    exit_extra = _mapping(_mapping(messages[-1]).get("extra")) if messages else {}
    stops: list[dict[str, str]] = []
    if status == "LimitsExceeded":
        dimension = _stop_dimension(exit_extra, limits, cost, calls)
        stops.append(
            {"dimension": dimension, "phase": "agent", "source_event": "exit_status=LimitsExceeded"}
        )
    elif status == "TimeExceeded":
        stops.append(
            {"dimension": "time_s", "phase": "agent", "source_event": "exit_status=TimeExceeded"}
        )

    inputs: dict[str, Any] = {
        "agent_type": str(config.get("agent_type", "")),
        "exit_status": status or "",
    }
    if assumed:
        inputs["assumed_cost_usd"] = assumed  # worst-case charges inside cost_usd
    derivation = {"adapter": ADAPTER, "formula": FORMULA, "inputs": inputs}
    provenance = {"harness": f"mini-swe-agent {info.get('mini_version', '')}".strip()}
    model = _mapping(config.get("model")).get("model_name")
    if isinstance(model, str) and model:
        provenance["model"] = model
    record: dict[str, Any] = {
        "run_id": f"{arm}/{task_id}",
        **key,
        "source": source,
        "score": None,
        "stop_status": "observed" if status is not None else "not_reported",
        "grant": {"limits": limits, "derivation": derivation},
        "consumption": {"cost_usd": cost, "iterations": calls},
        "provenance": provenance,
    }
    if stops:
        record["stops"] = stops
    return {"kind": "record", "record": record}, issues


def convert(arms: Mapping[str, Path]) -> list[dict[str, Any]]:
    """Record and issue lines for every ``*.traj.json`` under each arm's directory."""
    lines: list[dict[str, Any]] = []
    for arm, root in arms.items():
        for path in sorted(root.glob("*/*.traj.json")):
            task_id = path.name.removesuffix(".traj.json")
            source = f"{arm}/{path.parent.name}/{path.name}"
            try:
                trajectory = json.loads(path.read_text())
            except (OSError, ValueError):
                trajectory = None
            if not isinstance(trajectory, dict) or not SAFE.fullmatch(task_id) or ".." in task_id:
                message = "skipped a trajectory: unreadable, not an object, or an unsafe name"
                lines.append({"kind": "issue", "issue": {"source": f"{arm}/", "message": message}})
                continue
            record, issues = record_from_trajectory(
                trajectory, arm=arm, task_id=task_id, source=source
            )
            lines += [record, *issues]
    return lines


def main(argv: list[str]) -> int:
    pairs = [a.partition("=") for a in argv[2:]]
    if len(argv) < 3 or any(
        not name or not sep or not SAFE.fullmatch(name) for name, sep, _ in pairs
    ):
        print(__doc__)
        return 2
    lines = convert({name: Path(directory) for name, _, directory in pairs})
    with Path(argv[1]).open("w") as fh:
        for line in [HEADER, *lines]:
            fh.write(json.dumps(line) + "\n")
    n_records = sum(line["kind"] == "record" for line in lines)
    print(f"wrote {n_records} records and {len(lines) - n_records} issues to {argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

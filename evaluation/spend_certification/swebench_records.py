"""SWE-bench Verified bash-only records, written in the generic JSONL format.

No adapter: this script writes ``docs/spend-certification-record-format.md``
lines as plain JSON, which ``load_records`` validates. It is the adapter-free
route that page describes, run on a public leaderboard.

Usage::

    python -m evaluation.spend_certification.swebench_records DATA OUT.jsonl

``DATA`` holds the published records (all public, about 57 MB):

- ``entries/<entry>/per_instance_details.json``: per run ``cost``,
  ``api_calls`` and ``resolved`` (github.com/SWE-bench/experiments,
  ``evaluation/verified/<entry>``);
- ``trajs/<entry>.json``: one sampled trajectory per entry, the source of the
  entry's grant (``info.config.agent``);
- ``heads/<entry>__<instance>.head``: the first 48 KB of the trajectory of
  every run that ended over its cost limit, the source of its stop
  (``info.exit_status``).

The grant follows mini-SWE-agent's ``DefaultAgent``: before each model call it
stops with ``LimitsExceeded`` once ``0 < step_limit <= n_calls`` or
``0 < cost_limit <= cost`` (``src/minisweagent/agents/default.py``, the same
check in v1.17.2 and v2.0.0). So ``step_limit`` bounds model calls
(``iterations``) and ``cost_limit`` bounds ``cost_usd``; a limit of 0 means
none. The agent has no run-level time, token or tool-call limit (only a
per-command timeout), so those three are unbounded.

An entry's grant is read from its ONE sampled trajectory and applied to all its
runs. An entry whose trajectory records no limits, or is not online, gets
``unknown`` limits, so its runs are unverifiable on cost and calls, never
violated. A cost of $0 is not a recorded cost (it is written as an issue). A
run's stop is ``observed`` only where its exit status was read; elsewhere it is
``not_reported``. Entry names and instance ids come from downloaded data and are
accepted only as plain names.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any, TypeGuard

ADAPTER = "swebench-bash-only@1"
ADAPTER_VERSION = "1"
COMPARISON = "swebench-verified-bash-only"
FORMULA = (
    "mini-SWE-agent DefaultAgent: stop before a model call once 0 < step_limit <= "
    "n_calls or 0 < cost_limit <= cost; limits from the entry's sampled trajectory "
    "(info.config.agent); no run-level time, token or tool-call limit"
)
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
EXIT = re.compile(r'"exit_status"\s*:\s*"([^"]*)"')
VERSION = re.compile(r"mini-(v\d+\.\d+\.\d+)")


def _safe(name: str) -> bool:
    return bool(SAFE.fullmatch(name)) and ".." not in name


def _num(x: object) -> TypeGuard[int | float]:
    """A finite JSON number (json.loads accepts NaN and Infinity; they are not values)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _load_object(path: Path) -> dict[str, Any] | None:
    """The file's top-level JSON object, or None if it is unreadable or not an object."""
    try:
        value = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _dict(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _limit(value: object, *, count: bool) -> dict[str, Any]:
    """A recorded mini-SWE-agent limit: 0 means none."""
    if not _num(value) or value < 0:
        return {"bound": "unknown"}
    if value == 0:
        return {"bound": "unbounded"}
    if count:
        if value != int(value):
            return {"bound": "unknown"}
        return {"bound": "finite", "value": int(value)}
    return {"bound": "finite", "value": float(value)}


def _grant(trajs: Path, entry: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(limits for cost_usd and iterations, derivation inputs) for one entry."""
    f = trajs / f"{entry}.json"
    traj = _load_object(f) if f.exists() else None
    agent = _dict(_dict(_dict(traj).get("info")).get("config")).get("agent")
    step, cost = _dict(agent).get("step_limit"), _dict(agent).get("cost_limit")
    if not (_num(step) and _num(cost)):  # the pilot's rule: both recorded, or neither counts
        why = (
            "trajectory not online"
            if not f.exists()
            else "trajectory unreadable"
            if traj is None
            else "trajectory records no limits"
        )
        return (
            {"iterations": {"bound": "unknown"}, "cost_usd": {"bound": "unknown"}},
            {"grant": "unrecorded", "why": why},
        )
    return (
        {"iterations": _limit(step, count=True), "cost_usd": _limit(cost, count=False)},
        {"grant": "recorded", "step_limit": step, "cost_limit": cost},
    )


def _exit_status(heads: Path, entry: str, iid: str) -> str | None:
    f = heads / f"{entry}__{iid}.head"
    if not f.exists():
        return None
    head = f.read_bytes().decode("utf-8", "replace")
    m = EXIT.search(head)
    return m.group(1) if m else None


def _stop_dimension(limits: dict[str, Any], cost: float | None, calls: int | None) -> str:
    c, s = limits["cost_usd"], limits["iterations"]
    if c["bound"] == "finite" and cost is not None and cost >= c["value"]:
        return "cost_usd"
    if s["bound"] == "finite" and calls is not None and calls >= s["value"]:
        return "iterations"
    return "unknown"


def _skip_issue(what: str, why: str) -> dict[str, Any]:
    """An unattributable issue; the offending name is never echoed."""
    return {"kind": "issue", "issue": {"source": "entries/", "message": f"skipped {what}: {why}"}}


def convert(data: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """(records, issues, entries and runs skipped) for every published entry.

    A skipped entry (unsafe name, unreadable details) or run (unsafe id, not an
    object) is also written as an unattributable issue, so the report shows
    coverage is incomplete.
    """
    records: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    skipped = 0
    for d in sorted((data / "entries").iterdir()):
        details = d / "per_instance_details.json"
        if not details.exists():
            continue
        runs = _load_object(details) if _safe(d.name) else None
        if runs is None:
            skipped += 1
            issues.append(
                _skip_issue("an entry", "unsafe name or unreadable per_instance_details.json")
            )
            continue
        entry = d.name
        limits, inputs = _grant(data / "trajs", entry)
        version = VERSION.search(entry)
        derivation: dict[str, Any] = {
            "adapter": ADAPTER,
            "formula": FORMULA,
            "inputs": {"trajectory": f"trajs/{entry}.json", **inputs},
        }
        if version:
            derivation["harness_version"] = f"mini-swe-agent {version.group(1)}"
        grant = {
            "limits": {
                "tokens": {"bound": "unbounded"},
                "tool_invocations": {"bound": "unbounded"},
                "time_s": {"bound": "unbounded"},
                **limits,
            },
            "derivation": derivation,
        }
        for iid, v in runs.items():
            if not isinstance(v, dict) or not _safe(iid):
                skipped += 1
                issues.append(
                    _skip_issue(f"a run of {entry}", "unsafe instance id or not an object")
                )
                continue
            raw_cost, raw_calls = v.get("cost"), v.get("api_calls")
            cost = float(raw_cost) if _num(raw_cost) and raw_cost > 0 else None
            calls = (
                int(raw_calls)
                if _num(raw_calls) and raw_calls >= 0 and raw_calls == int(raw_calls)
                else None
            )
            resolved = v.get("resolved")
            key = {"comparison": COMPARISON, "arm": entry, "task_id": iid, "repeat": "0"}
            status = _exit_status(data / "heads", entry, iid)
            record: dict[str, Any] = {
                "run_id": f"{entry}/{iid}",
                **key,
                "source": f"entries/{entry}/per_instance_details.json#{iid}",
                "score": (1.0 if resolved else 0.0) if isinstance(resolved, bool) else None,
                "stop_status": "observed" if status is not None else "not_reported",
                "grant": grant,
                "consumption": {"cost_usd": cost, "iterations": calls},
            }
            if status == "LimitsExceeded":
                record["stops"] = [
                    {
                        "dimension": _stop_dimension(limits, cost, calls),
                        "phase": "agent",
                        "source_event": "exit_status=LimitsExceeded",
                    }
                ]
            if version:
                record["provenance"] = {"harness": f"mini-swe-agent {version.group(1)}"}
            records.append({"kind": "record", "record": record})
            if _num(raw_cost) and raw_cost == 0:
                issues.append(
                    {
                        "kind": "issue",
                        "issue": {
                            "source": record["source"],
                            "message": "cost recorded as $0; not a recorded cost",
                            "key": {**key, "attempt": 1},
                            "dimensions": ["cost_usd"],
                        },
                    }
                )
    return records, issues, skipped


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    data, out = Path(argv[1]), Path(argv[2])
    records, issues, skipped = convert(data)
    header = {
        "kind": "header",
        "format": "agent-contracts/run-records",
        "version": "1",
        "adapter": ADAPTER,
        "adapter_version": ADAPTER_VERSION,
        "notes": [
            "SWE-bench Verified bash-only, mini-SWE-agent entries",
            "each entry's grant is read from one sampled trajectory and applied to all its runs",
        ],
    }
    with out.open("w") as fh:
        for line in [header, *records, *issues]:
            fh.write(json.dumps(line) + "\n")
    print(f"wrote {len(records)} records and {len(issues)} issues to {out}; skipped {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

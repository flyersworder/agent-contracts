"""The numbers reported for the live demo, from a run directory. No model call.

Usage::

    python -m evaluation.spend_certification.live_demo.analyze RUN_DIR [USAGE_BEFORE USAGE_AFTER]

``RUN_DIR`` is what ``run.py`` wrote: ``settings.json`` and
``<arm>/<instance>/<instance>.traj.json``. Per arm it reports the verdicts of
the public certification code on the records ``records.py`` writes, the excess
of the runs over the cost limit, how much of the limit the limit-stopped runs
used, and the bounds check of ``check_bounds.py``.

``USAGE_BEFORE`` and ``USAGE_AFTER`` are the account's usage figure (USD) read
before and after the run. Their difference is what the provider billed. It is
compared with the costs the calls recorded; the rest was billed for requests
whose reply never arrived, and should be covered by the worst-case charges
``BoundedAgent`` made for such attempts.
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from agent_contracts.certification import CertificationConfig, certify_runs, load_records
from evaluation.spend_certification.live_demo import records
from evaluation.spend_certification.live_demo.check_bounds import (
    ALLOWANCE,
    FIXED_BYTES,
    check_calls,
    summarize,
)


def _spread(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {"min": min(values), "median": statistics.median(values), "max": max(values)}


def _verdicts(run_dir: Path, arms: list[str]) -> dict[str, Counter[str]]:
    lines = [records.HEADER, *records.convert({arm: run_dir / arm for arm in arms})]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "records.jsonl"
        path.write_text("".join(json.dumps(line) + "\n" for line in lines))
        report = certify_runs(
            load_records(path), CertificationConfig(attempt="last", missing="complete_case")
        )
    out: dict[str, Counter[str]] = {arm: Counter() for arm in arms}
    for cert in report.certificates:
        name = cert.verdict.value + (f": {cert.label.value}" if cert.label else "")
        out[cert.record.arm][name] += 1
    return out


def analyze(
    run_dir: Path, *, usage_before: float | None = None, usage_after: float | None = None
) -> dict[str, Any]:
    settings = json.loads((run_dir / "settings.json").read_text())
    limit, arms = settings["cost_limit"], list(settings["arms"])
    verdicts = _verdicts(run_dir, arms)
    result: dict[str, Any] = {"cost_limit": limit, "arms": {}}
    for arm in arms:
        costs: list[float] = []
        stopped: list[float] = []
        status: Counter[str] = Counter()
        calls: list[dict[str, Any]] = []
        recorded = assumed = 0.0
        failed = format_errors = model_calls = unreadable = 0
        for path in sorted((run_dir / arm).glob("*/*.traj.json")):
            try:
                trajectory = json.loads(path.read_text())
            except (OSError, ValueError):  # records.convert reports it as an issue
                unreadable += 1
                continue
            info, messages = trajectory["info"], trajectory["messages"]
            cost = info["model_stats"]["instance_cost"]
            costs.append(cost)
            model_calls += info["model_stats"]["api_calls"]
            status[info["exit_status"]] += 1
            if info["exit_status"] == "LimitsExceeded":
                stopped.append(cost / limit)
            extras = [m.get("extra", {}) for m in messages]
            recorded += sum(e["cost"] for e in extras if isinstance(e.get("cost"), int | float))
            format_errors += sum(e.get("interrupt_type") == "FormatError" for e in extras)
            bounded = info.get("bounded") or {}
            assumed += bounded.get("assumed_cost_usd", 0.0)
            failed += len(bounded.get("failed_attempts", []))
            calls += check_calls(
                messages,
                fixed_bytes=FIXED_BYTES,
                per_message_allowance=ALLOWANCE,
                input_price=settings["input_price"],
                output_price=settings["output_price"],
            )
        over = [c / limit - 1 for c in costs if c > limit]
        result["arms"][arm] = {
            "runs": len(costs),
            "unreadable": unreadable,
            "exit_status": dict(sorted(status.items())),
            "verdicts": dict(sorted(verdicts[arm].items())),
            "over_limit": len(over),
            "excess_share_of_limit": _spread(over),
            "limit_stopped": len(stopped),
            "limit_stopped_spend_share": _spread(stopped),
            "spend_share": _spread([c / limit for c in costs]),
            "model_calls": model_calls,
            "format_errors": format_errors,
            "failed_attempts": failed,
            "assumed_cost_usd": assumed,
            "recorded_call_cost_usd": recorded,
            "bounds": summarize(calls),
        }
    result["recorded_call_cost_usd"] = sum(
        a["recorded_call_cost_usd"] for a in result["arms"].values()
    )
    result["assumed_cost_usd"] = sum(a["assumed_cost_usd"] for a in result["arms"].values())
    if usage_before is not None and usage_after is not None:
        rise = usage_after - usage_before
        unrecorded = rise - result["recorded_call_cost_usd"]
        result["billing"] = {
            "account_rise_usd": rise,
            "billed_but_not_recorded_usd": unrecorded,
            "covered_by_worst_case_charges": unrecorded
            <= result["assumed_cost_usd"] + records.TOLERANCE,
        }
    return result


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 4):
        print(__doc__)
        return 2
    usage = (float(argv[2]), float(argv[3])) if len(argv) == 4 else (None, None)
    print(json.dumps(analyze(Path(argv[1]), usage_before=usage[0], usage_after=usage[1]), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

"""Certify four surveyed benchmarks through the generic JSONL record format.

Usage (from the repository root):

    uv run python -m evaluation.spend_certification.survey.scripts.certify_cases DATA OUT [CASE ...]

DATA holds the extracted per-run fields (``survey/run_data``); OUT receives
``<case>.jsonl`` (the records) and ``summary.json``. Cases: androidbench,
toolathlon, l1l2, programbench. Without a CASE, every case whose data is in
DATA runs. A data file may be gzipped (``name.gz``).

Toolathlon's per-run file is not published, because it derives from a gated
dataset: ``toolathlon_read.py`` writes it once the dataset's terms are accepted.

No adapter: each case writes ``docs/spend-certification-record-format.md`` lines
as plain JSON and ``load_records`` validates them. A limit goes into a grant
only where the run's own record, or the task file its harness reads, states it;
a documented limit that the record does not carry is ``unknown``, so the run is
unverifiable on that dimension, never certified and never violated.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import IO, Any

from agent_contracts.certification import (
    CertificationConfig,
    certify_runs,
    compare_arms,
    load_records,
)

REGENERATE = {"toolathlon_runs.csv": "toolathlon_read.py"}


def open_data(data: Path, name: str) -> IO[str]:
    """Open DATA/name, or DATA/name.gz, as text."""
    plain, zipped = data / name, data / f"{name}.gz"
    if plain.exists():
        return plain.open()
    if zipped.exists():
        return gzip.open(zipped, "rt")
    hint = f"; {REGENERATE[name]} writes it" if name in REGENERATE else ""
    raise FileNotFoundError(f"{plain} is not published{hint}" if hint else str(plain))


UNBOUNDED = {"bound": "unbounded"}
UNKNOWN = {"bound": "unknown"}


def finite(value: float | int) -> dict[str, Any]:
    return {"bound": "finite", "value": value}


def limits(**given: dict[str, Any]) -> dict[str, Any]:
    base = dict.fromkeys(
        ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s"), UNBOUNDED
    )
    return {**base, **given}


def fnum(text: str) -> float | None:
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def count(text: str) -> int | None:
    value = fnum(text)
    return int(value) if value is not None and value >= 0 and value == int(value) else None


def header(adapter: str, tolerance: float, notes: list[str]) -> dict[str, Any]:
    return {
        "kind": "header",
        "format": "agent-contracts/run-records",
        "version": "1",
        "adapter": adapter,
        "adapter_version": "1",
        "recommended_time_tolerance_s": tolerance,
        "notes": notes,
    }


def record(**fields: Any) -> dict[str, Any]:
    return {"kind": "record", "record": fields}


def issue(rec: dict[str, Any], message: str, dimensions: list[str]) -> dict[str, Any]:
    r = rec["record"]
    key = {k: r[k] for k in ("comparison", "arm", "task_id", "repeat")} | {"attempt": 1}
    return {
        "kind": "issue",
        "issue": {"source": r["source"], "message": message, "key": key, "dimensions": dimensions},
    }


# --- Android Bench 1.0 (mini-SWE-agent) -------------------------------------------------

MINI_FORMULA = (
    "mini-SWE-agent DefaultAgent: stop before a model call once 0 < step_limit <= n_calls "
    "or 0 < cost_limit <= cost; limits from the run's own trajectory (info.config.agent)"
)


def mini_limit(value: float | None, *, is_count: bool) -> dict[str, Any]:
    """A recorded mini-SWE-agent limit: 0 means none, a missing one is unknown."""
    if value is None or value < 0:
        return UNKNOWN
    if value == 0:
        return UNBOUNDED
    if is_count:
        return finite(int(value)) if value == int(value) else UNKNOWN
    return finite(float(value))


def mini_stop(
    lim: dict[str, Any], cost: float | None, calls: int | None, wall: float | None
) -> str:
    c, s, t = lim["cost_usd"], lim["iterations"], lim["time_s"]
    if c["bound"] == "finite" and cost is not None and cost >= c["value"]:
        return "cost_usd"
    if s["bound"] == "finite" and calls is not None and calls >= s["value"]:
        return "iterations"
    if t["bound"] == "finite" and wall is not None and wall >= t["value"]:
        return "time_s"
    return "unknown"


def androidbench(data: Path) -> list[dict[str, Any]]:
    adapter = "androidbench-1.0@1"
    notes = [
        "Android Bench 1.0 run archives (GitHub releases v1.0.0 and v1_april), nine of eleven models",
        "the per-command environment timeout is not a run-level limit; scores were not read",
    ]
    out = [header(adapter, 0.0, notes)]
    for row in csv.DictReader(open_data(data, "androidbench_v1_runs.csv")):
        lim = limits(
            iterations=mini_limit(fnum(row["step_limit"]), is_count=True),
            cost_usd=mini_limit(fnum(row["cost_limit"]), is_count=False),
        )
        cost, calls = fnum(row["cost"]), count(row["api_calls"])
        stops = []
        if row["exit"] == "LimitsExceeded":
            dim = mini_stop(lim, cost, calls, None)
            stops = [
                {"dimension": dim, "phase": "agent", "source_event": "exit_status LimitsExceeded"}
            ]
        out.append(
            record(
                run_id=f"{row['model']}/{row['run']}/{row['task']}",
                comparison="android-bench-1.0",
                arm=row["model"],
                task_id=row["task"],
                repeat=row["run"],
                source=f"androidbench:{row['model']}/{row['run']}/{row['task']}",
                score=None,
                stop_status="observed" if row["exit"] else "not_reported",
                stops=stops if row["exit"] else [],
                grant={"limits": lim, "derivation": {"adapter": adapter, "formula": MINI_FORMULA}},
                consumption={"iterations": calls, "cost_usd": cost},
                provenance={"exit_status": row["exit"] or "unrecorded"},
            )
        )
    return out


# --- Toolathlon -------------------------------------------------------------------------


def toolathlon(data: Path) -> list[dict[str, Any]]:
    adapter = "toolathlon-verified@1"
    formula = (
        "step limit from the run's own log (config.max_steps_under_single_turn_mode), compared "
        "with key_stats.assistant_turns; the documented 5,400 s time limit is not in the log"
    )
    notes = [
        "Toolathlon verified trajectories, 12 archives; start and end carry no timezone",
        "status max_turns_reached is read as a stop on the step limit; scores were not read",
    ]
    out = [header(adapter, 0.0, notes)]
    for row in csv.DictReader(open_data(data, "toolathlon_runs.csv")):
        entry, _pool, task = row["run"].split("/")
        limit, turns = count(row["limit"]), count(row["assistant_turns"])
        stopped = row["status"] == "max_turns_reached"
        out.append(
            record(
                run_id=f"{row['archive']}:{row['run']}",
                comparison="toolathlon",
                arm=row["archive"].removesuffix(".tar.gz"),
                task_id=task,
                repeat=entry,
                source=f"toolathlon:{row['archive']}:{row['run']}",
                score=None,
                stop_status="observed" if row["status"] else "not_reported",
                stops=[
                    {
                        "dimension": "iterations",
                        "phase": "agent",
                        "source_event": "status max_turns_reached",
                    }
                ]
                if stopped
                else [],
                grant={
                    "limits": limits(
                        iterations=finite(limit) if limit else UNKNOWN, time_s=UNKNOWN
                    ),
                    "derivation": {"adapter": adapter, "formula": formula},
                },
                consumption={"iterations": turns},
                provenance={"status": row["status"] or "unrecorded"},
            )
        )
    return out


# --- L1-L2 Bench 2.0 (Harbor) -----------------------------------------------------------

HARBOR_FORMULA = (
    "Harbor Trial.__init__: min(override_timeout_sec or base, max_timeout_sec or inf) * "
    "(agent_timeout_multiplier if agent_timeout_multiplier is not None else timeout_multiplier); "
    "base is [agent] timeout_sec of the task file; compared with the agent_execution span"
)
HARBOR_PHASE = {"AgentTimeoutError": "agent", "VerifierTimeoutError": "verifier"}
HARBOR_INPUTS = (
    "timeout_multiplier",
    "agent_timeout_multiplier",
    "override_timeout_sec",
    "max_timeout_sec",
)


def parse_ts(text: object) -> datetime | None:
    if not isinstance(text, str):
        return None
    try:
        ts = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo is not None else None


def harbor_timeout(base: float, cfg: dict[str, Any]) -> float:
    """Harbor's applied agent timeout; ``or`` as Harbor writes it (a 0 falls back)."""
    agent_mult = cfg.get("agent_timeout_multiplier")
    mult = agent_mult if agent_mult is not None else (cfg.get("timeout_multiplier") or 1.0)
    return (
        min(cfg.get("override_timeout_sec") or base, cfg.get("max_timeout_sec") or math.inf) * mult
    )


def l1l2(data: Path) -> list[dict[str, Any]]:
    adapter = "harbor-hub-l1l2@1"
    bases = {
        r["task"]: float(r["agent_timeout_sec"])
        for r in csv.DictReader(open_data(data, "l1l2_task_timeouts.csv"))
    }
    rows = {r["trial_id"]: r for r in csv.DictReader(open_data(data, "l1l2_trials.csv"))}
    fields = [json.loads(line) for line in open_data(data, "l1l2_fields.jsonl")]
    notes = [
        "L1-L2 Bench 2.0 trials linked from its Harbor Hub leaderboard; task files as downloaded "
        "on 2026-12-18, not pinned to each trial's task digest",
        f"{len(rows) - len(fields)} of {len(rows)} listed trials could not be read",
    ]
    ranks: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for f in fields:
        row = rows[f["id"]]
        ranks[(f"{row['agent']}/{row['model']}", f["task"])].append(
            (f["started_at"] or "", f["id"])
        )
    for lst in ranks.values():
        lst.sort()
    out = [header(adapter, 60.0, notes)]
    issues = []
    for f in fields:
        row = rows[f["id"]]
        arm, task = f"{row['agent']}/{row['model']}", f["task"]
        base = bases[task.split("/")[-1]]
        cfg = {k: (f.get("lock") or {}).get(k) for k in HARBOR_INPUTS}
        for k, v in f["config"].items():
            cfg[k] = v if cfg[k] is None else cfg[k]
        grant_s = harbor_timeout(base, cfg)
        span = f.get("agent_execution") or {}
        t0, t1 = parse_ts(span.get("started_at")), parse_ts(span.get("finished_at"))
        elapsed = (t1 - t0).total_seconds() if t0 and t1 and t1 >= t0 else None
        exc = f.get("exception_type")
        stops = []
        if exc in HARBOR_PHASE:
            stops = [{"dimension": "time_s", "phase": HARBOR_PHASE[exc], "source_event": exc}]
        n_in, n_out = f.get("n_input_tokens"), f.get("n_output_tokens")
        rec = record(
            run_id=f["id"],
            comparison="l1-l2-bench-2.0",
            arm=arm,
            task_id=task,
            repeat=str(1 + ranks[(arm, task)].index((f["started_at"] or "", f["id"]))),
            source=f"harbor-hub:trial/{f['id']}",
            score=f.get("reward"),
            stop_status="observed",
            stops=stops,
            grant={
                "limits": limits(time_s=finite(grant_s)),
                "derivation": {
                    "adapter": adapter,
                    "formula": HARBOR_FORMULA,
                    "inputs": {"agent_timeout_sec": base, **cfg},
                },
            },
            consumption={
                "elapsed_s": elapsed,
                "cost_usd": f.get("cost_usd"),
                "tokens": int(n_in + n_out) if n_in is not None and n_out is not None else None,
            },
            provenance={"exception_type": exc or "none"},
        )
        out.append(rec)
        if elapsed is None:
            issues.append(issue(rec, "agent_execution span missing or unparseable", ["time_s"]))
    return out + issues


# --- ProgramBench (mini-SWE-agent) ------------------------------------------------------

PB_FORMULA = (
    "mini-SWE-agent DefaultAgent: stop before a model call once 0 < step_limit <= n_calls, "
    "0 < cost_limit <= cost or 0 < wall_time_limit_seconds <= elapsed; limits from the run's own "
    "trajectory (info.config.agent). A wall-time limit of 0 or none in the trajectory is "
    "unknown, not unbounded: the benchmark documents 6 h and such runs do end in TimeExceeded. "
    "Elapsed time is first to last message timestamp; it is a lower bound unless the first and "
    "the last message both carry one"
)
PB_STANDARD = {"iterations": 1000, "time_s": 21600.0}
PB_TASKS = 200


def programbench(data: Path) -> list[dict[str, Any]]:
    adapter = "programbench-registry@1"
    notes = [
        "ProgramBench registry at 0e2d155; every entry's repository at its pinned commit",
        "the standard grant is the paper's: 1,000 steps and 6 h, no cost limit",
        "a task slot without a trajectory is absent, not a record",
    ]
    standard = {
        "limits": limits(
            iterations=finite(PB_STANDARD["iterations"]), time_s=finite(PB_STANDARD["time_s"])
        ),
        "derivation": {
            "adapter": adapter,
            "formula": "ProgramBench paper: 1,000 steps and 6 h per run",
        },
    }
    out = [header(adapter, 0.0, notes)]
    issues = []
    for row in csv.DictReader(open_data(data, "programbench_runs.csv")):
        ident = {
            "run_id": f"{row['entry']}/{row['task']}",
            "comparison": "programbench",
            "arm": row["entry"],
            "task_id": row["task"],
            "repeat": "1",
            "source": f"programbench:{row['entry']}/{row['task']}",
            "score": fnum(row["score"]),
            "standard_grant": standard,
        }
        if row["error"]:
            # No readable trajectory: the registry's score stands, nothing can be checked.
            rec = record(
                **ident,
                stop_status="not_reported",
                grant={
                    "limits": limits(iterations=UNKNOWN, cost_usd=UNKNOWN, time_s=UNKNOWN),
                    "derivation": {"adapter": adapter, "formula": PB_FORMULA},
                },
                consumption={},
                provenance={"exit_status": "unrecorded"},
            )
            out.append(rec)
            what = "no trajectory" if row["error"] == "no trajectory" else "trajectory unreadable"
            issues.append(issue(rec, what, []))
            continue
        wall = fnum(row["wall_limit"])
        lim = limits(
            iterations=mini_limit(fnum(row["step_limit"]), is_count=True),
            cost_usd=mini_limit(fnum(row["cost_limit"]), is_count=False),
            time_s=finite(wall) if wall else UNKNOWN,
        )
        calls, cost = count(row["api_calls"]), fnum(row["cost"])
        first, last = fnum(row["first_ts"]), fnum(row["last_ts"])
        elapsed = last - first if first is not None and last is not None and last >= first else None
        # First-to-last covers the run only when both ends are stamped; otherwise it is a floor.
        floor = elapsed is not None and not (
            row["first_stamped"] == "1" and row["last_stamped"] == "1"
        )
        known = row["exit"] not in ("", "unsafe")
        stops = []
        if row["exit"] in ("LimitsExceeded", "TimeExceeded"):
            dim = (
                "time_s" if row["exit"] == "TimeExceeded" else mini_stop(lim, cost, calls, elapsed)
            )
            stops = [
                {"dimension": dim, "phase": "agent", "source_event": f"exit_status {row['exit']}"}
            ]
        consumption: dict[str, Any] = {"iterations": calls, "cost_usd": cost, "elapsed_s": elapsed}
        if floor:
            consumption["lower_bound"] = ["time_s"]
        rec = record(
            **ident,
            stop_status="observed" if known else "not_reported",
            stops=stops,
            grant={"limits": lim, "derivation": {"adapter": adapter, "formula": PB_FORMULA}},
            consumption=consumption,
            provenance={
                "exit_status": row["exit"]
                if known
                else ("unreadable" if row["exit"] else "unrecorded")
            },
        )
        out.append(rec)
        if elapsed is None:
            issues.append(issue(rec, "no message timestamps", ["time_s"]))
    return out + issues


def programbench_listed(data: Path) -> dict[str, float]:
    """Each entry's leaderboard score as the registry's own per-test results give it."""
    rows = csv.DictReader(open_data(data, "programbench_runs.entries.csv"))
    return {r["entry"]: int(r["resolved"]) / PB_TASKS for r in rows if not r["problem"]}


# --- certify and summarise --------------------------------------------------------------

CASES = {
    "androidbench": androidbench,
    "toolathlon": toolathlon,
    "l1l2": l1l2,
    "programbench": programbench,
}
INPUT = {
    "androidbench": "androidbench_v1_runs.csv",
    "toolathlon": "toolathlon_runs.csv",
    "l1l2": "l1l2_fields.jsonl",
    "programbench": "programbench_runs.csv",
}


def default_cases(data: Path) -> list[str]:
    """The cases whose per-run file is in DATA."""
    return sorted(
        case
        for case, name in INPUT.items()
        if (data / name).exists() or (data / f"{name}.gz").exists()
    )


def summarise(path: Path, tolerance: float) -> dict[str, Any]:
    data = load_records(path)
    cfg = CertificationConfig(attempt="last", missing="complete_case", time_tolerance_s=tolerance)
    report = certify_runs(data, cfg)
    verdicts: Counter[str] = Counter()
    checked: Counter[str] = Counter()
    unverifiable: Counter[str] = Counter()
    violated: dict[str, list[float]] = defaultdict(list)
    labels: Counter[str] = Counter()
    by_arm: dict[str, Counter[str]] = defaultdict(Counter)
    for c in report.certificates:
        verdicts[c.verdict.value] += 1
        by_arm[c.record.arm][c.verdict.value] += 1
        over = {e.dimension for e in c.excesses}
        for _node, dim in c.checked:
            if dim not in over:
                checked[dim] += 1
        for (_node, dim), reason in c.unverifiable.items():
            unverifiable[f"{dim}: {reason}"] += 1
        for e in c.excesses:
            violated[e.dimension].append(float(e.excess))
        if c.label is not None:
            labels[c.label.value] += 1
    return {
        "records": len(report.certificates),
        "time_tolerance_s": tolerance,
        "verdicts": dict(verdicts),
        "within_limit_by_dimension": dict(checked),
        "unverifiable_by_dimension": dict(unverifiable),
        "violations_by_dimension": {
            dim: {"runs": len(v), "largest_excess": max(v), "median_excess": sorted(v)[len(v) // 2]}
            for dim, v in violated.items()
        },
        "violation_labels": dict(labels),
        "arms": len(by_arm),
        "arms_with_a_violation": {
            a: c["violated"] for a, c in sorted(by_arm.items()) if c["violated"]
        },
        "unattributable_issues": len(report.unattributable),
        "digest": report.digest,
    }


def manifest(records: Any, name: str) -> frozenset[tuple[str, str, str]]:
    """The cells each case should have; raises if the data does not have that shape."""
    arms = sorted({r.arm for r in records})
    tasks = sorted({r.task_id for r in records})
    if name == "programbench":
        if len(tasks) != PB_TASKS:
            raise ValueError(f"expected {PB_TASKS} ProgramBench tasks, found {len(tasks)}")
        repeats = ["1"]
    else:
        # Repeats are ranks within (arm, task): the cross product is right only if
        # every arm ran every task the same number of times.
        per_cell = Counter((r.arm, r.task_id) for r in records)
        sizes = set(per_cell.values())
        if len(per_cell) != len(arms) * len(tasks) or len(sizes) != 1:
            raise ValueError(f"{name}: trials per (arm, task) are not uniform: {sorted(sizes)}")
        repeats = [str(i + 1) for i in range(sizes.pop())]
    return frozenset((a, t, r) for a in arms for t in tasks for r in repeats)


def compare(path: Path, tolerance: float, name: str) -> dict[str, Any]:
    """Stop rates (C2) and the three scorings (C5) per arm, absent cells scored as failures."""
    data = load_records(path)
    arms = sorted({r.arm for r in data.records})
    cells = manifest(data.records, name)
    tasks = sorted({t for _a, t, _r in cells})
    repeats = sorted({r for _a, _t, r in cells})
    cfg = CertificationConfig(
        attempt="last", missing="as_failure", time_tolerance_s=tolerance, manifest=cells
    )
    report = compare_arms(data, cfg)
    per_arm = {}
    for arm in arms:
        c2 = report.c2[arm]
        per_arm[arm] = (
            {
                "cells": len(tasks) * len(repeats),
                "runs": c2.n_selected,
                "agent_stopped": c2.n_agent_stopped,
                "accuracy_on_stopped": c2.accuracy_on_stopped,
            }
            | {
                f"{name}_{what}": getattr(report.c5[name], what)[arm]
                for name in ("original", "applied", "standard")
                for what in ("scores", "ranks")
            }
            | {
                "rescored_under_standard": report.c5["standard"].n_rescored[arm],
                "standard_unknown": report.c5["standard"].n_unknown_standard[arm],
                "standard_missing_measurement": report.c5["standard"].n_missing_measurement[arm],
            }
        )
    return {
        "time_tolerance_s": tolerance,
        "tasks": len(tasks),
        "repeats": len(repeats),
        "per_arm": per_arm,
        "reversals_under_standard": [list(pair) for pair in report.c5["standard"].reversals],
        "reversals_under_applied": [list(pair) for pair in report.c5["applied"].reversals],
    }


COMPARED = ("programbench", "l1l2")


def main(data: Path, out: Path, cases: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    summary_path = out / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    for name in cases or default_cases(data):
        lines = CASES[name](data)
        path = out / f"{name}.jsonl"
        path.write_text("".join(json.dumps(line, sort_keys=True) + "\n" for line in lines))
        tolerances = [0.0, lines[0]["recommended_time_tolerance_s"]]
        summary[name] = [summarise(path, t) for t in dict.fromkeys(tolerances)]
        print(name, json.dumps(summary[name], indent=1))
        if name in COMPARED:
            cmp = compare(path, tolerances[-1], name)
            if name == "programbench":
                listed = programbench_listed(data)
                off = {
                    a: (v["original_scores"], listed.get(a))
                    for a, v in cmp["per_arm"].items()
                    if a not in listed or abs(v["original_scores"] - listed[a]) > 1e-9
                }
                if off:
                    raise ValueError(
                        f"scores differ from the registry's for {len(off)} entries: {off}"
                    )
                cmp["scores_equal_registry"] = True
            summary[f"{name}_comparison"] = cmp
    summary_path.write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])

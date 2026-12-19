# ruff: noqa: SIM115
# Kept as it ran when the survey's data was read; only reformatted.
"""Read the timing, limit, usage, stop and score fields of L1-L2 Bench 2.0 trials.

Usage:  python3 -I l1l2_fetch.py TRIALS.csv OUT.jsonl [WORKERS]

TRIALS.csv is data/l1l2_trials.csv (trial ids from the Hub leaderboard). Each
trial is downloaded with the official Harbor CLI into a temporary folder, which
is deleted as soon as the fields below are read. Only these are read, by name:

  result.json  task_name, trial_name, started_at, finished_at, the four phase
               spans (environment_setup, agent_setup, agent_execution,
               verifier), agent_result.{n_input_tokens, n_output_tokens,
               n_cache_tokens, cost_usd}, exception_info.exception_type,
               verifier_result.rewards.reward, config.timeout_multiplier,
               config.agent_timeout_multiplier,
               config.agent.{override_timeout_sec, max_timeout_sec}
  lock.json    timeout_multiplier, agent_timeout_multiplier,
               agent.{override_timeout_sec, max_timeout_sec}

Trial downloads also hold transcripts and settings, which are never opened.
Needs a free Harbor sign-in. Re-running skips trials already in OUT.jsonl.
"""

import csv
import glob
import json
import re
import subprocess
import sys
import tempfile
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
SPANS = ("environment_setup", "agent_setup", "agent_execution", "verifier")
lock = threading.Lock()


def d(x: object) -> dict:
    return x if isinstance(x, dict) else {}


def span(x: object) -> dict:
    return {k: d(x).get(k) for k in ("started_at", "finished_at") if isinstance(d(x).get(k), str)}


def num(x: object) -> object:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def limits(cfg: object) -> dict:
    agent = d(d(cfg).get("agent"))
    return {
        "timeout_multiplier": num(d(cfg).get("timeout_multiplier")),
        "agent_timeout_multiplier": num(d(cfg).get("agent_timeout_multiplier")),
        "override_timeout_sec": num(agent.get("override_timeout_sec")),
        "max_timeout_sec": num(agent.get("max_timeout_sec")),
    }


def read(tid: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        cmd = ["uvx", "--from", "harbor", "harbor", "hub", "trial", "download", tid]
        try:
            rc = subprocess.run(
                [*cmd, "--output-dir", tmp], capture_output=True, timeout=300
            ).returncode
        except subprocess.TimeoutExpired:
            return {"id": tid, "error": "download timed out"}
        found = glob.glob(tmp + "/*/result.json")
        if rc or len(found) != 1:
            return {"id": tid, "error": f"download rc {rc}, {len(found)} result files"}
        try:
            with open(found[0]) as fh:
                r = d(json.load(fh))
            locks = glob.glob(tmp + "/*/lock.json")
            lk = None
            if len(locks) == 1:
                with open(locks[0]) as fh:
                    lk = d(json.load(fh))
        except (OSError, ValueError) as exc:
            return {"id": tid, "error": f"unreadable trial files: {type(exc).__name__}"}
    exc = d(r.get("exception_info")).get("exception_type")
    usage = d(r.get("agent_result"))
    task = r.get("task_name")
    return {
        "id": tid,
        "task": task
        if isinstance(task, str) and all(map(SAFE.fullmatch, task.split("/")))
        else None,
        "started_at": r.get("started_at") if isinstance(r.get("started_at"), str) else None,
        "finished_at": r.get("finished_at") if isinstance(r.get("finished_at"), str) else None,
        **{name: span(r.get(name)) for name in SPANS},
        "n_input_tokens": num(usage.get("n_input_tokens")),
        "n_output_tokens": num(usage.get("n_output_tokens")),
        "n_cache_tokens": num(usage.get("n_cache_tokens")),
        "cost_usd": num(usage.get("cost_usd")),
        "exception_type": exc if isinstance(exc, str) and SAFE.fullmatch(exc) else None,
        "reward": num(d(d(r.get("verifier_result")).get("rewards")).get("reward")),
        "config": limits(r.get("config")),
        "lock": limits(lk) if lk is not None else None,
    }


def main(trials: str, out: str, workers: int) -> None:
    ids = [str(uuid.UUID(row["trial_id"])) for row in csv.DictReader(open(trials))]
    done = set()
    try:
        with open(out) as fh:
            for line in fh:
                try:  # a line cut short by an interrupted run is read again
                    done.add(json.loads(line)["id"])
                except (ValueError, KeyError, TypeError):
                    continue
    except FileNotFoundError:
        pass
    todo = [t for t in ids if t not in done]
    print(len(ids), "trials,", len(todo), "to read", flush=True)
    failed = 0
    with open(out, "a") as fh, ThreadPoolExecutor(workers) as pool:
        for n, row in enumerate(pool.map(read, todo), 1):
            if "error" in row:
                failed += 1
                print(row["id"], row["error"], flush=True)
                continue
            with lock:
                fh.write(json.dumps(row) + "\n")
                fh.flush()
            if n % 100 == 0:
                print(n, flush=True)
    print("done", flush=True)
    if failed:
        sys.exit(f"{failed} trials could not be read; run again to retry them")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3)

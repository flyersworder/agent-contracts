# ruff: noqa: E401, I001, SIM115
# Kept as it ran when the survey's data was read; only reformatted.
"""Terminal-Bench 4.1: for every leaderboard row, open N trials and note whether the
agent's own start and end are recorded. Reads only the fields l1l2_fetch.read names;
each download goes to a temporary folder that is deleted at once. Read-only on the Hub.

Run in a working folder that holds lb41.json, the output of
  harbor hub leaderboard show terminal-bench/terminal-bench/4-1-0 --json
Writes recount.jsonl there, one line per sampled trial. Needs a free Harbor sign-in."""

import importlib.util, json, os, random, re, subprocess, sys, threading, uuid
from concurrent.futures import ThreadPoolExecutor

N = int(sys.argv[1]) if len(sys.argv) > 1 else 2
spec = importlib.util.spec_from_file_location(
    "l1l2_fetch", os.path.join(os.path.dirname(os.path.abspath(__file__)), "l1l2_fetch.py")
)
fetch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fetch)
A = re.compile(r"\x1b\[[0-9;]*m")
rows = json.load(open("lb41.json"))["rows"]
out = {}
if os.path.exists("recount.jsonl"):
    for line in open("recount.jsonl"):
        r = json.loads(line)
        out[(r["row"], r["trial"])] = r
lock = threading.Lock()


def trials(row):
    p = f"trials_{row['id']}.json"
    if not os.path.exists(p):
        r = subprocess.run(
            [
                "uvx",
                "--from",
                "harbor",
                "harbor",
                "hub",
                "leaderboard",
                "row",
                "trial",
                "list",
                row["id"],
                "--json",
                "--limit",
                "1000",
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode:
            return []
        open(p, "w").write(A.sub("", r.stdout))
    ids = sorted(str(uuid.UUID(x["trial_id"])) for x in json.load(open(p))["items"])
    random.Random(20261219).shuffle(ids)
    return ids[:N]


def one(job):
    row, tid = job
    if (row["id"], tid) in out:
        return
    try:
        f = fetch.read(tid)
    except Exception as e:
        f = {"error": type(e).__name__}
    f = f if isinstance(f, dict) else {"error": "unreadable"}
    rec = {
        "row": row["id"],
        "rank": row["rank"],
        "trial": tid,
        "started_at": f.get("started_at"),
        "finished_at": f.get("finished_at"),
        "agent_execution": f.get("agent_execution"),
        "agent_setup": f.get("agent_setup"),
        "verifier": f.get("verifier"),
        "exception_type": f.get("exception_type"),
        "error": f.get("error"),
    }
    with lock:
        out[(row["id"], tid)] = rec
        open("recount.jsonl", "a").write(json.dumps(rec) + "\n")


jobs = [(row, t) for row in rows for t in trials(row)]
print(len(rows), "rows,", len(jobs), "trials", flush=True)
with ThreadPoolExecutor(3) as ex:
    list(ex.map(one, jobs))
print("done", len(out), flush=True)

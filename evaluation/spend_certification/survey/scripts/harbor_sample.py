# ruff: noqa: C408, SIM115
# Kept as it ran when the survey's data was read; only reformatted.
import json
import os
import random
import re
import subprocess
import time
import uuid

A = re.compile(r"\x1b\[[0-9;]*m")
K = re.compile(r"step|turn|iter|timeout|budget|max|limit|episode", re.I)
out = json.load(open("sample.json")) if os.path.exists("sample.json") else {}
for n in ("terminal-tasks-open", "cad-bench-v3", "l1-l2-2.0", "smdd-bench"):
    t = json.load(open("tr_" + n + ".json"))
    for rid, items in t.items():
        ids = sorted(str(uuid.UUID(x["trial_id"])) for x in items)
        random.Random(20261218).shuffle(ids)
        for tid in ids[:10]:
            if tid in out:
                continue
            r = subprocess.run(
                ["uvx", "--from", "harbor", "harbor", "hub", "trial", "show", tid, "--json"],
                capture_output=True,
                text=True,
            )
            time.sleep(0.5)
            if r.returncode:
                out[tid] = {"bench": n, "row": rid, "err": r.stderr[-120:]}
                continue
            d = json.loads(A.sub("", r.stdout))
            L = d.get("lock") or {}
            ag = L.get("agent") or {}
            kw = ag.get("kwargs") or {}
            out[tid] = dict(
                bench=n,
                row=rid,
                task=(d.get("task") or {}).get("name"),
                agent=(d.get("agent") or {}).get("name"),
                model=(d.get("model") or {}).get("name"),
                state=d.get("state"),
                started=d.get("started_at"),
                finished=d.get("finished_at"),
                error=d.get("error_type"),
                usage=d.get("usage"),
                reward=d.get("rewards"),
                mult=L.get("timeout_multiplier"),
                override=ag.get("override_timeout_sec"),
                max_timeout=ag.get("max_timeout_sec"),
                kw_keys=sorted(kw),
                kw_lim={
                    k: v
                    for k, v in kw.items()
                    if K.search(k) and isinstance(v, (int, float, str)) and len(str(v)) < 20
                },
                lock_lim={
                    k: v for k, v in L.items() if K.search(k) and isinstance(v, (int, float))
                },
                retries=len(d.get("retry_ids") or []),
            )
            json.dump(out, open("sample.json", "w"))
print("done", len(out))

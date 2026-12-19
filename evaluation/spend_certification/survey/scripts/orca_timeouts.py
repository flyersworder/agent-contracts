# ruff: noqa: C408, SIM115
# Kept as it ran when the survey's data was read; only reformatted.
import glob
import json
import os
import subprocess
import tempfile
import time
import uuid

rows = [
    x
    for x in json.load(open(glob.glob("rows_*deepseek*")[0]))
    if x["error_type"] == "AgentTimeoutError"
]
out = json.load(open("to.json")) if os.path.exists("to.json") else {}
for x in rows:
    if x["id"] in out:
        continue
    tid = str(uuid.UUID(x["id"]))  # ids come from the Hub: accept UUIDs only
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(
            [
                "uvx",
                "--from",
                "harbor",
                "harbor",
                "hub",
                "trial",
                "download",
                tid,
                "--output-dir",
                d,
            ],
            capture_output=True,
        )
        g = glob.glob(d + "/**/result.json", recursive=True)
        if g:
            r = json.load(open(g[0]))
            rep = [os.path.getsize(p) for p in glob.glob(d + "/**/report.md", recursive=True)]
            out[x["id"]] = dict(
                task=r["task_name"],
                rewards=(r.get("verifier_result") or {}).get("rewards"),
                agent=r["agent_execution"],
                exc=(r.get("exception_info") or {}).get("exception_type"),
                report=rep,
                mult=r["config"].get("timeout_multiplier"),
            )
            json.dump(out, open("to.json", "w"))
    time.sleep(0.5)
print(len(rows), len(out))

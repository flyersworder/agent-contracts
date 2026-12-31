# ruff: noqa: C408, SIM115
# Kept as it ran when the survey's data was read, reformatted. The last step, which
# writes the file certify_cases.py reads, was missing here and was added later.
#
# Needs toolx/tree.json, the dataset's file list from the Hugging Face API:
# https://huggingface.co/api/datasets/hkust-nlp/Toolathlon-Verified_Trajectories/tree/main
import csv
import json
import os
import subprocess
import tarfile

R = "hkust-nlp/Toolathlon-Verified_Trajectories"
out = json.load(open("toolx/ext.json")) if os.path.exists("toolx/ext.json") else {}
fs = [
    x["path"]
    for x in sorted(json.load(open("toolx/tree.json")), key=lambda x: x["size"])
    if x["path"].endswith(".tar.gz")
]
for f in fs:
    if f in out or os.path.basename(f) != f:
        continue  # plain file names only
    p = "toolx/" + f
    if not os.path.exists(p):
        subprocess.run(
            [
                "uvx",
                "--from",
                "huggingface_hub",
                "hf",
                "download",
                R,
                f,
                "--repo-type",
                "dataset",
                "--local-dir",
                "toolx",
            ],
            capture_output=True,
        )
    r = dict(runs=[], stats={}, status={})
    try:
        with tarfile.open(p, "r|gz") as t:
            for m in t:
                if not m.isfile() or "legacy" in m.name:
                    continue
                q = m.name.split("/")
                b = q[-1]
                try:
                    if b == "traj_log.json":
                        o = json.load(t.extractfile(m))
                        c = o.get("config") or {}
                        k = o.get("key_stats") or {}
                        r["runs"].append(
                            dict(
                                p="/".join(q[:-1]),
                                lim=c.get("max_steps_under_single_turn_mode"),
                                mt=c.get("max_turns"),
                                status=o.get("status"),
                                t0=o.get("initial_run_time"),
                                t1=o.get("completion_time"),
                                launch=c.get("launch_time"),
                                turns=k.get("total_turns"),
                                it=k.get("interaction_turns"),
                                at=k.get("assistant_turns"),
                                req=k.get("agent_llm_requests"),
                                tok=k.get("total_tokens"),
                            )
                        )
                    elif b == "eval_stats.json":
                        o = json.load(t.extractfile(m))
                        r["stats"]["/".join(q[:-1])] = {
                            a: {x: y for x, y in v.items() if isinstance(y, int)}
                            for a, v in (o.get("status_breakdown") or {}).items()
                        }
                    elif b == "status.json":
                        r["status"]["/".join(q[:-1])] = json.load(t.extractfile(m))
                except Exception as e:
                    r.setdefault("bad", []).append([m.name[:120], type(e).__name__])
    except Exception as e:
        r["error"] = str(e)[:100]
    out[f] = r
    json.dump(out, open("toolx/ext.json", "w"))
    if os.path.exists(p):
        os.remove(p)
    print(f, len(r["runs"]), r.get("error", "ok"), flush=True)

FIELDS = ("lim", "status", "t0", "t1", "req", "at", "turns")
HEAD = ("limit", "status", "start", "end", "requests", "assistant_turns", "total_turns")
with open("toolathlon_runs.csv", "w", newline="") as fh:
    writer = csv.writer(fh, lineterminator="\n")
    writer.writerow(("archive", "run", *HEAD))
    for archive in sorted(out):
        for run in out[archive]["runs"]:
            writer.writerow((archive, run["p"], *(run[k] for k in FIELDS)))

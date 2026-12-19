# ruff: noqa: C408, SIM115
# Kept as it ran when the survey's data was read; only reformatted.
import json
import os
import subprocess
import tarfile
import tempfile

A = [
    ("v1.0.0", "gpt-5.2-codex"),
    ("v1_april", "gpt-5.3-codex"),
    ("v1_april", "gpt-5.4"),
    ("v1.0.0", "claude-opus-4-6"),
    ("v1.0.0", "claude-opus-4-5"),
    ("v1.0.0", "gemini-2.5-flash"),
    ("v1.0.0", "claude-sonnet-4-6"),
    ("v1.0.0", "gemini-3-pro-preview"),
    ("v1.0.0", "gemini-3-flash-preview"),
]
out = json.load(open("count.json")) if os.path.exists("count.json") else {}
for tag, m in A:
    if m in out:
        continue
    with tempfile.TemporaryDirectory(dir="dl") as d:
        f = os.path.join(d, "a.tar.gz")
        r = subprocess.run(
            [
                "curl",
                "-sL",
                "--max-time",
                "1500",
                "-o",
                f,
                f"https://github.com/android-bench/android-bench/releases/download/{tag}/{m}.tar.gz.part_aa",
            ]
        )
        rows = []
        bad = 0
        try:
            t = tarfile.open(f, "r|gz")
            for x in t:
                if not (x.isfile() and x.name.endswith(".json") and "/trajectories/" in x.name):
                    continue
                try:
                    j = json.load(t.extractfile(x))
                except Exception:
                    bad += 1
                    continue
                i = j.get("info") or {}
                c = (i.get("config") or {}).get("agent") or {}
                s = i.get("model_stats") or {}
                e = (i.get("config") or {}).get("environment") or {}
                rows.append(
                    dict(
                        run=x.name.split("/")[1] if x.name.count("/") > 1 else "",
                        task=x.name.rsplit("/", 1)[-1][:-5],
                        step_limit=c.get("step_limit"),
                        cost_limit=c.get("cost_limit"),
                        env_timeout=e.get("timeout"),
                        api_calls=s.get("api_calls"),
                        cost=s.get("instance_cost"),
                        latency=s.get("total_latency_seconds"),
                        exit=i.get("exit_status"),
                    )
                )
        except Exception as ex:
            out[m] = {"error": str(ex)[:200], "rows": rows, "bad": bad}
            json.dump(out, open("count.json", "w"))
            continue
    out[m] = {"rows": rows, "bad": bad}
    json.dump(out, open("count.json", "w"))
    print(m, len(rows), "bad", bad, flush=True)

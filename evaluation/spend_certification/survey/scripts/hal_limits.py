# ruff: noqa: B007, E741, SIM115
# Kept as it ran when the survey's data was read; only reformatted.
import collections
import json
import re
import subprocess

E = json.load(open("ext.json"))
C = collections.defaultdict(lambda: collections.defaultdict(list))
F = {
    "HAL Gen": ["agents/hal_generalist_agent/main.py"],
    "Hal Gen": ["agents/hal_generalist_agent/main.py"],
    "HAL-Gen": ["agents/hal_generalist_agent/main.py"],
    "CORE": ["agents/core_agent/main.py"],
    "Core": ["agents/core_agent/main.py"],
    "Assist": ["agents/assistantbench_browser_agent/main.py"],
    "Scicode Tool": [
        "agents/scicode_tool_calling_agent/agent.py",
        "agents/scicode_tool_calling_agent/main.py",
    ],
    "SciCode Tool": [
        "agents/scicode_tool_calling_agent/agent.py",
        "agents/scicode_tool_calling_agent/main.py",
    ],
    "Taub": ["agents/taubench_tool_calling/tool_calling.py"],
    "TAU": ["agents/taubench_tool_calling/tool_calling.py"],
    "HF Open": ["agents/open_deep_research/main.py"],
    "SAB": ["agents/sab_example_agent/main.py"],
    "sab": ["agents/sab_example_agent/main.py"],
    "Browser-Use": ["agents/browser-use/main.py"],
    "SeeAct": ["agents/SeeAct/main.py"],
}
for x, r in E.items():
    if r.get("error") or not r.get("commit"):
        continue
    for k, v in F.items():
        if str(r["agent"]).startswith(k):
            for f in v:
                C[(f, r["commit"])][r["bench"]].append(str(r.get("date")))
for (f, c), b in sorted(C.items()):
    t = subprocess.run(
        [
            "gh",
            "api",
            f"repos/princeton-pli/hal-harness/contents/{f}?ref={c}",
            "-H",
            "Accept: application/vnd.github.raw",
        ],
        capture_output=True,
        text=True,
    )
    L = (
        [
            l.strip()[:110]
            for l in t.stdout.splitlines()
            if re.search(r"max_steps|max_num_steps|max_iter|max_turn|MAX_STEP|managed_agents", l)
            and not l.strip().startswith("#")
        ]
        if t.returncode == 0
        else ["-- " + (t.stderr or t.stdout)[:60]]
    )
    print(f.split("/")[1], c[:8], {k: (len(v), min(v), max(v)) for k, v in b.items()}, L[:10])

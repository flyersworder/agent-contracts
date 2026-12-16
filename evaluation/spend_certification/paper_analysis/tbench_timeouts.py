"""Build the benchmark's task-timeout file from its ``task.toml`` files.

    git clone --filter=blob:none --no-checkout \
        https://github.com/harbor-framework/terminal-bench-2.git DIR
    git -C DIR sparse-checkout set --no-cone '/*/task.toml'
    git -C DIR checkout 69671fbaac6d67a7ef0dfec016cc38a64ef7a77c
    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/tbench_timeouts.py \
        DIR timeouts.json

The output maps each task to ``[agent] timeout_sec`` and ``[metadata]
difficulty``, and names the commit of the checkout.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
from pathlib import Path


def read_tasks(checkout: Path) -> dict[str, dict[str, object]]:
    out: dict[str, dict[str, object]] = {}
    for path in sorted(checkout.glob("*/task.toml")):
        task = tomllib.loads(path.read_text())
        out[path.parent.name] = {
            "agent_timeout_sec": task["agent"]["timeout_sec"],
            "difficulty": task["metadata"]["difficulty"],
        }
    return out


def main(checkout: str, out: str) -> None:
    commit = subprocess.run(
        ["git", "-C", checkout, "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    tasks = read_tasks(Path(checkout))
    Path(out).write_text(json.dumps({"commit": commit, "tasks": tasks}, indent=1) + "\n")
    print(f"{len(tasks)} tasks at {commit}")


if __name__ == "__main__":
    main(*sys.argv[1:3])

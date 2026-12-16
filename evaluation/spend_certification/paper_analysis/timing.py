"""Wall-clock cost of certification per benchmark (Section 2.6).

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/timing.py \
        TBENCH_DATA TBENCH_TIMEOUTS SWEBENCH_RECORDS_JSONL DABSTEP_RESULTS

Times ingestion and certification + comparison separately, best of three, on
one core. Prints one row per benchmark.
"""

from __future__ import annotations

import json
import platform
import subprocess
import sys
import time
from pathlib import Path

from agent_contracts.certification import (
    CertificationConfig,
    certify_runs,
    compare_arms,
    load_records,
)
from evaluation.spend_certification.adapters import dabstep, harbor
from evaluation.spend_certification.paper_figures import (
    DABSTEP_CONTRAST,
    SWEBENCH_VERIFIED_TASKS,
    TBENCH_MODEL,
    _subset,
)


def best(f, n: int = 3):
    out, ts = None, []
    for _ in range(n):
        t = time.perf_counter()
        out = f()
        ts.append(time.perf_counter() - t)
    return out, min(ts)


def row(name, load, certify_config, compare_config=None) -> None:
    """Time the same calls paper_figures.py makes; configs are built from the data."""
    data, t_load = best(load)
    c_cfg = certify_config(data)
    k_cfg = (compare_config or certify_config)(data)
    comparisons = sorted({r.comparison for r in data.records})

    def run():
        certify_runs(data, c_cfg)
        for c in comparisons:  # compare_arms takes one comparison at a time
            compare_arms(_subset(data, c) if len(comparisons) > 1 else data, k_cfg)

    _, t_cert = best(run)
    n = len(data.records)
    print(
        f"{name:16s} runs={n:6d} ingest={t_load:6.2f}s certify+compare={t_cert:6.2f}s "
        f"per-run={1e3 * t_cert / n:.3f}ms"
    )


def main(tb: str, tb_timeouts: str, swe: str, dab: str) -> None:
    try:
        cpu = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True
        ).stdout.strip()
    except OSError:  # no sysctl (e.g. Linux)
        cpu = ""
    print(f"machine: {cpu or platform.processor()}, Python {platform.python_version()}")
    timeouts = json.loads(Path(tb_timeouts).read_text())
    row(
        "Terminal-Bench",
        lambda: harbor.load(Path(tb), timeouts, model=TBENCH_MODEL),
        lambda d: harbor.config(attempt="last", missing="exclude"),
    )
    row("SWE-bench", lambda: load_records(Path(swe)), swebench_config)
    _, reference, _ = DABSTEP_CONTRAST
    row(
        "DABstep",
        lambda: dabstep.load(Path(dab)),
        lambda d: CertificationConfig(attempt="last", missing="exclude"),
        lambda d: CertificationConfig(attempt="last", missing="complete_case", reference=reference),
    )


def swebench_config(data) -> CertificationConfig:
    """As paper_figures.swebench: every arm scored over all 500 tasks."""
    tasks = {r.task_id for r in data.records}
    assert len(tasks) == SWEBENCH_VERIFIED_TASKS, len(tasks)
    arms = {r.arm for r in data.records}
    repeats = {r.repeat for r in data.records}
    manifest = frozenset((a, t, rep) for a in arms for t in tasks for rep in repeats)
    return CertificationConfig(attempt="last", missing="as_failure", manifest=manifest)


if __name__ == "__main__":
    main(*sys.argv[1:5])

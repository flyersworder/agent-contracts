"""Pilot 2: does a larger tool-call limit close the DeepSeek contract-vs-manual gap?

Pilot 1 (``dabstep_pilot.py``) found that 21 of the contract arm's 26-task net
lead over ``manual_prompt`` on ``deepseek-v4-flash`` sits on the 38 tasks where
``manual_prompt`` hit the 40-call ``tool_calls_limit``. This re-runs exactly
those 38 tasks, both arms, under two grants on the same day:

* ``cap40`` -- the archived grant, unchanged (40 tool calls, 50 requests,
  ``TOKEN_BUDGET`` tokens). The same-day control: it absorbs regression to the
  mean (the tasks were selected for failing) and day-to-day provider drift.
* ``cap80`` -- 80 tool calls, with ``REQUEST_LIMIT`` and ``TOKEN_BUDGET`` raised
  so neither binds before the tool-call limit, as in the original design.

Nothing in ``agentic-data-contracts`` is modified: this driver calls its
``runner.sweep`` with a subset task file and a ``run_task`` bound to the
condition's limits. Run from the DABStep experiment directory::

    cd ../agentic-data-contracts/experiments/dabstep-contract-eval
    PYTHONPATH=. uv run python \\
        /path/to/agent-contracts/evaluation/spend_certification/pilot2_dabstep.py \\
        --cap 80 --repeat 1 --out-dir /path/to/agent-contracts/runs/spend-cert/pilot2
"""

from __future__ import annotations

import argparse
import functools
import json
from pathlib import Path

MODEL = "deepseek/deepseek-v4-flash-0731"
ARMS = ("manual_prompt", "contract")
SCORED = ("correct", "incorrect")


def capped_tasks(results: Path) -> list[str]:
    """``manual_prompt`` runs that ended at the call limit, on the 279-task complete-case set."""
    rows: dict[tuple[str, str], dict] = {}
    with results.open() as fh:
        for line in fh:
            r = json.loads(line)
            rows[(r["task_id"], r["arm"])] = r
    arms = {a for _, a in rows}
    tasks = {t for t, _ in rows}
    complete = {t for t in tasks if all(rows[(t, a)]["verdict"] in SCORED for a in arms)}
    return sorted((t for t in complete if rows[(t, "manual_prompt")]["forced_answer"]), key=int)


def main() -> None:
    p = argparse.ArgumentParser(description="DABStep pilot 2 driver")
    p.add_argument("--cap", type=int, choices=(40, 80), required=True)
    p.add_argument("--repeat", required=True, help="repeat label, e.g. 1, 2, 3 or smoke")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--limit-tasks", type=int, default=0, help="smoke: first N tasks only")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-spend", type=float, default=15.0, help="guard ledger cap, USD")
    args = p.parse_args()

    import dataclasses

    import dce.agent as agent
    from dce.benchmarks.dabstep import DABStep
    from dce.pricing import MODELS
    from dce.runner import _sweep_tasks, sweep

    # The archived pin (`baidu/fp8`) no longer serves this model on OpenRouter
    # (404, "No endpoints found", 2026-12-12). Re-pinned to another fp8
    # endpoint so quantization -- the property the original pin held constant
    # -- is unchanged. Both conditions run on this endpoint, so the cap40-vs-
    # cap80 contrast is same-provider; only comparisons to the ARCHIVE cross it.
    # Prices from OpenRouter's endpoints API, USD per 1M tokens.
    MODELS[MODEL] = dataclasses.replace(
        MODELS[MODEL],
        provider_tag="deepinfra/fp8",
        price_in=0.060,
        price_out=0.180,
        price_cached=0.015,
    )

    task_ids = capped_tasks(Path("results/dsflash-full.jsonl"))
    if len(task_ids) != 38:
        raise SystemExit(f"expected the 38 capped tasks, found {len(task_ids)}")
    if args.limit_tasks:
        task_ids = task_ids[: args.limit_tasks]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    wanted = set(task_ids)
    records = [r for r in json.loads(Path("data/tasks.json").read_text()) if r["task_id"] in wanted]
    subset = args.out_dir / f"tasks-{len(records)}.json"
    subset.write_text(json.dumps(records))

    if args.cap == 80:
        # Scale the two guards the original design sized to never bind before
        # the tool-call limit: REQUEST_BUDGET = calls + 5 feeds TOKEN_BUDGET.
        scale = (80 + 5) / (agent.MAX_TOOL_CALLS + 5)
        agent.REQUEST_LIMIT = 90
        agent.TOKEN_BUDGET = int(agent.TOKEN_BUDGET * scale)
    run = functools.partial(agent.run_task, max_tool_calls=args.cap)

    benchmark = DABStep.from_files(
        db=Path("data/dabstep.duckdb"),
        golds_path=Path("data/golds.json"),
        tasks_path=subset,
    )
    tasks = _sweep_tasks(benchmark, ARMS, 0)
    stem = f"cap{args.cap}-r{args.repeat}"
    print(
        f"{stem}: {len(tasks)} tasks x {ARMS}, tool_calls_limit={args.cap}, "
        f"request_limit={agent.REQUEST_LIMIT}, token_budget={agent.TOKEN_BUDGET:,}"
    )
    result = sweep(
        tasks,
        ARMS,
        (MODEL,),
        benchmark,
        out=args.out_dir / f"{stem}.jsonl",
        max_spend=args.max_spend,
        run_task_fn=run,
        trace_dir=args.out_dir / "traces" / stem,
        workers=args.workers,
        retry_pass=True,
    )
    print(f"{stem}: spent ${result.real_spent:.2f} (guard ledger ${result.spent:.2f})")


if __name__ == "__main__":
    main()

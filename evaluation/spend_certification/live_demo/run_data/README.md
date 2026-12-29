# Records of the 50-task trial

Two arms on the same 50 SWE-bench Verified tasks, one run each, on 19 December
2026: `stock` is mini-SWE-agent unchanged, and `bounded` is the agent in
`../bounded_agent.py`, which makes a model call only if its worst case still
fits the budget. Both used GLM 5.3 Flash through OpenRouter, with a limit of
$0.0045 per run chosen so tight that most runs reach it.

| | stock | bounded |
|---|---|---|
| Runs over the limit | 35 of 50 | 0 of 50 |
| Certified | 15 | 50 |
| Tasks solved | 15 (11 within the limit) | 7 |

## Files

- `records.jsonl`: one spend-certification record per run.
- `trajectories.tar.xz`: the agents' 100 trajectories, the settings and the
  reports of the SWE-bench harness, under `run/`.
- `settings.json`: model, prices, limits and tasks.
- `grading.json`: the solved tasks per arm.
- `analysis.json`: the output of the command below.

## Recompute

```bash
tar -xJf evaluation/spend_certification/live_demo/run_data/trajectories.tar.xz -C /tmp
uv run python -m evaluation.spend_certification.live_demo.analyze /tmp/run 0 0.378552558
```

The last number is what the provider billed for all 100 runs, in dollars. The
account's balance itself is left out. The trajectories quote source code and git
history of the tasks' public repositories.

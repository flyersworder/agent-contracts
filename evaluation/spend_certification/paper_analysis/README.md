# Spend-certification paper analyses

Scripts behind the figures, tables and robustness numbers in the spend-certification
paper. Each reads the public Terminal-Bench 2.0 leaderboard records (`TBENCH_DATA`) and
the benchmark's task timeouts (`TBENCH_TIMEOUTS`), the same inputs as
`tests/evaluation/test_spend_cert_harbor.py`. Run from the repository root:

```bash
PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/<script>.py \
    "$TBENCH_DATA" "$TBENCH_TIMEOUTS" [OUT]
```

| Script | Produces |
|---|---|
| `tbench_elapsed.py` | elapsed-time figure (agent time / standard limit, per trial); third argument is the output PDF |
| `worked_example.py` | the worked certificate for one violated trial; third argument is the output `.tex` |
| `sensitivity.py` | verdicts and re-scored ranks at tolerance 0/30/60/120 s, and with timezone-less timestamps read as one zone |
| `seeded.py` | seeded-fault validation: single-run faults on 100 clean trials, and the fan-in graph case |
| `independent.py` | a standard-library reimplementation of the Terminal-Bench verdicts from the raw `result.json` files, compared with the library |
| `bootstrap.py` | task-bootstrap 95% intervals for scores, ranks and the top entry's re-scored drop |
| `timing.py` | wall-clock cost of ingestion, certification and comparison (also takes the SWE-bench records and DABstep results) |

The headline figures for all four case studies come from `../paper_figures.py`.

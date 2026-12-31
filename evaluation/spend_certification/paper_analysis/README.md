# Spend-certification paper analyses

Scripts behind the figures, tables and robustness numbers in the spend-certification
paper. Run everything from the repository root, after `uv sync --all-extras`.

## Inputs

| Input | Public | How to get it |
|---|---|---|
| Terminal-Bench 2.0 trials | yes | clone below |
| Terminal-Bench task timeouts | yes | `tbench_timeouts.py`, below |
| SWE-bench Verified bash-only runs | yes | `swebench_fetch`, below |
| DABstep results | yes | [`agentic-data-contracts`](https://github.com/flyersworder/agentic-data-contracts), `experiments/dabstep-contract-eval/` (the adapter reads `results/` and the `traces/` beside it) |
| Multi-agent (chamber) token records | yes | [`multi_agent_runs/`](../multi_agent_runs/README.md), which recomputes the verdicts; the full archives are not public |

**Terminal-Bench trials.** The leaderboard is a Hugging Face dataset. This takes only the
result, config and metadata files (about 66,000 files, 313 MB) at the revision we used:

```bash
git clone --filter=blob:none --no-checkout \
    https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard tbench
git -C tbench sparse-checkout set --no-cone \
    'submissions/terminal-bench/2.0/**/result.json' \
    'submissions/terminal-bench/2.0/**/config.json' \
    'submissions/terminal-bench/2.0/*/metadata.yaml'
git -C tbench checkout 572b2614be2c0cb2527e14f5b1e4026f1072e6c1
export TBENCH_DATA=tbench/submissions/terminal-bench/2.0
```

The files are other people's published run logs. Our scripts read only the named timing,
limit, score, usage and stop fields, and print nothing else from them.

**Task timeouts.** These come from each task's `task.toml` at the benchmark commit; the
clone command is in the docstring of `tbench_timeouts.py`:

```bash
PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/tbench_timeouts.py \
    terminal-bench-2 timeouts.json
export TBENCH_TIMEOUTS=timeouts.json
```

**SWE-bench.** The first command reads the limits and exit status in the trajectories of all
20,441 runs of the 41 entries with per-run results, and resumes if interrupted. It takes about
12 minutes. SWE-bench moved the trajectories from an S3 bucket to GitHub on 29 December 2026;
the 13,441 runs read from the bucket before then give the same limits and exit statuses. The second writes the
generic [record format](../../../docs/spend-certification-record-format.md):

```bash
uv run python -m evaluation.spend_certification.swebench_fetch swebench
uv run python -m evaluation.spend_certification.swebench_records swebench swebench.jsonl
```

## Headline figures

```bash
PYTHONPATH=. uv run python -m evaluation.spend_certification.paper_figures \
    --tbench-data "$TBENCH_DATA" --tbench-timeouts "$TBENCH_TIMEOUTS" \
    --swebench-records swebench.jsonl \
    --dabstep-results agentic-data-contracts/experiments/dabstep-contract-eval/results
```

Each section runs only when its input is given.

## Analyses

```bash
PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/<script>.py \
    "$TBENCH_DATA" "$TBENCH_TIMEOUTS" [OUT]
```

| Script | Submissions | Produces |
|---|---|---|
| `tbench_all.py` | all 75 | verdicts per submission, non-standard grants, the derived limit checked against the one Harbor states, violations by tolerance and when trials without a timezone count as unverifiable; third argument is the violations CSV |
| `independent.py` | all 75 | a standard-library reimplementation of the verdicts, compared with the library |
| `sensitivity.py` | ranking set | verdicts and re-scored ranks at tolerance 0/30/60/120 s, and when trials without a timezone count as unverifiable; how often a stopped trial was still solved, and the top entry's score at that rate |
| `bootstrap.py` | ranking set | task-bootstrap 95% intervals for scores, ranks and the top entry's re-scored drop |
| `seeded.py` | ranking set | seeded-fault validation: single-run faults on 100 clean trials, and the fan-in graph case |
| `tbench_elapsed.py` | ranking set | elapsed-time figure (agent time / standard limit); third argument is the output PDF |
| `worked_example.py` | ranking set | the worked certificate for one violated trial; third argument is the output `.tex` |

The ranking set is the 14 submissions whose only model is Claude Opus 4.6. A trial that
ran but has no score counts as a failure, as in Harbor's own summaries.

Two scripts take other arguments: `timing.py` (wall-clock cost; also takes the SWE-bench
records and the DABstep results) and `swebench_reports.py` (takes the SWE-bench download;
compares an entry's published outcomes with its evaluation reports).

## Violations on Terminal-Bench

[`tbench_violations.csv`](tbench_violations.csv) lists the 104 trials, of 32,803, whose agent
time exceeded the limit by more than the 60 s tolerance. "Violated" means that the time
exceeded the grant as derived by the Harbor adapter. It does not establish a cause: 75 of
the 104 were stopped by the harness, only late, and nothing here shows that a submitter
changed a limit or intended to exceed it.

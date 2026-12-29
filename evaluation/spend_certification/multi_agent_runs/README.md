# Records of the multi-agent runs

Token use of the 460 multi-agent runs audited in the spend-certification paper, and of
120 more that the paper mentions but does not count. In each run, two scout agents choose
experiments on a physical testbed and pass part of their token budget to an aggregator.

`runs.csv` has one row per run:

| Column | Meaning |
|---|---|
| `chamber` | testbed: `wt` wind tunnel, `lt` light tunnel |
| `agent_name` | team type, as named in `evaluation/chamber_pipeline` |
| `budget_k` | experiments the team had to buy |
| `seed` | repeat |
| `model_id` | model, as named by OpenRouter |
| `scout_a_tokens`, `scout_b_tokens`, `aggregator_tokens` | tokens each agent used |
| `audited` | `True` for the 460 runs of the paper; `False` for the 120 light-tunnel runs at budgets of 6 and 45 |

To recompute the verdicts from the repository root, after `uv sync --all-extras`:

```bash
PYTHONPATH=. uv run python -m evaluation.spend_certification.multi_agent_runs.check
```

For the audited runs this gives 108 violated and 352 unverifiable. All 108 are aggregators
that used more tokens than the scouts had allocated to them, by a median of 68% and at most
262%. None of the 108 exceeded the grant of the run as a whole; the highest used 53% of it.
The 120 others are all unverifiable. The allocations are not in the file: the check rebuilds them with the code
that set them, using the settings in force when the runs were made.

The file leaves out what the audit does not use, such as scores and the experiments bought.
The harness did not record how many tool calls each scout made, which is why no run can be
certified.

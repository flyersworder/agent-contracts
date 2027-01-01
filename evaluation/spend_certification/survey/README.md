# Survey: can published agent benchmark results be checked against their budgets?

The material behind the survey: the protocol, the candidate list, both rating
passes, the results log, the per-run data that was extracted, and the scripts
that read and certify it. The files are published as they were written during
the survey; the changes made for publication are listed below.

## What is here

| Path | What it is |
|---|---|
| `protocol.md` | The questions, the inclusion rule, the outcomes and the change log. Written before the records were opened; later changes are dated. |
| `candidates.md`, `build_candidates.py` | The 109 candidate benchmarks, the releases they were taken from, and the shuffled order used for the pilot and the random sample. |
| `pilot.md` | The five-benchmark pilot and the protocol changes it led to. |
| `answers/` | The raw answers of both passes (`a_*` first pass, `b_*` second pass), one file per group of benchmarks. Both passes were done by AI assistants working from the same protocol without seeing each other's answers. |
| `results.md` | The results log: outcomes, where the passes disagreed and how each case was settled, what was recounted from the data, the later re-checks, and the slips made on the way. |
| `run_data/` | Per-run fields extracted from benchmark records: limit, usage, time, stop and score. No transcripts. |
| `scripts/` | The scripts that read the records, `certify_cases.py`, which certifies four benchmarks through the generic record format, and `agreement.py`, which counts how often the two passes agreed on each question. |

## Reproducing the verdicts

```bash
uv run python -m evaluation.spend_certification.survey.scripts.certify_cases \
    evaluation/spend_certification/survey/run_data OUT
```

This certifies Android Bench 1.0, ProgramBench and L1-L2 Bench 2.0 from the
files in `run_data/` and writes `OUT/summary.json`.
`run_data/certification_summary.json` is that file as committed, and
`tests/evaluation/test_survey_certify_cases.py` checks that the script still
writes it.

`run_data/tb41_recount.jsonl` is the Terminal-Bench 4.1 recount of 19 December
2026: two trials from each of the 73 leaderboard entries, written by
`scripts/tb41_recount.py`. Sixteen entries have a sampled trial with the
agent's own start and end, 22 have none, and for 35 the trial files could not
be downloaded; `tests/evaluation/test_survey_tb41_recount.py` checks the split.

## Changes made for publication

- **Harbor identifiers are replaced.** Trial and leaderboard-entry identifiers
  in `run_data/l1l2_trials.csv`, `run_data/l1l2_fields.jsonl.gz` and
  `run_data/harbor_sample.csv` are replaced by placeholders (`t00001`, `e001`) that
  keep their order, those in `run_data/tb41_recount.jsonl` by `r01` and `s001`, and job identifiers quoted in two answer files read
  `<harbor id>`. A trial's files can hold credentials, so this folder does not
  point to them. The verdicts are unchanged; the record digest of the L1-L2
  case differs from the one computed on the original identifiers.
- **Toolathlon is published as totals.** Its run records are a gated dataset
  whose terms do not allow redistributing them, so `run_data/toolathlon_archives.csv`
  gives counts per archive. `scripts/toolathlon_read.py` writes the per-run
  file (`toolathlon_runs.csv`, in the folder it is run from) that `certify_cases.py` needs for the Toolathlon case; its summary in
  `run_data/certification_summary.json` was computed from that file.
- **One local file path** in an answer file reads `<repository>/`.
- **The data folder is named `run_data/` here.** The documents were written
  with `data/` and still say so.
- **`results.md` ends before its notes on the paper's text**, which are not
  part of the survey.
- **Three large files are gzipped**; the scripts read either form.
- **The scripts were reformatted** by the repository's formatter. The short
  ones that read records are otherwise kept as they ran, except that the last
  step of `toolathlon_read.py` was missing until 31 December 2026.
  `hal_budget.py` was rewritten for publication; rerun on the seven entries in
  `run_data/hal_budget_cutoff.csv`, it gives the same figures as the original.

## Limits

- The survey is a snapshot taken on 17 to 19 December 2026. Benchmarks change:
  ProgramBench, the one rated checkable, has since added entries without public runs.
- `run_data/hal_entries.csv`, `hal_budgets.csv` and `hal_budget_cutoff.csv` hold
  settings, counts and costs computed from HAL's published records, which HAL
  encrypts to keep them out of training data. The records themselves are not here.
- The scripts that read Harbor Hub, Hugging Face and HAL need the access those
  sources require (a free Harbor account, accepted dataset terms). They read
  only the fields named in their docstrings.
- Pages of sites that bar automated clients were opened in a browser, and no
  files from them are kept.

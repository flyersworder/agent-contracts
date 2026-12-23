# Pre-registration: does an agent that analyses its data choose better experiments?

Drafted 2026-12-22, before any registered cell ran. Pilot cells (seeds 188 to
198) were used to set the cost, the program limit, the reply format and the
task wording. Their F1 was not read and they are not part of the sample.

## Question

Every LLM arm so far picks from experiment names, at most with a summary of the
data. `data_analyst` holds the full table of every experiment it has bought and
may run Python on them before each purchase. Does that beat the same model
without the data, and the coverage rule? Does the answer depend on the model?

## Arms

LT `standard`, k=30, n=30 per cell, all calls at `low`, VPS, one sweep per
model with its arms interleaved, both started together, six workers in total,
cell timeout 4 h, stopped if the total cost passes $25, output `runs/data-analyst-lt-<model>.parquet`, seeds 300 to 329.

| Arm | `deepseek-v4-flash-0731` | `deepseek-v4.1-flash-1214` |
|---|---|---|
| `llm_pc` (loop) | new | new |
| `adaptive_feedback` | seeds 200 to 229, run earlier on 22 Dec | new |
| `data_analyst` | new | new |

The coverage rule uses no model; its 30 archived lists serve both.

The analyst gets the loop's own task description, the menu, its tables and its
own notes (up to 16,000 characters shown). It is not told which estimator judges
it. At most 8 programs per purchase, 60 s and 600 MB each, no network, plus one
more to save notes whose output it does not see. Its code cannot reach the
chamber package, which holds the true graph.

An unusable reply, or a pick that is not on the menu, is asked again, at most
twice per purchase; after that the shared loop buys a random experiment, as in
every LLM arm. The other arms get no second ask. The loop had no such pick in
its 30 runs of 22 Dec; coverage feedback had about 3%, so P4 is read with that
in mind.

**Equal in experiments, not in compute.** Tokens, cost and programs per
purchase are reported beside every score.

## Scoring

GES and PC + manipulable exogeneity, 300 and 1500 rows, 9 seeds, clustered by
design, 95% Welch intervals, directed F1. One machine per estimator. 1500 rows
is primary.

**Primary, V4.1 only.** Analyst − loop at 1500 rows, under each estimator:

- **Data access helps:** wholly above 0 under both.
- **Depends on the estimator:** wholly above 0 under exactly one.
- **No gain shown:** above 0 under neither. Report the intervals.

**Against the rule.** The same three readings for analyst − rule.

**Model.** (Analyst − loop on V4.1) − (analyst − loop on V4), per estimator,
with an interval from the four arms' variances.

## Predictions

- **P1.** The primary does not read "data access helps".
- **P2.** The analyst does not beat the rule under both estimators.
- **P3.** The V4.1 analyst scores at least as high as the V4 analyst under both
  estimators (point estimates).
- **P4.** Under GES the analyst is above `adaptive_feedback` on V4.1: with the
  data in hand it is not steered away from the strong light experiments.

## Checks

- Fallback picks, reminders, programs per purchase and share of purchases at
  the limit, per arm and model. The primary is repeated on lists without a
  fallback pick (not decisive).
- Purchases made without running a program first, per model, and how they are
  spread over the run (descriptive). The arm gives access to the data; it does
  not force an analysis. In the two V4.1 rehearsal runs it was 28 of 60.
- Every trace is searched for network, system-file and chamber-package access.
  A cell that read the true graph is excluded and reported.
- How many analyst runs use PC or GES in their own programs, and whether those
  runs score differently (exploratory).

## What the pilots changed

Found by auditing traces, without reading F1: three programs per purchase bound
V4.1 (raised to 8); only the first of several programs in a reply was run;
`notes.md` could not be updated after the first save; notes were cut at 4,000
characters; the goal was worded more explicitly than the loop's; picks already
bought were replaced at random without a second ask.

On 23 Dec, before launch, the arm was also walked through by hand for seven
purchases, with typed replies in place of a model's. Nothing was scored and
nothing in the arm was changed.

## Limits

One chamber, one budget, two models of one family, low reasoning effort. A null
result would not show that a stronger analyst could not gain from the data.

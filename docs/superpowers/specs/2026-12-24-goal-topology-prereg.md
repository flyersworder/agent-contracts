# Pre-registration: with the goal stated, does a second agent help?

Registered 2026-12-24, before launch. The arms have been piloted; no registered
cell has run and no pilot score has been read.

## Question

One paragraph on how purchases are scored lifted the single loop by about 0.05
F1 on V4.1 Flash (`2026-12-23-scoring-goal-prereg.md`). Every topology contrast
so far was measured without it. With the goal stated:

1. Does a team that divides different strengths beat either agent alone?
2. Does the paper's team beat the loop?
3. Is the lift due to the goal, or to a longer prompt?

## The two teams

**Planner + analyst** (`planner_analyst_goal`). One budget, nothing split. Before
each purchase the analyst studies the bought tables with Python (up to 8
programs, its own notes) and writes a report of at most 2,000 characters. The
planner sees the experiment names, every purchase and the report, and buys. It
never sees the data. With each purchase it sends the analyst a message of at most
600 characters: why it chose, and what it wants checked next. Both are told the
scoring.

The first pilot was one-way, with no message back. It was changed before any
score was read, so that a tie cannot be put down to agents that could not talk.
If the team wins, this design does not separate the dialogue from the split of
roles.

Chosen after seeing that the told loop covered 28.8 of 29 variables without data
and the told analyst 22.5 with it. That is a hypothesis from those results, and
the paper will say so. The test uses fresh seeds.

**The paper's team** (`team`, `team_goal`). Two agents, half the budget each.
Each lists its claims, sees the other's, revises once; contested entries go to
agent A and unclaimed ones are split at random. Then each buys from its own pool
without seeing the other's purchases. The told version gets the paragraph in
both negotiation rounds and every selection. The negotiation prompt already asks
for "a joint plan that covers as much as possible", which the loop is never
told. That favours the team.

## Arms

Light tunnel, k=30, n=30 per arm, every call at `low`, fresh seeds, arms
interleaved within a model, both models started together.

| Model | Arms |
|---|---|
| V4.1 Flash 1214 | `llm_pc`, `llm_pc_neutral`, `llm_pc_goal`, `data_analyst_goal`, `team`, `team_goal`, `planner_analyst_goal` |
| V4 Flash 0731 (bridge to the paper) | `llm_pc`, `llm_pc_goal`, `team`, `team_goal` |

330 runs, seeds 400 to 429. `llm_pc_neutral` gets a true paragraph of the same
length that says nothing about pooling, a graph or a score (`NEUTRAL_NOTE`).

Left out: the variable-split team, and the wind tunnel. The wind tunnel is a
second step for whichever contrasts matter here.

## Scoring

GES (Mac), PC + manipulable exogeneity and plain PC (VPS), 300 and 1500 rows, 9
seeds, clustered by design, 95% Welch intervals, directed F1. 1500 rows is
primary. Plain PC is descriptive, for the paper's tables.

**Primary, V4.1.** `planner_analyst_goal` minus `llm_pc_goal`, and minus
`data_analyst_goal`, each under GES and PC + exogeneity. Four intervals:

- **Dividing the work helps:** all four wholly above 0.
- **Partly:** above both single agents under exactly one estimator.
- **No gain shown:** anything else. Report the intervals.

All four must hold, so no correction for multiplicity is needed.

**Second test, both models.** `team_goal` − `llm_pc_goal`: *the team gains*
(above 0 under both estimators), *loses* (below 0 under both), *depends on the
estimator* (above 0 under exactly one), otherwise *no gain shown*.

**Is it the goal? V4.1.** `llm_pc_goal` − `llm_pc_neutral`: "the goal matters"
needs both intervals above 0. `llm_pc_neutral` − `llm_pc` is reported beside it.

**Also reported:** goal effect on the loop and the team, per model; each told arm
− coverage rule; variables covered; tokens and cost per arm.

## Predictions

- **P1.** The primary does not read "dividing the work helps".
- **P2.** `planner_analyst_goal` covers more variables than `data_analyst_goal`
  (interval above 0).
- **P3.** `team_goal` − `llm_pc_goal` does not read "the team gains" on either
  model.
- **P4.** `team_goal` covers fewer variables than `llm_pc_goal` on V4.1
  (interval below 0).
- **P5.** The goal matters.
- **P6.** The goal lifts the V4 loop under both estimators (point estimates), by
  less than the V4.1 loop.

## Checks before any score is read

As in the sweeps of 23 December, on both arms that run code: every purchase
traced to a reply, a search for network, system-file and chamber-package access,
fallbacks, programs per purchase, missing or cut reports and messages, how often
the report names the experiment bought, providers per arm.

## Harness changes since the sweeps of 23 December

A code review found that an answer put in a plain code fence was run as a
program (4 of 14,961 earlier replies), and that an invalid pick containing a menu
name was not asked again (never happened). Both are fixed, for every arm that
runs code. Coverage intervals are clustered by design here; recomputed that way,
the coverage results of the scoring-goal sweep keep their sign and stay clear
of 0.

A second review, after the pilots, fixed two more ways to misread a reply: a
comment line starting `REPORT:` inside a program ended the analysis, and a pick
and message on one line could buy an experiment the message only mentioned.
Neither occurs in the 16,203 replies recorded so far.

## Known limits

- The told loop bought one identical set in 20 of 30 runs, so its effective n
  was 11 and contrasts with it detect only about 0.03 to 0.06. Distinct designs
  are reported beside every contrast. No tie is called an equivalence.
- An invalid pick is asked again, up to twice, for the analyst and for the
  planner of the new team. The loop and the paper's team get a random experiment
  instead, as in every earlier sweep.
- Equal in experiments, not in compute. The single analyst may buy without a new
  analysis and did so in 62% of its later purchases; the team's analyst is asked
  for a report every time. In the pilot the team ran almost three times as many
  programs (175 against 62 per run) at almost three times the cost. A win could
  therefore come from more analysis rather than from a second agent.
- The told analyst and the team's analyst may run PC or GES themselves (14 of 30
  runs and 2 of 3 pilot runs did). None is told which estimator judges it.
- One chamber, one budget, two models of one family, low effort, one wording.

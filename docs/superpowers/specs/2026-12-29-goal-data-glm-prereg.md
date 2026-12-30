# Pre-registration: do the goal and data effects hold on a second model?

Registered 2026-12-30, before any registered cell ran. The pilot ran on 29 December; no score of it
was read.

## Question

On DeepSeek V4.1 Flash, two kinds of help raised scores, each clearly on one testbed only:

| 1500 rows | GES | PC + exo |
|---|---|---|
| light tunnel (LT), told loop − neutral paragraph | +0.071 [+0.042, +0.099] | +0.029 [+0.017, +0.042] |
| wind tunnel (WT), told loop − neutral paragraph | +0.008 [−0.004, +0.021] | −0.014 [−0.030, +0.003] |
| LT, told analyst − told loop | −0.053 [−0.087, −0.018] | +0.019 [+0.007, +0.031] |
| WT, told analyst − told loop | +0.014 [+0.002, +0.026] | +0.079 [+0.054, +0.105] |

Both rest on one vendor. On GLM-5.3 Flash:

1. **Goal, LT:** does stating how purchases are scored lift the loop?
2. **Data, WT:** does analysing the purchases with code lift the told loop?

## Arms

GLM-5.3 Flash; k=30 on LT and k=21 on WT; the arms of a testbed interleaved by seed from 700.

| Arm | What it is | LT | WT |
|---|---|---|---|
| `llm_pc` | the loop | 60 | 80 |
| `llm_pc_neutral` | the loop with the neutral paragraph | 60 | 80 |
| `llm_pc_goal` | the loop, told the scoring | 60 | 80 |
| `data_analyst_goal` | the loop that runs Python on its purchases, told | 60 | 80 |

560 runs. Prompts, tools and budgets are those of the V4.1 sweeps
(`2026-12-24-goal-topology-prereg.md`, `2026-12-28-goal-wind-tunnel-prereg.md`), unchanged. No
team arm: the team result already covers GLM, without the goal.

**One change: the loop asks again.** When a loop's reply names no experiment on the menu, the
harness picks one at random; the analyst is asked again first, up to twice. On V4.1 this hardly
mattered. In GLM's earlier sweeps, 15 of 50 LT runs and 17 of 50 WT runs had a random pick, so
question 2 would partly compare the two harnesses. Here the loops are asked again too, up to twice
(`--selection-reminders 2`), with a random pick only after that. The option is off by default and
was off in every earlier sweep.

**Providers.** BaseTen, Mistral, Z.AI and Near AI, in that order, all fp8. Ten fp8 providers were
probed on this pipeline's prompts on 29 December, and all 120 replies were valid.

*Amended 30 December, before any registered run finished.* The sweep was registered and launched
with the four cheapest: Ornn, KT, StreamLake and BaseTen. Ornn had dropped the model overnight and KT
took 7 to 40 s per reply. The sweep was stopped after six minutes with no finished run and no score,
and relaunched from the first seed with the providers above, which had answered 48 of 48 probes. The
pilot ran on Ornn and KT.

## Effort

**Every arm runs at `low`,** the setting of all V4.1 sweeps and of the paper's earlier GLM
comparison. The models are compared at the same setting, not at the same amount of thinking. Median
output tokens per purchase, GLM from the pilot (3 runs per arm):

| | LT, GLM | LT, V4.1 | WT, GLM | WT, V4.1 |
|---|---|---|---|---|
| loop | 32 | 1,939 | 19 | 1,619 |
| neutral paragraph | 54 | 2,820 | 35 | 2,866 |
| told loop | 69 | 1,604 | 39 | 2,334 |
| told analyst | 646 | 5,780 | 623 | 3,086 |

So on GLM the analyst also writes far more than the loop, relative to V4.1. A gain for question 2 may
come from the data or from the extra reasoning around it, and the paper says so.

**What this sweep leaves out, and why it is written here.** GLM's recorded LT loop lists (k=30, 50
runs each), re-scored on 29 December against the archived rule, 1500 rows:

| Loop − rule | GES | PC + exo | variables covered, of 30 |
|---|---|---|---|
| `low` | −0.032 [−0.053, −0.011] | −0.013 [−0.023, −0.002] | 25.2 |
| `high` | +0.015 [−0.001, +0.032] | +0.014 [+0.005, +0.023] | 28.6 |

At `high`, GLM's plain loop may beat the rule. That was found after the fact and is not tested here.
Until it is, the paper limits "no agent reliably beats the rule" to `low` effort and reports the
`high` figures beside it.

## Scoring

GES (Mac), PC + exogeneity and plain PC (VPS), 300 and 1500 rows, 9 seeds, clustered by design, 95%
Welch intervals, directed F1. 1500 rows, rows drawn uniformly, is primary; plain PC is descriptive.
The rule is the archived lists at each budget (LT 30 lists, WT 50 lists in 27 sets), scored on the
same machine as each arm. WT is also scored with equal rows per experiment at 1500 rows, and both
readings are always reported together. The code is `goal_data_glm_analysis.py`; on V4.1's files it
returns the figures above.

**Two primaries,** each read separately:

| | Contrast | Where |
|---|---|---|
| G | `llm_pc_goal` − `llm_pc_neutral` | LT |
| D | `data_analyst_goal` − `llm_pc_goal` | WT |

- **Holds:** above 0 under both estimators.
- **Depends on the estimator:** above 0 under exactly one.
- **Reverses:** below 0 under both.
- **Not shown:** anything else. Report the intervals.

**What the paper may say.** "Helps on both models" needs *holds* for that contrast. Any other reading
is "on one of two models". If D reads differently with equal rows, the paper reports both and does
not claim that it holds; on V4.1, D was unclear under GES with equal rows. Sizes are not compared
between models, because the runs are from different days.

**Each arm − rule** is reported for both testbeds. An arm is above the rule only with every deciding
interval above 0: both estimators, and on WT also with equal rows. One such reading among eight could
be chance, so it would be repeated on another day before the paper says it.

**Also reported.** The goal contrast on WT and the data contrast on LT; neutral − loop; variables
covered; distinct sets; programs per purchase and share of purchases without any; random picks and
reminders; providers; tokens and cost.

## Number of runs

Power to find the interval above 0. G uses the spread of GLM's own earlier loop lists; D uses V4.1's
spread and rate of repeated lists, which may differ on GLM.

| | GES | PC + exo |
|---|---|---|
| G, 60 runs per arm: effect 0.03 / 0.05 | 0.78 / 0.99 | 1.00 / 1.00 |
| D, 80 runs per arm: effect 0.015 / 0.03 | 0.88 / 1.00 | 0.32 / 0.84 |

## Predictions

- **P1.** G holds: at `low` the loop trails the rule, so there is room.
- **P2.** D does not hold. GLM may write too little at `low` to use the data well.
- **P3.** No arm beats the rule, on either testbed.
- **P4.** The goal raises the number of variables covered on LT (interval above 0).

## Checks before any score is read

Every run ok with the full number of distinct purchases; analyst purchases traced to replies; a
search of its programs for network, system-file and chamber-package access; random picks, reminders
and providers per arm. Both primaries are repeated without runs that had a random pick. If the two
arms of a primary differ by more than 10 points in the share of runs with a random pick, that
comparison is read as confounded and reported so.

## Pilot

24 runs on 29 December: every arm on both testbeds, seeds 890 to 892, $0.07.

- **All runs ok,** with the full number of distinct purchases and no random pick. The loop was asked
  again 4 times, in 3 of 18 runs, all on LT.
- **GLM does the analyst's job.** It ran 142 programs in 153 purchases; 18 failed, and it went on. It
  used the outputs in its picks and kept notes. After the first purchase it bought 65% (LT 67%, WT
  62%) without running a program, against 62% on LT and 62% on WT in V4.1's sweeps.
- **No forbidden access,** and no program ran a causal-discovery method itself.
- **No reply was cut:** no whole run wrote as many tokens as one reply may.

## Cost and time

From the pilot, per arm: $0.001 to $0.012 per run on LT, $0.0004 to $0.006 on WT. In all, about
**$1.70** and **3 to 5 hours** with eight runs at a time; the amended providers cost about twice as
much, so about **$3.30**. Hard stop at $5, raised to $8 on 30 December after 58 runs, no score read:
the neutral arm wrote more than in the pilot, which put the estimate at $4.30. Scoring costs nothing.

## Known limits

- Two models, one budget per testbed, one wording of the goal.
- A null may mean that GLM barely thinks at `low`, not that the help is useless.
- The goal and data were chosen for a second test because they showed on V4.1; the contrasts that did
  not show there have no power claim here.
- V4.1 does not run again beside GLM, so nothing here compares the two models directly.
- V4.1's loops were not asked again; with 3 random picks in 240 runs, this cannot explain its result.

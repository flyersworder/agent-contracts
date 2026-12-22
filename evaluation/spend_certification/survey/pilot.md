# Pilot, 2026-12-17

Protocol version 2. Walk: Finance Agent, Workspace-Bench, ORCA-bench, (CathedralBench excluded), GDPx, Vals Code Migration. CathedralBench has no results published by its authors that we could find, only xAI's own scores and copies of them. Both passes were done by AI assistants; the second did not see the first. Timing, limit, usage, stop and score fields only were read.

## Answers after both passes

| | Finance Agent v2.1 | Workspace-Bench 1.0 | ORCA-bench | GDPx v1.0 | Vals Code Migration v1.1 |
|---|---|---|---|---|---|
| Commit | 88867d772a | 96cff9c883 | a6ea32046a | none | 017a763fb1 |
| Q1 limit stated | yes, 2 h | yes, 2000 s, default in the code and an issue comment only | yes, 1 h | yes, 8 h default, 1 to 8 h on the 14 public task pages | no |
| Q2 run records | no | scores per task only, 27 of 45 entries | yes, with a free Harbor account | partly: 168 runs, 14 of 206 tasks | no |
| Q3 applied limit | no | no | yes: task setting, multiplier 1.0, overrides barred by the submission check | partly: on the task page; the run's own `limits` field is empty in every run | no |
| Q4 spend | no | no | yes: UTC times per phase | partly: duration for 102 of 168 runs | no |
| Q5 stop reason | no | no | yes: error type per trial | partly: 96 of 168 | no |
| Q6 harness public | yes | partly: no Hermes adapter found (10 of 45 entries) | yes | no | no |
| Q7 spend by agent | n/a | no | n/a | partly | n/a |
| Outcome | not checkable | not checkable | **checkable** | **partly checkable** | no stated limit |

## Where the passes disagreed

- **GDPx Q3 (outcome changed).** First pass: no, because `limits` is null in all 210 files. Second pass: the limit is on each public task's page. Checked on four pages; the second pass is right.
- **Workspace-Bench Q2 and Q6, Code Migration Q6.** Same facts, different labels; the questions did not define "partly".
- **GDPx timing.** 99 runs from transcript times, 102 from the page's duration field; the page field is used.
- **ORCA-bench Q4, Q5.** The second pass had no Harbor account and left them open. Settled by opening the records after signing in.

## What the records show

- **ORCA-bench.** 3,776 public trials (755 per model, 756 for GPT-5.5). DeepSeek V4 Pro reached the 1 h limit in 462 of 755; GLM-5 in 1; the others in none. The project's own pull request reports the same 462. The paper mentions 9, in the judge-validation subset; no mention of the 462 was found. Timed-out trials are still scored, so the effect on the ranking is not known yet.
- **ORCA-bench.** All 29 trials above 60 min in total without an error were opened. In one (Claude Opus 4.7) the agent phase lasted 491.3 min with no error recorded. Cause unknown.
- **GDPx.** Two runs are over 8 h, by 13.9 s and 0.6 s, with `timedOut` false. Within any reasonable tolerance.
- **GDPx changelog, 2026-11-17.** One public task was rerun at 8 h instead of 2 h for three models; overall scores moved from 12.0 to 11.9 and from 2.7 to 2.8, and one was unchanged.

## Proposed protocol changes (version 3, not adopted)

1. **Scope:** benchmarks reported by at least two labs in source A, plus HAL's nine: 37 before exclusions, instead of 109. Harbor stays as a flag, not a source.
2. **Q2** gets four answers: full records for all entries; full records for some; scores only; none. Scores only counts as no records for the outcome.
3. **"Public"** includes records behind a free account open to anyone; note the sign-in.
4. **Q1** records where the limit is stated: documentation, or only code or an issue.
5. **Q3** accepts a limit stated per task or fixed by an enforced submission rule.
6. **Q4** records which clock or count the limit uses, and whether the recorded spend is the same quantity.
7. **Q3 to Q5** report how many runs have the field filled, not only that it exists.
8. **Q6** "partly": the limit-applying code is missing for some entries.
9. **Outcome:** "partly checkable" needs at least one run that can be checked; otherwise "not checkable". Add "could not determine".
10. **Version:** rate the version that the results come from; note when only another version's code is public.

Because the questions change, the five pilot benchmarks are answered again under version 3.

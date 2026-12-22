# Survey protocol: can published agent benchmark results be checked against their budgets?

Version 3, 2026-12-17. Version 2 was fixed before any benchmark's records were inspected, except Terminal-Bench 2.0 and SWE-bench Verified (bash-only), which the paper already audits. Later changes go in the log at the end, with the reason.

## Question

For the agent benchmarks whose results people rely on, does the public record let an outsider check that each run stayed within its budget?

## Candidates

A benchmark is surveyed if at least two labs report it in source A, or if it is in source B. Source C is recorded but does not bring a benchmark in by itself.

- **A. Model releases.** Agent benchmarks with a reported score in the release post or model card of the latest flagship model released between 17 December 2025 and 16 December 2026 by: Anthropic, OpenAI, Google, xAI, Meta, Mistral, DeepSeek, Alibaba (Qwen), Moonshot (Kimi), Z.ai (GLM), MiniMax. Where a lab has two releases that could be called the flagship (a larger model and a newer one that scores as high), both are used. A system card published separately from the release page is not searched.
- **B. Holistic Agent Leaderboard (HAL).** Every benchmark with a leaderboard there.
- **C. Harbor.** Every benchmark whose leaderboard on Harbor Hub lists at least two systems on the access date. Being only in its dataset registry is not enough.

## Inclusion

Keep a candidate if all three hold:

1. An agent takes several steps, with tools or an environment, before it is scored.
2. Results of different systems are publicly compared (a leaderboard, or a results table kept by the benchmark's authors).
3. It is public: the authors describe it, and outsiders can find its results.

Variants (versions, subsets) with separate leaderboards count once, as the variant most cited in source A; the others are noted. Every exclusion is listed with its reason.

## Unit and scope

The unit is the benchmark's **own public results**: its official leaderboard or results table, and what its authors or submitters publish behind it. Scores that a lab reports by itself are not assessed.

## Questions

Each answer has a link, an access date and, for a repository, a commit. Where records can be opened, Q3 to Q5 report **how many runs have the field filled**, not only that the field exists.

"Public" includes records behind a free account that anyone can open; the sign-in is noted. Records that need approval or payment are not public. Rate the version the published results come from; if only another version's code is public, say so.

| # | Question | Answers |
|---|---|---|
| Q1 | Is a limit stated? | **Yes:** a numeric limit per run on time, tokens, cost, steps or tool calls. Record which, the value, and where: documentation (paper, site, README) or code only (default setting, issue). A platform's general ceiling is not a limit of the benchmark. **No.** |
| Q2 | Are per-run records public? | **All entries**, **some** (of entries or tasks; say how many), **scores only**, **none**. A record is more than a score: it has at least a time, a usage or a trajectory for one run. |
| Q3 | Is the applied limit recorded? | **Yes:** in the run's record, on the task's or entry's page, or fixed by a submission rule that is checked. **Partly:** for some runs. **No.** |
| Q4 | Is the spend recorded on each limited dimension? | **Yes**, **partly** (some runs or dimensions), **no**. For time: start and end with a timezone, or a duration. Note whether it is the same quantity as the limit (for example agent phase or whole trial, retries in or out). |
| Q5 | Is the stop reason recorded per run? | **Yes**, **partly**, **no**. Totals per entry are noted but count as no. |
| Q6 | Is the code that applies the limit public? | **Yes**, **partly** (missing for some entries), **no**. |
| Q7 | Is spend split by agent? | **Yes**, **partly**, **no**, or **not applicable** when every entry uses a single agent. |

## Outcome

Take the first that fits.

1. **No stated limit:** Q1 no.
2. **Checkable:** Q2 all entries, Q3 yes, and Q4 yes for at least one limited dimension.
3. **Partly checkable:** at least one published run has its limit and its spend on the same dimension.
4. **Could not determine:** records are said to be public but could not be opened.
5. **Not checkable:** everything else.

Q5, Q6 and Q7 are reported but do not change the outcome.

## Procedure

1. One pass answers the questions from primary sources: the benchmark's site, paper, repository and data.
2. A second, independent pass answers the same questions without seeing the first answers.
3. Disagreements and unclear cases go to the author.
4. "No" means "not found in the places listed", and the places are listed.

Both passes are done with AI assistance; the paper must say so.

Records may contain credentials or personal data: read field names and the named limit, time, usage and stop fields only.

## Pilot

Drawn after the candidate list is fixed and before any benchmark is opened. Sort the candidate names, remove Terminal-Bench and SWE-bench Verified, shuffle with `random.Random(20261217)`, then walk down the list, apply the inclusion rule to each name, and stop at five included benchmarks. This has the same distribution as drawing five from all included benchmarks, and the share that passes estimates the size of the full survey.

The pilot tests whether the questions can be answered consistently, and how much work each benchmark takes. Its answers are kept only if the questions do not change.

## Change log

- Version 1, 2026-12-17: first version.
- Version 2, 2026-12-17, after reading the release pages and before opening any benchmark: (a) two flagship releases per lab where it is unclear which one counts (Google, DeepSeek); (b) "leaderboard run on Harbor" made precise; (c) the pilot walks down a shuffled candidate list instead of drawing from the included ones, because checking the inclusion rule for every candidate first would take most of the work of the full survey.
- Version 3, 2026-12-17, after the pilot (`pilot.md`) and approved by the author: scope narrowed to benchmarks reported by two labs or on HAL; answers and outcomes defined more closely; counts of filled fields required; the second pass covers every question. The pilot answers were given under version 2. ORCA-bench, GDPx, Workspace-Bench and Vals Code Migration are outside the new scope and are reported only as the pilot.
- Version 3.1, 2026-12-18. (a) Correction to source A: Qwen4-Max (released 16 November 2026, https://qwen.ai/blog?id=qwen4-max) had been missed. It is added beside Qwen3.8-Max, which stays so that the candidate list and the drawn order remain as fixed. APEX-Agents and BioMysteryBench now have two labs and join the survey (39 before exclusions). No benchmark leaves, and none would if Qwen3.8-Max were dropped. Work360 (the lab's own) and Video-Index (perception) are excluded from the source's description; the candidate names and the order do not change. (b) Less-cited benchmarks: the walk down the drawn order continues from position 7 through position 28 over the names outside the two-lab-or-HAL set (16 names, listed in `results.md` before any was opened), under the same questions and two passes. Together with the pilot's four this is a random sample of the candidates outside the main survey. It is reported beside the main survey, never pooled with it.
- Clarification, 2026-12-18, after the ratings: a run counts toward "partly checkable" only if it backs an entry on the benchmark's results table, as the unit above already says ("what its authors or submitters publish behind it"). Applied to Harvey LAB, whose public runs back no board; it is the only rating this changes.

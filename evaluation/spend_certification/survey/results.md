# Survey results, 2026-12-17 (draft)

**Current state (2026-12-31, protocol 3.1, 39 benchmarks):** checkable 1 (ProgramBench), partly checkable 22, not checkable 11, no stated limit 5, could not determine 0. Without HAL's eight: 1, 14, 11, 5, 0 of 31. Until 2026-12-31 FrontierSWE counted as checkable; see "Corrections after an independent review". These are ratings of the results as published on 17 to 19 December; ProgramBench has since added entries without public runs, see "ProgramBench has changed since the survey". The table below is the first round (37); the changes since are in "Extension", "Opened by hand" and "For the author": APEX-Agents (not checkable) and BioMysteryBench (partly) joined, FrontierSWE became checkable (partly since 2026-12-31), Harvey LAB became not checkable.

Protocol version 3. 37 benchmarks, each answered twice; the raw answers are in `answers/` (`a_*` first pass, `b_*` second pass). Both passes were done by AI assistants working from the same brief, without seeing each other's answers. Not yet reviewed by the author.

| Outcome | n | Benchmarks |
|---|---|---|
| Checkable | 1 | ProgramBench (steps; the time limit is recorded in only 1,789 of 5,955 runs) |
| Partly checkable | 21 | Terminal-Bench 4.1, Terminal-Bench-Science 0.1, DeepSWE 1.1, SWE-Marathon 1.2, SWE-bench Verified, SWE-sweep (steps), PostTrainBench 1.2, CyberGym, ExploitGym, ExploitBench, OSWorld 2.1, Toolathlon (steps), Harvey LAB; on HAL: SciCode, ScienceAgentBench, CORE-Bench Hard, AssistantBench, GAIA, Online Mind2Web, TAU-bench Airline, USACO |
| Not checkable | 9 | BenchCAD 2.1, AutomationBench, JobBench, GDPval-AA, AA-Briefcase, Finance Agent 2.1, Tax Agent Bench, Frontier Finance, Agents' Last Exam |
| No stated limit | 5 | NL2Repo-Bench, FrontierCode, CursorBench (has a limit, value not published), Agent Arena, BrowseComp |
| Could not determine | 1 | FrontierSWE |

Without HAL's eight, which share one platform: 1, 13, 9, 5, 1 of 29. The answers in `answers/` predate the sign-ins and the HAL records; this table is later.

"Partly" covers very different shares: PostTrainBench 1,356 of 1,360 leaderboard runs, CyberGym 10 runs of one of 95 rows. Always report the share.

## Outcomes settled after the two passes

The passes gave the same outcome for 35 of 37. After that, ten outcomes changed because records were opened that neither pass could read: HAL (8), Toolathlon, Agents' Last Exam.

- **Terminal-Bench 4.1** (partly / could not determine): partly. Eight trials were opened with a free account, four from entries whose mean duration is under 300 s and four from the others. The four others have agent start and end times. Of the four short ones, two downloaded, and neither has agent times; these look like regrades that time only the grading. By the first pass 57 of 73 entries are like this; the second pass estimated about 20 rows.
- **SWE-Marathon** (checkable / partly): the first pass rated v1.1, the second v1.2. The current version is used: partly (15 of 17 entries have records). v1.1 alone would probably be checkable; the second pass did not match every v1.1 entry to its runs.
- **SWE-sweep**: both said checkable and also said Q4 is partly (steps for 3,055 of 3,100 runs). The rule needs Q4 yes, so it is recorded as partly checkable.

## Findings recounted from the data

- **ProgramBench: the top three entries ran under a different time limit.** The paper says 6 h. The entries' own READMEs state 48 h for Claude Fable 5.1 and Muse Wonder Full, and for 124 of 195 tasks of Claude Opus 5.5. 206 of their 591 runs lasted over 6 h (first to last message). Counting those runs as unresolved gives, out of 200 tasks: Opus 5.5 18.5% to 13.0%, Fable 5.1 9.0% to 9.0%, Muse Wonder Full 8.5% to 3.0%. Opus stays first; Muse Wonder Full would fall from third to sixth, behind Muse Wonder (5.5%), GPT-6 Astra (5.0%) and Opus 5 (4.5%). This is a lower bound: under a 6 h limit some of those runs might still have passed. The other entries were not re-scored; 11 of their runs pass 6 h, at most 6.4 h. The second pass found no mention of 48 h on the leaderboard pages it read.
- **SWE-Marathon: runs above the limit.** Longer than the task's limit by a minute or more: 121 of 9,730 in v1.1 and 118 of 1,800 in v1.2; by more than 10%: 25 and 20. Largest: 802 min over a 600 min limit. The site does not say whether the duration includes setup and grading, so these are not shown overruns. Cause unknown.

- **ORCA-bench (pilot): DeepSeek V4 Pro's low hallucination rate comes mostly from empty reports.** All 462 timed-out trials were read (score, timing, error, report size only). 430 of them ended with an empty report. The grader scores an empty report as not hallucinating, by design (`check_prediction.py`, mode `empty_report`), so 346 empty reports on incident tasks count as clean. The published 8.4% (52 of 617) is the lowest of the five models. Over trials that left a report, taking every finished trial as having one, it is 52 of 271, 19.2%. The other four models hit the limit at most once; their finished trials were not checked for empty reports, so a new ranking is not claimed. Root cause found: 79 of 293 finished trials (27.0%) against 11 of 462 timed-out ones (2.4%); timed-out tasks may also be harder, so the gap is not the effect of the limit alone. Every timed-out trial stopped at 60 minutes.

- **HAL: one agent, different step limits.** HAL encrypts its records to keep them out of training data and publishes the tool to open them. With the author's approval, 207 of 210 linked archives were read (decrypted in memory; only configuration, time, model name and error fields used; three failed to parse; three more USACO links are dead). Every archive except the four Claude Code ones records the commit it ran from; 38 also record `max_steps`. No step count is recorded; it has to be worked out from the model calls. The paper gives HAL's generalist agent 200 steps. The code at the recorded commit sets 40 for five GAIA entries (14 to 20 April 2025) and five TAU-bench Airline entries (14 to 21 April), and 200 for later ones, except GAIA Claude Haiku 4.5, whose record says 40. On CORE-Bench Hard most entries record 40. Model calls agree: 40 steps with a planning call every 4 and a final answer is 51 calls, and three of the five early GAIA entries stop at exactly 51, while later ones go to 108. The limit was rarely reached on GAIA (at most 5 of 165 runs at 51 calls in those five), more often on CORE-Bench (o3: 14 of 44). No effect on the rankings is claimed. The commit does not show uncommitted changes. Data: `data/hal_entries.csv`.
- **Online Mind2Web (HAL)** moved from no stated limit: the 12 Browser-Use entries record a limit of 30 steps; the 10 SeeAct entries record none.
- **USACO (HAL)** is partly checkable through one of 13 entries, the only one with a step limit. (Added 2026-12-31: that entry also records a cost budget of $1, see "HAL: cost budgets and the step rule".)

## Reported by both passes, not recounted

- PostTrainBench: 143 of 1,356 timed runs over 10 h, at most 5 min 3 s over; the code stops runs at 10 h 5 min.
- ExploitGym: 2,887 of 7,008 timed runs over the nominal limit, nearly all by seconds.
- ExploitBench: 116 Codex runs at 301 to 306 turns against 300.
- Harvey LAB: 17,494 public-set runs with limit, turns, time and tokens; 1 at the limit, none above. None back the current leaderboard.
- DeepSWE: the paper says 9,000 s; recorded timeouts are at 5,400 s or 10,800 s (first pass also one at 16,200 s), depending on the entry. The site's robots.txt disallows ClaudeBot; both passes fetched some pages before stopping or under the general rule. Check by hand before use.
- SWE-sweep: Claude Sonnet 5.5 (max) is at exactly 1,000 turns in 62 repositories.
- Limits that differ between entries or changed: OSWorld, JobBench, Agents' Last Exam, CyberGym, ExploitGym, Tax Agent Bench (site 3 h, repository 2 h), HAL's generalist agent (200 steps in the paper, 40 in the code 13 to 23 April 2025).

## Open

1. HAL: settled, see above.
2. Agents' Last Exam: settled as **not checkable**. The author passed the human check and the viewer was read in the browser. It holds the best trace per task (151 or 152 tasks) and 13 side-by-side comparisons, all labelled ALE-V1, not v1.1. The two trace files opened record status, start, end and duration, but no limit. The paper says 5 h for v1; most task cards say 2 h.
3. OSWorld: the two MuseSpark archives were read with a free account. Both record a limit of 500 steps, the steps used and times for every run: 106 and 105 runs, 5 and 13 at 500, none above. So 4 of 15 v2.1 entries have records; still partly checkable. Toolathlon: settled as **partly checkable**. All 12 archives were read with a free account: 3,867 run logs of the 3,888 expected, for 12 of 25 entries. Every log records the 100-step limit, the requests made, start and end (no timezone) and the status; 77 stopped at the limit, none is above 100. The 5400 s limit is not in the logs; the longest log spans 5156 s. The 21 missing logs are in five archives. The archives' own summaries count 18 timeouts, in four of these five and in no other, and never more than the logs missing there, so timed-out runs probably left no log. Not traced run by run.
4. FrontierSWE: traces are disallowed for crawlers; open a few in a browser.
5. BrowseComp: the authors' table dates from 2025 and is no longer updated. It meets the inclusion rule as written; author to confirm.
6. Harvey LAB: the public runs do not back the current leaderboard. If only the leaderboard counts, it is not checkable.
7. GAIA (HAL), Open Deep Research: the passes disagree on which agent has 12 and which 20 steps. Settled on 2026-12-19, see "Corrections after a re-check of the sources".

## Extension, 2026-12-18

Protocol version 3.1. Answers: `answers/a_g5.json` to `a_g7.json` and `b_g5.json` to `b_g7.json`. The passes gave the same outcome for 14 of 18; the other four are settled below. All 18 pass the inclusion rule in both passes (ExtractBench Pro and Browser-Use LinkedIn flagged as borderline).

### Main survey: two more (39)

| Benchmark | Outcome | Basis |
|---|---|---|
| APEX-Agents 1.1 | not checkable | Limit 100 steps and 10,800 s (documentation, agent repository). No run records found. Mercor's leaderboard page refuses automated clients; opened in the author's browser on 2026-12-18: scores and intervals per model, no link to run records, and its FAQ says the full task set is private. |
| BioMysteryBench (Vals AI board) | partly checkable | Limit 200 turns and 4 h, stated once on the page. 397 of about 10,530 runs are public (27 of 39 entries, 5 of 90 tasks); 12 end at exactly 200 turns and 3 at 14,400 s, none above. |

Main survey with these: checkable 1, partly 22, not checkable 10, no stated limit 5, could not determine 1 (39). Without HAL's eight: 1, 14, 10, 5, 1 (31). **Superseded: see "Current state" at the top.**

### Random sample outside the main survey

Positions 7 to 28 of the drawn order, fixed before any was opened (16 names; all included). The candidate list is built from lab releases and Harbor Hub, so ten of the 16 are projects known only from Harbor Hub.

| Benchmark | Source | Outcome | Basis |
|---|---|---|---|
| Terminal Tasks Open 1.0.0 | Harbor | checkable | 18 entries, 1,559 trial records: 24 h limit, agent start and end, stop field in all (both passes; 180 opened here with a Harbor sign-in: override 86,400 s, times, usage, error type in 180). |
| L1-L2 Bench 2.0 (Enterprise-Bench) | Harbor | checkable (free Harbor sign-in) | Both passes: could not determine. Settled here with a sign-in: all 1,260 trials of the 6 entries opened; start, finish, error type, multiplier 1 and no override in 1,260; usage in 1,046. Limit 600 s on 40 tasks and 900 s on 2 (task files, code only). Agent-phase times seen in the one record downloaded; the 1,260 are whole-trial times. |
| CAD-Bench v3 | Harbor | checkable | Passes split (checkable, partly) on whether the limit is recorded. Settled here: 9,000 s in 100 of 100 task files; multiplier 1.0 and no override in 1,300 of 1,300 records (first pass), 130 opened here. Same reading as ORCA-bench in the pilot. |
| SMDD-Bench | Harbor | checkable | Both passes: checkable on the two tool-call budgets (8 and 15), 3,514 records. The project's robots.txt bars Claude's crawlers, and both passes read seven index files there anyway; that evidence is not used. At the author's request the leaderboard page was opened once in the author's browser on 2026-12-18: all 7 entries are labelled `boltz=8 · admet=15`, and the trace viewer lists the 7 runs. The spend per task (tool calls, turns, tokens) is in the Harbor copies opened here. Turn and token limits are not recorded. |
| SkillsBench 1.1 | lab | partly | Limit and agent time recorded in most sampled trials (293 and 295 of 298; 49 of 64 in the other pass). Rests on samples of more than 12,518 trials. |
| Coworker Bench 1.0.0 | Harbor | partly | Records for 1 of 21 entries (100 runs, duration only); limit 2 h and 200 turns from the paper. The Hub leaderboard links no trials. |
| LabOpsBench | Harbor | partly | Minutes for all 756 attempts, maximum 352.5 against 6 h; the limit is not in any record and 604 attempts ran on earlier task builds. |
| ExtractBench Pro 2.0.2 | Harbor | partly | Passes split (partly, not checkable). Settled here: the results dataset the second pass missed exists (llamaindex/ExtractBenchPro-results, 19 pipelines). First pass: 1,806 per-document records for 17 of 19 entries, latency in all. |
| SWE-bench Pro (public set) | lab | partly | Trajectories for about 5 of 25 entries; limit, calls used and exit status in all sampled. |
| C2A-Bench 1.0.1 | Harbor | not checkable | All 50 runs public with build minutes (292 of 293 stages), but no record carries the limit, and three limits are published (below). |
| Browser-Use LinkedIn 0.2.6 | Harbor | not checkable | 600 s in a task file only; aggregates per entry; the Hub leaderboard links no trials. |
| SWE-Atlas QnA 1.1 | lab | not checkable | 10,800 s in task files only; scores only. |
| Legal Research Bench v2 | lab | not checkable | 3 h per question stated; averages per model only. |
| AndroidBench 1.0 | lab | partly | Both passes rated 2.0, the current board (no stated limit, scores only, tasks private). The release that brings it in cites the 95-task public subset, which is 1.0, so 1.0 is rated; settled here. Limits in code only: 250 steps and $10 per run. Run archives exist for 11 models, of which 4 are among the 32 on the 1.0 table. Read here: 9 archives, 9,020 runs, limit, calls, cost and exit status in all (3,100 of them for three listed models). |
| Vending-Bench 2 | lab | no stated limit | Passes split: the only limit is one simulated year, which is the task's horizon, not a budget (author agreed, 2026-12-18). Scores only either way. |
| Robot Daily Exam | Harbor | could not determine | Passes split (not checkable, could not determine). Runs are said to be public Hub jobs, but no job is listed (0 of 18 entries) and the Hub leaderboard links no trials. |

Sample: checkable 4, partly 6, not checkable 4, no stated limit 1, could not determine 1 (16). With the pilot's four (ORCA-bench checkable, GDPx partly, Workspace-Bench not checkable, Vals Code Migration no stated limit): 5, 7, 5, 2, 1 (20). All five checkable ones keep their run records on Harbor Hub. Twenty is too few for percentages; never pool with the main survey.

### Checked here

- **L1-L2 Bench 2.0: the limit decides the lower half of the board.** 287 of 1,260 trials end in `AgentTimeoutError`; the Hub's trial list shows no reward for them (corrected 2026-12-19: their result files do carry one, 1.0 for 4 of the 287, and the listed scores count it). Per entry, of 210: Computer by DevRev with GPT-6.1 Sol 1, with Claude Opus 5.5 0, Codex with GPT-6.1 Sol 17, Claude Code with Claude Opus 5.5 37, Claude Code with GLM 5.3 129, DeepSeek harness with DeepSeek V4.1-Flash 103. Mean reward over trials without an error: 0.93, 0.82, 0.71, 0.39, 0.59, 0.41, against listed scores of 92.4, 81.9, 65.7, 31.9, 23.8, 20.5. The benchmark's repository is devrev/enterprise-bench, and the two top entries use DevRev's agent. One limit per task for all entries, and it is recorded (corrected 2026-12-19: nine runs pass it by more than a minute, see "Certified through the record format"). The leaderboard does not show the timeouts. Trials that finish are probably easier ones, so the means are not alternative scores. Cause not examined. Data: `data/l1l2_trials.csv`.
- **Terminal Tasks Open: 8 h in the task files, 24 h on the leaderboard.** All 30 task files set 28,800 s; every one of 180 sampled trials records an override of 86,400 s. Passes: 69 of 1,559 runs took more than 8 h, 8 reached 24 h.
- **AndroidBench 1.0 run archives** (GitHub releases v1.0.0 and v1_april; nine of eleven models, the two largest not read; one download ended early at 823 runs). 9,020 runs: step limit 250 and cost limit $10 in 9,020, calls and cost in 9,020, exit status in 9,020. 32 end as `LimitsExceeded`; 11 are above $10, at most $10.09; none above 250 steps. Seven of the eleven archived models are no longer on the 1.0 table. Version 2.0 publishes less than 1.0 did: no limit, no code, no archives. Data: `data/androidbench_v1_runs.csv`.
- **Harbor Hub leaderboards** (read-only, official command-line tool, limit, time, usage and error fields only): trials are linked for CAD-Bench v3 (1,300), L1-L2 Bench 2.0 (1,260), SMDD-Bench (3,012 over 6 of 7 entries) and Terminal Tasks Open (1,559); none for C2A-Bench, Robot Daily Exam, Coworker Bench, LabOpsBench, ExtractBench Pro and Browser-Use LinkedIn. Ten random trials per entry were opened for the four (430): times in 430, token usage in 419, error type field in 430. Data: `data/harbor_sample.csv`.

### Reported by the passes, not recounted

- C2A-Bench: limit given as 3 h (Hub README), 90 min (paper) and 30 min (task file); 111 of 292 stages exceed 30 min, 18 exceed 90, none 180.
- SMDD-Bench: 1,050 runs end at the Boltz budget and 1,316 at the ADMET budget, none above; 3 runs pass the 10M-token cap, which is checked at the start of a turn.
- SWE-bench Pro: in the run documented as 250 turns, 109 of 730 trajectories record a limit of 85 (10 of 64 in the other pass's sample); paper runs record a $1 cap where the README says $2. Cause unknown.
- SkillsBench: applied timeouts range from 300 s to 604,800 s across entries and reruns; six leaderboard rows read "timeout not recorded".
- Coworker Bench: the paper reports reruns at longer limits for three configurations.
- ExtractBench Pro: the board reports scores with and without the 30-minute cutoff (Claude Code with Opus 5.5: 51 and 60 perfect documents); 191 of 1,806 records exceed 30 min, none 3 h; 94 failed documents have no record.
- CAD-Bench: 9 of 1,300 runs reached the limit, at most 2.2 s over.
- APEX-Agents: step limit 250 in version 1.0, 100 in 1.1. Robot Daily Exam: 120 min in the README, 180 for one scene in the paper.

### Slips in this round

- Both group-5 passes read seven index files from smddbench.com although its robots.txt bars Claude's crawlers; one used a generic client name. The evidence is not relied on until the author has looked at the site.
- One pass deleted four browser log files that its own session had written to a git-ignored folder of the public repository. Both repositories were checked afterwards: no change.
- One pass fetched a Hub tasks tab once before reading the dataset's no-crawl note; one printed a fragment of simulated task content.

### Opened by hand, 2026-12-18

Both sites bar automated clients from the pages below (FrontierSWE: `/traces` for all agents; DeepSWE: ClaudeBot by name). At the author's request they were opened in the author's browser: FrontierSWE's home page, its trace index and five run pages; DeepSWE's home page and its trial table. Only limit, time, step, cost, outcome and error fields were read. Rated by one reader, not by two passes. No file from either site is kept here.

- **FrontierSWE v2: checkable** (was could not determine; partly checkable since 2026-12-31). The trace index lists 4,741 runs for the 28 entries on the board (165 to 170 each; 28 x 34 x 5 = 4,760 expected, 19 absent), each with time, steps, cost and tokens. The limit is on the board ("5 trials per task with a 20-hour budget"), on the trace index, and in each run's own record, whose task instruction states the budget the run was given.
  - Against 20 h (times shown to the minute): 149 of 4,741 runs are above; 100 by one to three minutes, 26 between 20 h 4 min and 20 h 30 min, and 23 between 20 h 31 min and 21 h 0 min. None is above 21 h. By entry: Qwen3.8-Max-0902 65 of 170, Gemini 4 Argon 25, Kimi K3 24, eleven others 1 to 8.
  - **The 23 longest are all Gemini 4 Argon, and the two Argon runs opened (on two tasks, one of them 2 h 33 min long) were told "a total time budget of 21h".** The three runs of other models opened (Claude Opus 5.5, Qwen3.8-Max-0902, Muse Spark 1.3) were told 20 h. Five runs is not a count; whether every Argon run had 21 h, and why, is not established. The board lists Argon under the same 20-hour statement.
  - Reconnaissance Blind Chess Recovery: the task file says 15 h (both passes). The run opened there was told 20 h; 12 of its 140 runs are longer than 15 h, the longest 19 h 7 min.
  - Stop reason: not shown on the index; not looked for in the run pages.
- **DeepSWE 1.1: partly checkable, confirmed.** The trial table holds 31,617 trials in 70 configurations, each with start, end (with timezone), agent duration and whole-trial duration; steps in 31,611, cost in 31,519. There is no limit field. The limit appears only in the message of the 116 agent timeouts: 68 at 5,400 s (8 configurations, the latest started 2026-08-26), 47 at 10,800 s (9 configurations), 1 at 16,200 s. The paper says 9,000 s. 12 configurations have a run longer than 9,100 s; 40 never pass 5,400 s, so their limit cannot be read from the table. 38 further errors are verifier timeouts at 1,800 s, a different limit. Matches the first pass.

### Certified through the record format, 2026-12-19

Four surveyed benchmarks run through `agent_contracts.certification` with no adapter: `scripts/certify_cases.py` writes the generic JSONL records and the public loader validates them. A limit enters a grant only where the run's own record, or the task file its harness reads, states it; a documented limit the record does not carry is `unknown`. Summary: `data/certification_summary.json`.

| Benchmark | Runs | Certified | Violated | Unverifiable | Limited dimensions |
|---|---|---|---|---|---|
| Android Bench 1.0 | 9,020 | 9,009 | 11 | 0 | steps 250, cost $10 (run's record) |
| ProgramBench | 5,955 | 0 | 8 | 5,947 | steps 1,000 (all); time (1,789 runs record a limit, none records the time used) |
| Toolathlon | 3,867 | 0 | 0 | 3,867 | steps 100 (run's record); time not in the log |
| L1-L2 Bench 2.0 | 1,260 | 1,250 | 9 | 1 | time 600 s or 900 s (task file), 60 s tolerance |

- **Android Bench 1.0.** All 11 violations are on cost, at most $0.088 above $10, each with a recorded stop ("stopped late"); none on steps. The limit is tested before each model call, so the last call can pass it: the SWE-bench pattern. Three models: gpt-5.2-codex 7, gpt-5.4 2, claude-opus-4-5 2. Scores were not read.
- **ProgramBench.** Steps are within the limit in all 5,955 runs. On time no run is certified, for two reasons. 4,166 runs (21 of 30 entries) record no limit: the field is 0 or absent while the benchmark documents 6 h and 37 of those runs end in `TimeExceeded`. The other 1,789 record one (21,600 s in 1,269, 172,800 s in 520), but no trajectory records the time used: only model responses and, in newer versions, tool outputs carry a timestamp, never the opening prompt, so first-to-last timestamp is a floor. A floor proves an excess and cannot prove compliance: 8 runs pass their 6 h limit by at least 31 to 429 s (seven stopped late, one with no stop), in three Muse entries; 1,781 are "lower bound within the limit". The floor is tight in newer entries (it misses the first model call) and loose in some older ones: runs that end in `TimeExceeded` show as little as 0.16 h. `data/programbench_runs.csv` was read twice here (`scripts/programbench_read.py`); the first read agrees with the first pass's file on every field of all 5,955 runs. 15 runs, all in the Opus 5.5 and Muse Wonder Full entries, record no exit status. The scores computed here equal the registry's for all 30 entries (`data/programbench_runs.entries.csv`).
- **ProgramBench under the stated limit.** With the paper's 6 h as standard grant, the comparison check re-scores the runs that pass it and were resolved: 11 of Claude Opus 5.5 and 11 of Muse Wonder Full (none of Fable 5.1's 15). Opus 5.5 18.5% to 13.0%, still first; Muse Wonder Full 8.5% to 3.0%, third to sixth, behind Muse Wonder, GPT-6 Astra and Opus 5. This reproduces the hand count above exactly. 206 runs of the three 48 h entries last over 6 h. Not a bound in either direction (corrected 2026-12-19): a run over 6 h might still have passed under a 6 h limit, which would raise the re-scored figure, and a run whose floor is within 6 h may have run longer, which would lower it (138 of Opus 5.5's runs and 66 of Muse Wonder Full's are counted as "measurement missing", not as within).
- **Toolathlon.** Assistant turns are within the 100-step limit in all 3,867 runs (77 stop on it). No run is certified: the 5,400 s limit is not in any log, so time is unverifiable. **Correction:** the step limit applies to `assistant_turns`, not to `agent_llm_requests`, which the earlier count used and which is 0 in the 77 stopped runs. The earlier statement (77 at the limit, none above) holds; `data/toolathlon_runs.csv` now carries both columns.
- **L1-L2 Bench 2.0.** Agent-phase times read from all 1,260 trials (`scripts/l1l2_fetch.py`, `data/l1l2_fields.jsonl`); grant by Harbor's formula from each task file's agent timeout. 277 of the 287 timeouts end within 1 s of that limit, so the task files downloaded on 2026-12-18 match what was applied. At zero tolerance 234 runs are violated, nearly all by milliseconds; at the 60 s the Harbor adapter recommends, 9 are, all on 600 s tasks: six with a recorded timeout that ended 108 to 529 s late (Codex with GPT-6.1 Sol 5, Claude Code with Claude Opus 5.5 1), and three Claude Code with Claude Opus 5.5 runs of 925 to 1,099 s with no stop recorded. Two of the six late runs score 1.0 and count toward Codex's listed 65.7%; scoring the nine as failures gives 64.8%, no rank change. One trial is unverifiable (no agent phase, network error). Cause of the late stops not examined.
- **L1-L2, who stops.** The comparison check (C2) gives the timeouts per entry, of 210 runs: 1, 0, 17, 37, 129, 103, with accuracy on stopped runs 0, none, 0.118, 0, 0.016, 0. The scores it computes from the result files (92.4, 81.9, 65.7, 31.9, 23.8, 20.5) equal the listed ones.

### Code review of the certification scripts, 2026-12-19

One review round on `certify_cases.py`, `programbench_read.py` and `l1l2_fetch.py`: six findings, each checked against the data and all fixed.

1. ProgramBench run time was treated as exact. It is a floor in every run (above). Verdicts changed: 1,781 certified became unverifiable. The 8 violations and the re-scoring did not change.
2. `l1l2_fetch.py`: an unreadable trial file aborted the fetch and blocked re-runs. Now an error row; failed trials make the script exit non-zero.
3. `programbench_read.py`: an exit status that is present but not a plain name was written like a missing one. Now `unsafe`. None occurs: the 15 empty ones are empty in the trajectory.
4. `programbench_read.py`: a skipped entry left a short file and a zero exit code. Skips are now listed in `programbench_runs.entries.csv` and the script exits non-zero.
5. A scored task without a trajectory was dropped. Such tasks are now kept (none occurs), and `certify_cases.py` refuses to continue unless every entry's score equals the registry's.
6. The comparison manifest crossed every repeat label with every arm. It now requires the same number of trials per (arm, task) and raises otherwise (checked by removing one trial).

Android Bench, Toolathlon and L1-L2 give the same verdicts and the same record digests as before the fixes.

### For the author

Settled on 2026-12-18: SMDD-Bench (checkable), Vending-Bench 2 (no stated limit), APEX-Agents (not checkable), AndroidBench (1.0, partly), FrontierSWE (checkable), DeepSWE (partly, confirmed). Decided by the author on 2026-12-18:

1. BrowseComp: its only results table is the fixed one in the April 2025 paper, with the authors' own systems. Inclusion rule 2 as written ("a results table kept by the benchmark's authors") admits it; rated no stated limit. **Kept.**
2. Harvey LAB: the 17,494 public-set runs are not behind any board; the host's own README says they "were completed before the release of the private test set", whose results the board shows. The protocol's unit is the results table "and what its authors or submitters publish behind it". Read that way it is not checkable, with the public runs kept as a note. **Rated not checkable.** No other "partly" rating rests on runs that back no entry (both passes' notes searched).

### Terminal-Bench 4.1 recounted, 2026-12-19

`scripts/tb41_recount.py` opened two trials from each of the 73 leaderboard
entries (fixed seed), with the official Harbor CLI and a free account, reading
only timing fields; output in `data/tb41_recount.jsonl`.

| Entries | What the two sampled trials show |
|---|---|
| 15 | both record the agent's own start and end |
| 1 | one records them, one does not |
| 22 | trial files open, neither records the agent's own times |
| 35 | trial files cannot be downloaded ("Artifact not found") for either trial |

So 16 of 73 entries have a sampled trial with the agent's own times, the same
count the first pass reached from mean durations (73 minus 57). It is a sample
of two trials per entry, not a census. Trials with agent times lasted a median
of 1,357 s; those without, 30 s.

### Corrections after a re-check of the sources, 2026-12-19

A third pass re-opened the sources behind the outcomes of the benchmarks that
are discussed by name. It changed no outcome. Six points in this log and in
the answers needed correcting or adding:

- HAL lists nine leaderboards. Eight are rated here on HAL's own results; the
  ninth, SWE-bench Verified Mini, is a subset of SWE-bench Verified, which is
  rated on its own leaderboard.
- HAL's generalist agent: 40 steps make 51 model calls, and three of the five
  early GAIA entries stop at exactly 51. It is not a strict ceiling: nine of
  the 15 CORE-Bench Hard records that state 40 have runs above 51 calls (eight
  reach 52 to 57, one 121), and a later GAIA record that states 40 reaches 130.
  Cause unknown.
- Mercor (APEX-Agents) refused scripted requests on 18 and 19 December, its
  robots.txt included, so no rule against automated clients was read there.
  The sites that bar automated clients by rule are FrontierSWE (its run
  pages), DeepSWE and SMDD-Bench.
- Terminal Tasks Open's README states both figures: 8 hours per task, and 24
  hours given on the leaderboard.
- `answers/a_g1.json` cites `Proximal-Labs/frontier-swe`; the repository is
  `frontier-swe-v2`. The answer is left as written.

- GAIA (HAL), Open Deep Research, item 7 above: settled. At each of the five
  harness versions recorded by the 14 of its entries whose records were read
  (17 April to 1 October 2025),
  the pinned agent code sets 20 steps for the search agent and 12 for the
  manager (`examples/open_deep_research/run.py` in `benediktstroebl/smolagents`
  at pins 864807bd, 9e3b7783 and 0b3196d3). The first pass had it right; the
  second pass had the two swapped. Unlike the generalist agent, this agent's
  limits are the same for every entry.

### Corrections after an independent review, 2026-12-31

A review of the paper by another AI system (OpenAI Codex, `gpt-6.3-astra`), given
only the paper and this repository, questioned several ratings. Checked against
the answers and records here:

- **FrontierSWE: partly checkable, no longer checkable.** Five of its 4,741 runs
  were opened, and the budget they were told was 20 hours in three and 21 hours in
  two. The run index states 20 hours for all of them. So the limit that applied is
  known for five runs, not for every run. This changes the totals to 1, 22, 11, 5.
- **Terminal-Bench-Science and SWE-Marathon: still partly checkable, with a
  caveat.** The limit of the first covers the agent's phase, and both passes found
  only the whole trial's duration. The second does not say which its durations
  cover. A whole-trial duration within the limit shows that the agent kept to it;
  one above the limit shows nothing.
- **BioMysteryBench: still partly checkable.** No run record holds the limit. It is
  stated once on the results page, whose publisher runs every entry itself.
- **L1-L2 Bench 2.0 (sample): still checkable.** One of its 1,260 trials
  (`t00815`) failed on a network error before the agent started, so there is no
  agent time to check.
- **SWE-bench Verified (bash-only): 29 of 41 entries, not 27.** The two entries of
  20 July 2025 ran in SWE-agent, not mini-SWE-agent. Their trajectories are in
  another file format, which the first download did not look for, and they do
  record their limits (250 calls, $3). All 20,441 trajectories have now been read:
  the other 12 entries record none. The verdicts become 13,860 certified, 129
  violated and 6,452 unverifiable (before: 12,893, 96 and 7,452).

**Agreement between the two passes, by question** (`scripts/agreement.py`; same
answer, of 39 and of the sample's 16):

| Question | Main survey | Sample |
|---|---|---|
| Outcome | 37 (Cohen's kappa 0.93) | 12 (0.67) |
| Q1 limit stated | 39 | 15 |
| Q2 records public | 36 | 14 |
| Q3 applied limit recorded | 30 | 12 |
| Q4 spend recorded | 34 | 15 |
| Q5 stop reason | 34 | 15 |
| Q6 code public | 36 | 13 |
| Q7 spend by agent | 35 | 15 |

Ten of the 37 agreements are "could not determine", settled only later. Both
passes used the same AI model and brief, so agreement does not rule out an error
they share: both answered yes on SWE-Marathon's durations, for example, while
noting that their phase is not stated.

### ProgramBench has changed since the survey, 2026-12-31

When it was rated, all 30 entries in ProgramBench's registry had public runs. Its
maintainers added 13 entries on 22 December 2026 (commit `b16808fb1`) and five on 28
December (`c8d6fd1eb`, `d2f842e55`) that do not publish theirs. The outcome above stays, because it
rates the registry as it was. Rated today, ProgramBench would be partly checkable,
and we know of no benchmark among the 39 whose published runs can all be checked.

### HAL: cost budgets and the step rule, 2026-12-31

The settings of all 210 linked HAL records were read again, this time for cost budgets
too. The first reading had kept only the step limits. No outcome changes.

- **A rule for steps, now written down.** The records hold no step count. But every step
  of these agents makes at least one model call, so a run with no more calls than its
  step limit allows is within the limit. With more calls, the record alone cannot say.
  By this rule the USACO entry with a step limit is within it in every run (200 steps,
  at most 20 calls), and so are five of the seven SciCode entries of HAL's generalist
  agent whose record was read and names its commit (`max_main_model_calls` in `hal_entries.csv`).
- **Budgets.** 48 records hold one (`run_data/hal_budgets.csv`). In 19 it is $1 to $4:
  SciCode 9, ScienceAgentBench 7, CORE-Bench Hard 2, USACO 1. In the other 29 it is
  $9,999 or more, which is not counted as a limit.
- **Stricter count.** Two of the eight HAL benchmarks, AssistantBench and TAU-bench
  Airline, are rated only through the code version that their records name. If that did
  not count as recording the limit, the totals would be 1, 20, 13, 5 instead of 1, 22, 11, 5.
- **The budget was applied to a wrong cost.** In the code version that the seven
  ScienceAgentBench entries name, the function that checks the budget adds the input
  tokens a second time in place of the output tokens (`check_budget_exceeded` in
  `agents/hal_generalist_agent/main.py`). Agents read far more than they write, so it
  overstates the cost. HAL's maintainers corrected it on 5 August 2025 (commit
  `f238cd3b`). The seven entries predate that and are still linked.
  Recomputed from the recorded tokens, at the prices in that code
  (`scripts/hal_budget.py`, `run_data/hal_budget_cutoff.csv`), 617 of the 714 runs reach
  $1 by the faulty formula, and 601 of these end within three model calls of doing so.
  The real cost averages $0.27 to $0.76 per run, and nine runs pass $1, by at most 14
  cents. The records do not say why a run stopped, but the pattern suggests that most
  were cut off below the stated budget. No effect on the rankings is claimed. The
  SciCode, CORE-Bench Hard and USACO entries with a budget were not examined this way.

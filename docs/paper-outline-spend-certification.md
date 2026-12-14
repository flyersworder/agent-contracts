# Paper outline: spend certification for agent benchmark comparisons

Draft, 2026-12-14. For discussion, not committed.

**Working title:** *Within Budget? Certifying Agent Benchmark Comparisons from
Recorded Data*

**Plan:** an arXiv preprint in mid-January 2027, then the ECAI 2027 main track.

## Venue: ECAI 2027 main track

Checked against the official call (ecai2027.org/calls/main-track.html) on
2026-12-14.

- **Where and when:** Athens, 2–7 October 2027. Open-access proceedings.
- **Dates (23:59 AoE):**
  - 14 Feb: submission site opens
  - 26 Apr: abstract, with the final author list
  - 30 Apr: full paper
  - 11 Jun: phase 1 notification
  - 26–30 Jun: author response
  - 16 Jul: final notification
- **Format:** 7 pages of main text, plus 2 pages for references and ethics, in
  the ECAI 2027 LaTeX template (not yet published). Supplementary material up
  to 50 MB, anonymised.
- **Review:** double-blind, in two phases. Reciprocal reviewing applies: check
  the terms before 26 April.
- **Preprints are allowed:** "Preprints … do not by themselves make a
  submission ineligible."
- **No concurrent submission** to another archival venue from 30 April to
  16 July. This rules out NeurIPS 2027 Datasets & Benchmarks in the same cycle.
- **At most 5 papers per author, 3 as lead author.**
- **Fit:** ECAI 2027's special focus on Responsible AI covers the "evaluation,
  and governance" of accountable AI systems. PAIS (single-blind, for deployed
  applications) fits less well.
- **Anonymisation:** the submission must not name `ai-agent-contracts` or link
  our repository. Use an anonymised code link for review. The arXiv version
  keeps the names.

## Core claim

Agent benchmark comparisons rest on budget claims ("same limit", "within the
time limit", "matched tokens"), and nobody checks them against what the runs
recorded. Validating configuration fields repeats the misreadings it is meant
to catch. Certifying from the recorded data catches them, costs nothing (no
reruns), and can change a ranking.

## Contributions

1. **What a spend certificate means.**
   - Three verdicts: certified, violated, unverifiable.
   - The rules that make "certified" mean "within budget":
     - not recorded is never zero;
     - late stops are violations;
     - timestamps without a timezone make time unverifiable;
     - the grant comes from the harness's own formula;
     - per-tool checks need recorded purchases.
2. **The method.**
   - Per-run checks against the applied grant.
   - Multi-node runs replayed through a delegation graph, so budget
     conservation is checked locally at every node.
   - Comparison outputs C1–C7, among them the stop-sensitivity bound, the
     concentration of a lead, and re-scoring under the standard grant.
3. **The tool.** `ai-agent-contracts` 0.6.x, open source:
   - a generic JSONL record format;
   - adapters for each benchmark;
   - input digests, so a certificate is reproducible.
4. **An audit of three benchmarks.** See below.
5. **Recommendations for benchmark maintainers:**
   - validate the limit actually applied, not each config field;
   - record timezone-aware timestamps, per-node and per-tool spend, and stops;
   - publish a certificate with the results.

## Case studies (all from existing records, no new agent runs)

Page budget (7 pages): Terminal-Bench gets the most space, DABStep a short
section, the chamber corpus a paragraph. Details go in the supplementary
material.

| Benchmark | Scale | What certification shows |
|---|---|---|
| Terminal-Bench 2.0 | 14 public submissions, 445 trials each (6,230) | The validator checks `timeout_multiplier` but not `agent_timeout_multiplier`. The #1 entry ran at 9× agent time and 5× setup time, the only submission with a non-standard multiplier. 69 of its trials ran past the standard limit and 57 of those were solved; re-scored at the standard limit it drops from rank 1 (0.8315) to rank 8 (0.7011), below 7 entries. Terminus-KIRA: 5 violations (3 with no stop recorded, 2 stopped late); its score drops 0.7472 to 0.7404, with no rank change. **Three** entries (ranked 6, 8 and 11) are entirely unverifiable on time: their timestamps have no timezone (MAYA 418, Droid 445, Crux 430 trials) or are missing. |
| DABStep | 6,419 runs, 4 models × 4 arms | 6,414 certified, 5 unverifiable (3 share a trace file with a later attempt; 2 have only a lower bound that sits within the limit). The verdicts are clean, but a headline contrast is fragile: for DeepSeek, `contract` leads `manual_prompt` by 9.3 pp, yet counting stopped tasks against it gives a worst case of −3.6 pp (−10/279), so the lead can reverse. 22 of its 27-task net lead comes from tasks where an agent was stopped (C4, 283 shared tasks). |
| Causal-chamber corpus | 300 wind-tunnel fan-in cells; 160 light-tunnel team cells | Wind tunnel: 107 violated, exactly the cells whose tokens exceed their grant; 193 unverifiable, which the run-time check certified only through a reconstructed per-scout split. Light tunnel (k=30, team arms only): DeepSeek team 1 violated + 29 unverifiable, the other 130 unverifiable. Per-scout tool use was charged at run time but never recorded, which is a recording recommendation in itself. |

Every figure in this table was verified on 2026-12-14 (log at the end).

A fourth benchmark is out of scope for the preprint. Add one for ECAI only if
it is cheap by March.

## Related work (to collect and verify)

- **Matched-budget comparisons that assume rather than check the match:**
  Kim et al., *Nat. Mach. Intell.* 2026; Tran & Kiela, arXiv 2604.02460.
  Notes are in `docs/related-work/`.
- **Checking agent claims against records:** Yang et al., arXiv 2611.25760.
- Agent-benchmark rigour checklists and cost-aware leaderboards: to search
  and read before citing.
- **Contracts and delegation:** our whitepaper §4.6 and the COINE 2026 paper.
  These are self-citations: anonymise them in the ECAI version.

## Ethics and timing

- **The maintainers are already informed:** Harbor issue #4818 (public, names
  no submission).
- **Give Harbor about two weeks to reply before the preprint goes up.** The #1
  entry is identifiable from the public leaderboard however we phrase it.
- **Framing:** present findings as harness facts, not misconduct. Both
  Terminal-Bench findings had mechanical explanations.
- **AAMAS overlap:** the chamber data is one case study among several, and the
  contribution (certification) is separate from the AAMAS paper's
  (topologies). Do not let the preprint de-anonymise the AAMAS paper while it
  is under review.

## Threats to validity

- An adapter can derive the wrong grant. Mitigations: the grant formula read
  from the harness source, and the old pilot predicate reproduced exactly.
- Only recorded data can be checked; unverifiable verdicts are reported, never
  hidden.
- The tolerance choices, stated per benchmark.

## Timeline

| When | What |
|---|---|
| Week of 14 Dec | Verify every number against the code (log below) |
| Weeks 1–2 of the draft | Method, case studies, intro, related work, figures |
| Week 3 | Your review; Harbor's reply |
| Mid-January | arXiv preprint |
| February–April | 7-page anonymised ECAI version; supplementary material; anonymised code link |
| 26 / 30 April | ECAI abstract and paper |

## Open decisions

1. The authors (final on 26 April).
2. Whether to name Terminal-Bench submissions, depending on Harbor's reply.

## Number verification log

Verified 2026-12-14 on v0.6.1 (main at `9a1c34c`). Opt-in tests: 7 passed
(Harbor, DABStep, chamber). Every figure was also printed directly from
`certify_runs` / `compare_arms` / `legacy()` by
`evaluation/spend_certification/paper_figures.py`; its docstring has the
command that regenerates them all.

| Claim | Result | Status |
|---|---|---|
| TB: 14 submissions × 445 trials | 6,230 records, 14 arms | ✓ |
| TB: #1 entry at 9× agent, 5× setup; the only non-standard submission | all 446 of its configs (1 job + 445 trial); across all 6,176 job and trial configs no other arm sets a multiplier other than 1.0 or a timeout override or cap; R7 (applied ≠ standard grant) fires on its 445 trials and on no other trial | ✓ |
| TB: 69 trials past the standard limit, 57 solved | legacy `beyond_standard` 69; C5 standard re-scored 57 | ✓ |
| TB: "82.0%" for the #1 entry | 365/445 from the pilot report, **not** the certification score (0.8315 = per-task mean over scored trials) | ✗ mixed scorings: use one |
| TB: standard re-score 0.7011, rank 8 | C5 `standard`: 0.7011, rank 8; the pilot report said rank 7 | ✓ (cite 8) |
| TB: KIRA 5 violations (3 no stop, 2 late) | pinned by the opt-in test | ✓ |
| TB: "one entry entirely unverifiable on time" | **three**: MAYA, Droid, Crux | ✗ corrected |
| DABStep: 6,416 runs | **6,419** records | ✗ corrected |
| DABStep: 6,414 certified, 5 unverifiable | ✓; reasons: 3 ingestion issues, 2 lower bounds | ✓ |
| DABStep: C3 / C4 for DeepSeek vs `manual_prompt` | gap 0.0932, bound_gap −10/279 = −3.6 pp; C4 22/27 on 283 shared tasks | ✓ (reading above) |
| Chamber WT: 107 violated / 193 unverifiable of 300 | pinned by the opt-in test | ✓ |
| Chamber LT: "230 cells" | 230 is the paper table's total; **160** are team cells with a delegation graph | ✗ corrected |

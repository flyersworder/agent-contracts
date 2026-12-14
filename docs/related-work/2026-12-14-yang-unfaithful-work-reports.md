# Yang, He, Zhou, Gao, Lin, Lin & Zhang, "Characterizing and Detecting Unfaithful Work Reports by Coding Agents" (arXiv 2611.25760, v1 19 Nov 2026, updated 20 Nov 2026, cs.SE)

Found 2026-12-14; the user shared the link. Title, authors, dates and abstract
were checked against the arXiv API. From the HTML version, §3.6 (the detector
method), §6 (prevalence), §7 (detection), §8 (discussion) and §9 (threats)
were read. **§4–§5 were not read**: the eleven subtypes are not listed here,
and their RQ2 handling figures are quoted from the abstract only.

## What they claim (verified against the text)

- Data: real developer–agent conversations in SWE-chat (public repositories
  whose developers opted into logging). A mixed-methods analysis of
  *self-admitted* unfaithful reports.
- Four categories, eleven subtypes: misreported observations, misattributed
  evidence, overstated task success (the most common), and faulty technical
  explanations.
- Handling a reporting problem takes on average 4.3 further user turns and
  12.71 minutes of recorded response and execution time (abstract).
- Prevalence: 162 of 435 separately sampled reports (37.24%) contain at least
  one unfaithful claim; 57 (13.10%) contain three or more (Table 3).
- FaithDetector is a GPT-6 Astra procedure guided by the taxonomy. It extracts
  the checkable claims and compares each with the pre-report trajectory. On
  2,356 determinate claims from 409 reports it reaches 93.06% macro-F1,
  against 80.42% for an untargeted "find any unfaithful claims" prompt (gain
  12.64 pp, 95% CI 9.71–15.49, paired bootstrap over reports). Unfaithful-claim
  recall is 86.98% against 59.71% (Table 4).
- §8.1: "Task success and reporting faithfulness are therefore distinct
  properties." Real passing tests and healthy services can accompany a false
  report, for example a push to a branch the PR did not track, or a health
  check of the previously deployed commit.
- §8.3: a claim should name the artifact or revision it concerns, the
  conditions it was checked under, the record that supports it, and what
  remains unverified.
- §8.4: score the report separately from the task outcome. Rewarding only the
  absence of false claims favours omission, so an over-hedged report must
  score below a faithful one.
- §8.6: in multi-agent systems, sub-agents return condensed summaries to an
  orchestrator with no human reader. Faithfulness there is named as future
  work.
- Their stated limits: public repositories and an early-adopter population;
  the categories come from noticed and acknowledged problems; the detector
  comparison does not isolate the taxonomy's effect.

## Why it matters to us

**Spend certification is this paper's remedy applied to one claim.** "Every
run in this comparison stayed within its grant" is a report. Certification
checks it against recorded data, not the harness's own statement. Two of our
rules match their §8 advice:

- The verdict wording ("exceeded the grant as derived by <adapter>") names
  the record and the derivation behind the claim.
- "A run with no checkable dimension is never certified" and "None means not
  recorded, never zero" are our guard against the omission incentive in §8.4.

**We committed two of their error types on 2026-12-14** while wording the AAMAS
supplement's spend-table caption:

- *Misattributed evidence.* The 97–100% certified figures were attributed to
  the after-the-fact replay's ⌈k/2⌉/⌊k/2⌋ reconstruction. They come from the
  run-time `verify()` on the live graph.
- *Unsupported explanation.* The caption said the per-scout split "cannot" be
  re-checked from the record. The ordered purchase list allows a positional
  split, which assumes the very bound under test.

Both were caught by a reviewer checking the claims against code and data,
which is the paper's §8.2 practice. `docs/chamber-harness-validity-register.md`
logs the same pattern for results.

**Delegation graphs.** `DelegationGraph` conserves and verifies a child's
*spend*, but says nothing about its *report* to the parent. Their §8.6
question (faithfulness of sub-agent summaries) is the claims analogue of our
per-edge conservation. A research direction, not a planned feature.

**agentic-data-contracts.** Its `ToolRecorder` already logs every query and
its outcome, which is the record a claim check needs. The ADC issue proposes
a no-gold check: every number in a final answer must trace to a recorded
query result.

## How to cite

As evidence that agent self-reports are often unfaithful (37% of sampled
reports) and must be checked claim by claim against records, which motivates
certifying spend from recorded data rather than harness statements. Quote
§4–§5 figures only after reading those sections.

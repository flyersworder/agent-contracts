# Related work notes

Index of the verified reading notes in this folder, moved verbatim from the References section of `claude.md` on 2026-12-14.

- **Related work notes**: `docs/related-work/` — verified reading notes on external
  papers/posts. `2026-08-13-anthropic-multiagent-patterns.md` supplies M7 §1's
  motivating citation (a 12.7x multiagent 'win' on 4.2x the tokens that the authors
  themselves reduce to 'comparable' once scope is matched).
  `2026-08-27-google-antigravity-teamwork.md` supplies the **sharper second
  instance**: Google's Teamwork post attributes +3.3 points on TCSBench to
  orchestration *across a change of model* (3.6→3.7 Flash), and its agent count
  is decided at runtime ("Agent count and team structure can shift mid-run"), so
  **no per-condition budget can be quoted even in principle** — Anthropic's were
  unmatched but stated. It also supplies the **verifier foil** that scopes our
  top threat: every Antigravity headline sits on a cheap automatic verifier
  (Lean, lockstep Spike co-simulation, a benchmark) and ours has none, so
  "partitioning pays with headroom OR with a cheap verifier" is a stated scope
  condition rather than a concession. **Each file quarantines
  figures that could not be confirmed against source text** — a summarising fetch
  invents plausible numbers for quantities that exist only as chart axes. On the
  Antigravity page the summariser's numbers were all correct and it dropped a
  *scope qualifier* instead (attributing the seven problems to Flash when they
  are 3.1 Pro results of which three reproduce) — the failure is not
  deterministic, so being right once is not grounds for trusting it. That page
  is also gzip served under an `.html` name: `gunzip -c` before parsing.
  `2026-09-12-google-scaling-agent-systems.md` (Kim et al., published as
  "Capable language models can outgrow the benefits of collaboration",
  *Nat. Mach. Intell.* 8:1157–1172, 2026 — cite that, not arXiv
  2512.08296) is the **closest contemporaneous result**: under matched
  **reasoning-token** budgets and tool access (NOT total tokens — the
  arXiv wording, corrected 2026-09-17 against the published text) across
  six benchmarks, multi-agent coordination degrades sequential tasks by
  39–70 % — our sign, independently. Cite it; then
  say where ours differs: budgets contract-certified not assumed (H-C
  fails 35 % even when matched by design), the mechanism on our task is
  redundancy + a coverage plateau, NOT their information fragmentation /
  coordination tax (their words; "budget fragmentation" was our paraphrase)
  (`one_shot` ties the loop), and their 260 configurations are single
  passes with no repeat runs. The blog's 180 / four benchmarks / R² 0.513
  are v1 figures; quote the paper's 260 / six / 0.373.
  `2026-09-13-tran-kiela-equal-thinking-budgets.md` (arXiv 2604.02460) is
  the **second** independent matched-budget result with our sign — thinking
  tokens held constant, single agent matches or beats every team, and
  API-level budget controls carry artefacts (our §25/§32 from the other
  side). Two kinds of denominator (reasoning tokens in both prior studies,
  certified experiments here), one sign; three mechanisms offered (fragmentation, context
  utilisation, duplicated coverage) — `one_shot` tying the loop rules the
  first two out on OUR task, say no more than that.
  `2026-09-13-causalab-interactive-causal-discovery.md` (arXiv 2605.26029)
  is the closest published TASK: an LLM agent intervenes under a budget on
  a sampled SCM and is scored on the recovered mechanism. Cite it as the
  causal-discovery benchmark our coordination benchmark is not. Both notes
  are abstract-level only; read the bodies before quoting a number.

- `2026-12-14-yang-unfaithful-work-reports.md` (arXiv 2611.25760): coding
  agents' work reports carry at least one unfaithful claim in 37% of sampled
  reports, and the remedy is checking each claim against the records. Spend
  certification is that remedy for budget claims. Cite it as motivation for
  certifying from recorded data; §4–§5 not yet read.

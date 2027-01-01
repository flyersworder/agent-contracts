# Agent Contracts Project Memory

**Agent Contracts** is a formal framework for governing autonomous AI agents through explicit resource constraints and temporal boundaries, with a Causal Chamber research pillar (AAMAS 2027) built on top of it.

- **Repository**: https://github.com/flyersworder/agent-contracts
- **Package**: `ai-agent-contracts` on PyPI, version 0.6.1
- **Python**: >=3.12; **package manager**: uv; src-layout
- **Status**: Production-ready, v0.6.1; 2714 tests passing / 10 skipped, 94% coverage.

## Commands

```bash
uv sync --all-extras
uv run pytest -q
uv run mypy --strict --ignore-missing-imports src/agent_contracts/
uv run pre-commit run --all-files   # ruff, mypy, markdownlint
```

- **Base-install isolation.** Certification and `core/` must import with no optional extras
  and open no socket. `tests/test_import_isolation.py` checks this in subprocesses that
  block `socket.connect`; run `uv run pytest tests/test_import_isolation.py -q`. To check a
  true base install, run it in an environment synced without `--all-extras` (`uv sync`).
- **Opt-in real-data tests** (skipped unless the env vars are set):
  - `TBENCH_DATA` + `TBENCH_TIMEOUTS`: `tests/evaluation/test_spend_cert_harbor.py`
  - `DABSTEP_RESULTS`: `tests/evaluation/test_spend_cert_dabstep.py`
  - `CHAMBER_ARCHIVE`: `tests/evaluation/test_spend_cert_chamber.py`
- **Chamber sweep**: `python -m evaluation.chamber_pipeline.run_experiment ...`. Flags, the
  VPS (`173.212.217.40`) tmux command and rsync pull are in "Running a sweep" below.
- **Git**: this file is tracked as lowercase `claude.md`; `git add CLAUDE.md` exits 0 and
  stages nothing on macOS.

## Architecture

```text
src/agent_contracts/
  core/            contract.py (C = I,O,S,R,T,Φ,Ψ), capabilities.py, skillspec.py,
                   monitor.py (usage tracking), enforcement.py, executor.py, wrapper.py,
                   tokens.py, prompts.py, planning.py, delegation.py (tree),
                   delegation_graph.py (DAG), resource_vector.py
  certification/   model.py, canonical.py (digests), checks.py, replay.py, population.py,
                   compare.py (C1-C7), records_io.py (JSONL format), render.py
  integrations/    litellm_wrapper.py, langchain.py, langgraph.py, google_adk.py,
                   claude_agent_sdk.py, causalchamber.py, _token_utils.py
  templates.py     pre-configured contract templates
evaluation/        research_pipeline/, code_review_pipeline/, strategy_modes/, good_enough/,
                   indeterminacy_evaluator.py,
                   chamber_pipeline/ (causal-chamber orchestrator, agents, scoring, analyzers,
                     rescore.py, recertify.py, checkpoint.py, run_experiment.py),
                   spend_certification/ (pilots; adapters/ harbor.py, dabstep.py, chamber.py)
benchmarks/        governance/, strategic/, langchain/, langgraph/, google_adk/,
                   research_agent/ (demos and validation), results/
tests/             core/, certification/, integrations/, evaluation/, benchmarks/, fixtures/,
                   test_import_isolation.py, test_templates.py
docs/              whitepaper.md, testing-strategy.md, spend-certification*.md,
                   chamber-results.md, chamber-harness-validity-register.md,
                   causal_chamber_validation_plan.md, related-work/, superpowers/specs/ and plans/,
                   project-history.md, dependency-notes.md
```

## Semantics that bite

### Per-Tool Limits
- Individual limits per tool name: `per_tool_limits={"web_search": 5}`
- Aggregate limit still applies: `tool_invocations=20`
- Enforcement priority: per-tool checked first, then aggregate
- Helper methods: `can_use_tool()`, `get_remaining_tool_calls()`
- Omitted key = unconstrained, NOT zero; grant explicit zeros when you mean zero.

### Delegation Graphs / Flow Conservation
**Value**: Budget conservation for multi-parent delegation (fan-in), which the
tree law double-counts

`ContractingCapability` models a **tree** — every child has exactly one parent.
`DelegationGraph` generalizes it to a **DAG** where budget flows along edges.
Invariant at every node: `in-flow ≥ own consumption + out-flow`. Local checks
imply the global bound `Σ C(v) ≤ B(root)` by telescoping (internal allocations
appear once as in-flow at the head and once as out-flow at the tail, so they
cancel) — meaning **no global lock and no central accountant**.

**Key semantics worth remembering** (all learned the hard way in review):
- **Control flow may cycle; budget flow must not.** A budget cycle lets a node
  refund its own ancestor and collapses the proof. Cycle-creating edges rejected.
- **Refunds are computed against ORIGINAL allocations, not live ones** — that is
  what makes releasing sibling edges order-independent. Live values make each
  sibling's refund depend on release order, which would break reproducibility.
- **Verification certifies `B(root) + Σ refunds`, not `B(root)`,** once a node is
  abandoned. Frozen pre-refund in-flow keeps an over-spent node flagged; the cost
  is that an abandoned node can consume up to its refund before detection.
- **Per-tool is conserved on BOTH paths** — granting is *prevented* at allocate
  time, consuming an undeclared tool is *detected* at verify time. No
  deny-by-default, so an omitted key = unconstrained, NOT zero. Grant explicit
  zeros when you mean zero.
- **The monitor enforces `consumed ≤ in_flow` only.** The `+ out_flow` term has no
  node-local analogue and is verify()'s job alone.
- **Precision scope (v0.6.0): cost is IEEE-754 double plus the absolute 1e-9
  epsilon.** Cost and time INPUTS must be binary64-representable (a float, or
  an int with `abs <= 2**53`); arithmetic results are built under
  `_arithmetic_result()` and never checked, so core matches 418714d on
  representable inputs. A sum of k cost terms (in-flow, out-flow, `used +
  allocated`, `consumed + out_flow`) can round by up to about
  `(k - 1) * 2**-53` times the sum of their magnitudes; a node decision
  compares two such sums with `limit + eps`, so its slack is both bounds
  combined on top of the epsilon (about 9e-10 at $1,000,000 with five terms
  per side, roughly the epsilon again). Certification's run-boundary sums are
  exact for all operands; its floor check and time comparison are exact when
  an int takes part and follow float semantics for all-float operands. Core
  deliberately stays float.
- **Changes to the graph are thread-safe; reads are not.** `add_node`, `allocate`,
  `seal`, `release` and `abandon` hold a per-graph reentrant lock, since an unlocked
  `allocate` over-granted under threads. Recording usage needs no graph lock: each
  node's monitor guards itself. `verify()` and the other reads take no lock, so call
  them when no other thread is changing the graph.
- Reclaimed budget is not re-delegatable in v1.

**Files**:
- `core/delegation_graph.py` — `DelegationGraph`, `EdgeAllocation`, `GraphNode`,
  `FlowConservationError`, `CycleError`, `GraphLintError`
- `core/resource_vector.py` — `ResourceVector` (`None` = unbounded, never zero)
- `core/delegation.py` — **untouched**; equivalence verified by cross-validation test
- Whitepaper §4.6 for the proof and its scope

### Spend Certification
**Value**: After the fact, from recorded data alone, checks that every run in a
comparison stayed within the grant its harness applied, and how sensitive the
headline gap is to it. Spec:
`docs/spend-certification.md`.

- **Module**: `agent_contracts.certification` (`certify_runs`, `compare_arms`,
  `to_markdown`/`to_json`, static graph `replay` through `DelegationGraph`).
  Imports no integration and no network.
- **Adapters** (`evaluation/spend_certification/adapters/`, not shipped):
  `harbor`, `dabstep`, `chamber`. Each can emit its pilot's `legacy()` predicate;
  reconciliation figures are in that doc.
- **Paper reproduction** (`evaluation/spend_certification/paper_analysis/README.md`): where every
  input comes from, and the command behind each figure. Rankings use 14 Opus 4.6 submissions
  (`TBENCH_RANKED`); verdicts cover all 75.
- **Adapter-free entry point**: the generic JSONL record format,
  `docs/spend-certification-record-format.md` (`write_records`, `load_records`).
  A doc test loads its example, so the page cannot drift.
- **Decided semantics** (all of them cost something to learn):
  - **Late stops are violations**, labelled "stopped late". A certificate must
    mean *within budget*, and a cancellation-cooperating harness would otherwise
    earn a free pass.
  - **None means NOT RECORDED, never zero.** An unrecorded dimension is
    unverifiable; a run with no checkable dimension is never certified.
    A proven violation stands even when other dimensions are unverifiable.
  - **Only the duration matters, so two timezone-less timestamps are accepted**; one with
    and one without make time unverifiable. Reversed 2026-12-29: the old rule made
    every timezone-less trial unverifiable, so MAYA's 12 are violations again.
  - **Per-tool checks need RECORDED per-scout purchases.** The overlap identity
    does not identify the split, so chamber per-tool is unverifiable; the
    reconstruction survives only in `legacy()`.
  - C4 is computed **per pair** (intersection of the pair's tasks), not over
    the all-arm common set. C5(b) ignores stops (observable only).
- **Digest is an input identity, not a type check**: `9.0` and `"9.0"` hash the
  same. The report digest (`inputs_digest`) covers records AND issues;
  `records_digest` covers records only. Verify a report by re-computation.
- Verdict wording says "exceeded the grant as derived by <adapter>", never
  "overran", until a human confirms a cause.
- Opt-in full-data tests read `DABSTEP_RESULTS`, `TBENCH_DATA` with
  `TBENCH_TIMEOUTS`, and `CHAMBER_ARCHIVE`.
- Follow-up, not built: emitting records natively from `ResourceMonitor` /
  `DelegationGraph`.

## Operational rules (chamber pillar)

Rules only. **Every measurement that produced them is in
`docs/chamber-results.md`; every harness defect is in
`docs/chamber-harness-validity-register.md`.** Read the register before
trusting any number.

### Running a sweep

- **`socket.setdefaulttimeout(30)` at `run_experiment.py` module load is
  load-bearing** — without it `litellm.completion(timeout=N)` never reaches the
  SSL socket and a stuck call hangs the process forever.
- **Never use `with ThreadPoolExecutor(...)` for cell timeouts.** `__exit__`
  calls `shutdown(wait=True)` and blocks on a worker stuck in a non-cancellable
  C call. Use a daemon `threading.Thread` + `join(timeout)` and let it leak.
- **Size `max_tokens` against the WORST call in a loop, not the first.**
  Reasoning grows with the prompt, and the prompt grows one spent-experiment
  line per step. Mis-sized twice (200, then 2048). Selection, reconcile and
  negotiate are all 32768; `llm_only`'s adjacency is 32768. A cap is a ceiling,
  not a reservation — generosity is free.
- **Pin `reasoning.effort` on every call.** Endpoint defaults diverge 130x;
  pinned they land at 0-163 (`low`) and 1,605-2,450 (`high`). **When probing,
  replicate the production call path** or the most dramatic number will be an
  artifact of what you omitted.
- **Re-probe provider order before any multi-hour sweep** — per-provider
  throughput and price drift day to day, and precision drifts per
  (provider, model). `PROVIDER_PRECISION_BY_MODEL` must be keyed by both.
- **Never schedule arms in blocks of time.** `iter_sweep_cells` interleaves
  (`2c7c598`); the old `for spec: for seed:` put each arm in its own window, so
  provider drift landed on one arm and no post-hoc analysis recovers it.
- **Re-measure cell cost before estimating any sweep's wall time**, and estimate
  from the ARM'S OWN call count. Never reuse yesterday's figure.
- **The JSONL sidecar is the only thing between you and a lost overnight run.**
  Parquet flushes at sweep end; re-running the same `--out` skips done cells.
- **Size workers by END-of-run memory, not the launch reading** — per-worker
  memory grows over a run. `rescore.py` has no checkpoint, so add a per-design
  sidecar before any pass longer than a few hours.
- Flags: `--max-workers` (process-parallel), `--model`, `--selection-effort`
  (env-carried, recorded per cell), `--cell-timeout-seconds`, `--no-resume`.
- **VPS** `173.212.217.40`: `ssh root@173.212.217.40 'cd /root/agent-contracts
  && export PATH="$HOME/.local/bin:$PATH" && tmux new -d -s pilot "uv run python
  -m evaluation.chamber_pipeline.run_experiment ... > runs/x.log 2>&1"'`;
  pull with `rsync -av root@173.212.217.40:/root/agent-contracts/runs/ ./runs-vps/`.

### Before trusting a contrast

- **Never pool rows whose `blas_backend` differs.** macOS/Accelerate and
  Linux/OpenBLAS produce different graphs from byte-identical inputs; PC turns a
  1e-10 divergence into a structural one. Run every arm of a comparison on one
  machine. (Gone at the DESIGN level: 2,202/2,207 nine-seed design means agree.)
  **This binds hardest when a NEW probe is set against a CORPUS number** — the
  probe is local, the corpus is the VPS, and the 0.055 cross-backend gap is
  larger than most effects. Re-score the comparator's recorded designs beside
  the probe's; it costs $0 and needs no LLM call. Caught this way in the
  System-One probe, where a reported −0.045 became −0.039 / −0.060.
- **Report every arm contrast at BOTH row caps and BOTH metrics** (directed and
  skeleton). 10 of 39 headline verdicts flip with the cap on directed F1.
- **Never quote an absolute LLM-arm F1 without the core-20 figure and the
  selection effort beside it.** Core-20 is LT-only.
- **Use the unequal-n MDE form** `2.8 * pooled_sd * sqrt(1/n_a + 1/n_b)`.
  Substituting `min(n_a, n_b)` inflates it 1.23x and flips verdicts. Clustering
  by design breaks equal-n, so coverage arms always hit this.
- **Cluster by distinct design before computing anything**, and put
  distinct-selection counts in every results table. A single-call arm re-picks:
  6 distinct designs across 30 cells at LT k=30.
- **Pre-flight the design pool with MEAN PAIRWISE OVERLAP against the pigeonhole
  floor `max(0, 2k-M)/k`, not the distinct-design count** — the count misses
  designs that differ by one entry. Costs no PC run and no LLM call; compute it
  when the designs exist, before any F1 does.
- **Report equivalences with their bound and their power, never as nulls.**
  Most of the MDE is PC noise, not arm variability: identical selections would
  still give MDE 0.031 (LT k=30, n=30).
- **Key a pre-registered decision rule on the INTERVAL** (contains prediction /
  excludes zero), never on a significance threshold — a threshold branch can
  fire while the estimate matches the prediction to 0.001.
- **Only an independent replication at pre-specified n buys power.** Neither
  bootstrapping nor more PC seeds does; both were measured.
- **Re-score offline before believing a contrast** (`rescore.py`, `$0`). Key the
  work by the ORDERED buy — pooling concatenates in sequence, so `[a,b]` and
  `[b,a]` score differently. A frame without `design_key` predates the fix.
- **Never read a shape off a partial sweep**, and **never pool across a regime
  change** without checking arm means agree. A pinned model id does not pin the
  computation: DeepSeek changed reasoning 2.4x mid-sweep under an unchanged
  model string.
- **A resolved n=30 verdict the paper rests on gets re-run on another day with
  its comparator** before it is written as resolved.
- **Check a cross-sweep contrast against a SECOND same-setting day** before
  buying a same-day replication.
- **Do not reuse one vendor's MDEs for another** — reasoning length is a
  variance multiplier. Measure each arm's sd in the replication.
- **Filter an archived probe on its parse-success column before averaging.**
  Prior-elicitation Parquets retain unparsed draws, and an empty response
  scores an identical value every time, so a naive mean pools non-measurements
  and can reverse the conclusion.

### Designing an arm or a probe

- **Verify the consumer before calling something a blocker for it.** The chamber
  pipeline calls `litellm.completion` directly via its own `_CountingLLM` and
  never touches a `ResourceMonitor`.
- **Reconstruct what a prompt fix renders on REAL cells offline before buying a
  sweep on it.** A unit test and one hand-picked cell are not evidence.
- **A prompt transplanted across API SHAPES is a defect, not a tuning
  difference** — leaving a required field null on a typed-decision API cost
  0.047 F1 at 300 rows and 0.076 at 1500, and it grows with rows. Chat-to-chat
  transplants have no analogue of this.
- **Tabulate per-entry buy rates BEFORE writing "composition shift."** Three
  cap-flips were each explained by ONE menu entry.
- **Before charging a menu entry against a budget, check that every arm's prompt
  can name it.** The observational baseline was charged while most prompts could
  not nominate it; granting it turned four resolved verdicts into ties.
- **Tabulate per-experiment means of uncontrolled sensors and timestamps before
  pooling any released dataset** — six WT entries were recorded on a different
  day 2.3 kPa apart.
- **Grant explicit per-tool zeros.** An omitted key means *unconstrained*, not
  zero, and `_require_per_tool_propagation` short-circuits on `granted == 0`, so
  a zero on an unknown key raises nothing. The keys are `"intervene"` and
  `"observe"`.
- **Classifier guards must test EXCLUSIVITY, not correctness** — assert exactly
  one rule matches each input and that no marker is a substring of another.
- **Where design diversity is needed, shuffle the menu order per seed.** Pinning
  temperature is a dead end: temperature 0.0 is itself nondeterministic here,
  and unset/1.0/0.0 are indistinguishable in diversity. Reproducibility exists
  at the level of ARM MEANS over n seeds, never at the cell.
- **Put both directions of a probability comparison in the SAME request** —
  across calls, per-call variation swamps the effect and manufactures a null.
- **A voided verdict may be recoverable — check before buying a re-run.**
  `verify()` is a pure function of recorded per-node spend, so `recertify.py`
  rebuilds the graph and calls the REAL `verify()`. Valid only when the
  correction ENLARGES the grant.
- **Before asking whether a model can help, ask what the ORACLE looks like.** A
  computable oracle leaves no room; a lexical oracle means any help is leakage.

### Open harness items

- `MENU_SIZES` vs `available_experiments()` consistency assert — open.
- An integration test that hits one real LLM call — open.
- Rung-4 negotiation parser reads restatement as claim (spec §11) — open;
  needs answer/restatement separation, not filtering.
- `overlap_frac` is structurally 0.0 for rung 4 — state as a scope limit.
- `ResourceConstraints.iterations` is honored only by Google ADK and Claude
  Agent SDK; LiteLLM, LangChain and LangGraph neither track nor enforce it.

## Harness lessons that changed a result

Every defect, with its measurement, is in
`docs/chamber-harness-validity-register.md` (forty-two entries). The transferable
shape of them:

- **A scaffold failure rate that varies with the experiment's x-axis makes the
  curve measure the harness.** `_SELECTION_MAX_TOKENS` truncated 0% of
  selections at k=6 and ~43% at k=30, because reasoning tracks history length —
  so "LLM selection stops helping as budget grows" was the cap. Instrument the
  degradation paths and record them per cell.
- **A "provisional until measured" gate is only as good as the measurement's
  FEASIBILITY.** WT `team` ran 300 cells reporting `conservation_certified =
  None` because the constant was never isolated there: the gate silently deleted
  a number rather than protecting one.
- **Passing tests are not sufficient evidence for an integration.** Every
  integration wraps its SDK import in `try/except ImportError` that stubs to
  `Any`, so the suite stays green with an SDK completely broken. Confirm the
  `*_AVAILABLE` flags at runtime.
- **Only inspecting the RESOLVED ARTIFACTS catches a silent dependency move** —
  neither `google-adk` 1.x→2.x nor a disappearing platform wheel changes a
  requirement string.
- **Test-integrity: never classify on a value that two cases can share.** Call
  kinds keyed on `max_tokens` broke the moment two caps matched; menu-size
  thresholds broke at zero margin. Key on prompt markers and assert exclusivity.
- **`UP042` (`class X(str, Enum)` → `StrEnum`) is not cosmetic** — a `str`+`Enum`
  mixin renders `"X.A"` under `str()`, `StrEnum` renders `"a"`. Safe only where
  every stringification goes through `.value`.
- **Keep pre-commit and CI on the same linter version**; skew hides new rules.

## Dependency rules

Detail and the incidents behind each rule: `docs/dependency-notes.md`.

- **Inspect the RESOLVED lock, not the requirement strings.** A silent transitive major
  (`google-adk` 1.x to 2.x) or a lost platform wheel changes no requirement string.
- **A green suite and `*_AVAILABLE` flags prove little.** Every integration stubs its SDK to
  `Any` on `ImportError`; the package-level flags are `True` whenever the wrapper imports.
  Check the defining-module flags and the exact symbols each `try:` block imports.
- **`UP042` (`str`, `Enum` to `StrEnum`) is not cosmetic**: the string rendering changes.
- **Keep pre-commit and CI on one ruff version**; recheck whenever the ruff dev pin moves.
- **`ruff-format` is limited to python/pyi** (`types_or`); 0.17 would reflow Markdown fences.
- **`causalchamber` makes an HTTP request at import time**, so `import agent_contracts`
  fails offline whenever the `chambers` extra is installed. Import first, then block sockets.
- **Floors sit at the tested major.minor; no ceilings.** A silent major jump stays possible.
- **httpx and httpx2 coexist** (different import namespaces, no collision) until litellm
  and the rest of the stack finish crossing over.

## Chamber results

Results: `docs/chamber-results.md`. Harness defects: `docs/chamber-harness-validity-register.md`
(read it before trusting any number). The standing headlines (verbatim bullets) are archived in
`docs/project-history.md`; each has its detail, scope and caveats in the results doc.

Corpus as of 2026-09-20: **two chambers, four models, 19,384+ cells, ~$158.65,
zero errored cells.**

## Next steps

- AAMAS 2027 submitted; rebuttal phase (`paper/aamas2027/`, its own private repo).
- **Optional, post-deadline:** the LT budget ends; a distinct-design / overlap guard in the
  analyzer (fires only on `one_shot`, which is already re-analysed, so it changes nothing
  retroactively); a System-One judge inside `evaluation/indeterminacy_evaluator.py`'s ensemble.
- **Other tracks (independent):** AutoGen and CrewAI integrations; audit dashboards, policy
  management UI, cost attribution; **OR/optimization ideas** in
  `docs/or_optimization_research_ideas.md`.
- **Spend certification follow-up:** emit records natively from `ResourceMonitor` / `DelegationGraph`.
- Open harness items are listed under "Open harness items" above.

## References

- `docs/whitepaper.md`: theoretical foundation (§4.6 delegation graph proof)
- `docs/testing-strategy.md`: test plan
- `docs/causal_chamber_validation_plan.md`: causal chamber plan (M4/M5/M6)
- `docs/superpowers/specs/2026-08-29-m7-mechanism-and-missing-arms.md`: M7 plan, §8 is current
- `docs/or_optimization_research_ideas.md`: OR/optimization backlog
- `docs/related-work/README.md`: index of verified reading notes on external work
- `docs/project-history.md`: old status log, framework history, superseded sections
- `docs/dependency-notes.md`: dated dependency incident write-ups
- `docs/spend-certification.md`: spend certification spec
- `docs/spend-certification-record-format.md`: generic JSONL record format
- Repository: https://github.com/flyersworder/agent-contracts

---

*Last updated: 2026-12-14 (claude.md slimmed; history moved to docs/project-history.md and docs/dependency-notes.md).*

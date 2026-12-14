# Project History

Moved from `claude.md` on 2026-12-14. This file is historical and not authoritative for current status: `claude.md` holds the rules and current state. Section text below is verbatim from the old `claude.md`.

The old tagline, verbatim:

This document tracks development progress and key decisions for the Agent Contracts framework.

## Project Overview

**Agent Contracts** is a formal framework for governing autonomous AI agents through explicit resource constraints and temporal boundaries.

- **Repository**: https://github.com/flyersworder/agent-contracts
- **Started**: November 1, 2025
- **Primary Developer**: qingye
- **AI Assistant**: Claude (Sonnet 4.5)


## Current Status: Production-Ready ✅

**Phase 1**: Core Framework (Nov 1) ✅
**Phase 2A**: Strategic Optimization (Nov 3) ✅
**Phase 2B**: Governance & Validation (Nov 5) ✅
**LangGraph**: Premium Multi-Agent (Nov 6) ✅
**Google ADK**: Google AI Integration (Nov 6) ✅
**SkillSpec**: agentskills.io Standard (Dec 23) ✅
**Per-Tool Limits**: Fine-grained resource control (Dec 23) ✅
**Indeterminacy Evaluator**: NeurIPS 2025 LLM-as-Judge (Dec 23) ✅
**Evaluation Pipelines**: Research & Code Review experiments (Dec 23) ✅
**Claude Agent SDK**: Anthropic-native integration (Mar 27) ✅
**PyPI Release**: Published as `ai-agent-contracts` (Mar 26) ✅

**Causal Chamber pillar** (AAMAS 2027 / ECAI 2027 extension):
- **M1**: Adapter scaffolding (May 6) ✅
- **M2**: Adapter implementation + scoring (May 6) ✅
- **M3a/b/c**: 5 baseline agents (Random, GreedyIG-lite, LLM-only, LLM+PC, Planner+Reasoner) (May 8) ✅
- **Per-tool conservation**: framework refactor for `ContractingCapability` (May 8) ✅
- **M4a/a.1**: Orchestrator + AgentSpec registry + CLI + analyzer (May 9) ✅
- **M4b smoke**: 45-cell LT smoke run (May 13) ✅ — exposed `llm_only` empty-graph bug
- **M4b post-smoke fix** (May 14, commit `ad96133`) ✅ — data-grounded `llm_only`
  via per-experiment per-node mean summary + `_ADJACENCY_MAX_TOKENS` 4096→32768.
  Verified k/M=1.00 single seed: SHD=27 (was 57), F1=0.76 (was 0), 54/57 edges
  recovered. **DeepSeek v4 Flash dominates the Pareto at high budget** when given
  the summary — rotates the §5.3 narrative (see plan).
- **M4b re-smoke + pilot**: Pending. Re-smoke = 45 cells (~2-3hr, ~$0.50) at
  3 seeds. Pilot = 450 cells (~24hr, ~$2 est.) at 30 seeds. Both require
  `--cell-timeout-seconds 1800` (was 600) because the adjacency call now reasons
  for up to 10min at k/M=1.00.
- **M4b cell-timeout root-cause fix** (May 15, commit `0d694cf`) ✅ — the
  pilot hung at 60/450 (and re-smoke hung at 30/45 yesterday) because
  `_invoke_with_timeout` used `with ThreadPoolExecutor(...) as exe:`. The
  context manager calls `shutdown(wait=True)` on exit, which blocks the main
  thread waiting for a worker stuck in a non-cancellable openssl SSL_read.
  `future.result(timeout=1800)` correctly raised TimeoutError *inside* the
  `with` block, but the exception couldn't escape because `__exit__` was
  wedged. Replaced with `threading.Thread(daemon=True)` + `worker.join(timeout)`;
  on timeout, raise and let the daemon thread leak. Now hangs are bounded
  at 1800s and the sweep advances. The earlier three fixes (socket timeout,
  max_tokens, provider rotation) were all real bugs but none would have
  fixed this hang on their own — the cell-timeout safety net was itself
  broken.
- **M4c checkpointing** (May 17, commit `856beb8`) ✅ — per-cell JSONL
  sidecar + resume-on-restart. Two pilot attempts (May 15 and 16-17) lost
  217+ ok-cells each when overnight stalls happened, because Parquet only
  flushes at sweep end. Added `evaluation/chamber_pipeline/checkpoint.py`
  (append_record_jsonl, read_records_jsonl, done_cell_keys, filter_done_cells,
  17 tests) and a new `--no-resume` CLI flag. `run_sweep` gains optional
  `skip_keys` for cell-level filtering. CLI writes one JSON line per cell to
  `<out>.jsonl` (POSIX-atomic small write), reads it on start to skip done
  cells, and consolidates JSONL → Parquet at sweep end. Validated via 4-phase
  smoke (fresh / resume-complete / resume-partial / collision); Option A
  collision policy refuses to clobber Parquet without sidecar.
- **M4b PILOT COMPLETE** (May 18, 20:44, commit base `4768945`) ✅
  - **450/450 cells, 442 ok, 8 timeouts** (1.8% error rate)
  - Wall time: **35h 33m** (Sun 09:18 → Mon 20:44)
  - All 8 errors are `planner_reasoner k=59` TimeoutErrors at 1800s — the
    cell-timeout safety net firing correctly on the most-LLM-call-intensive
    variant×budget combination (planner + reasoner + adjacency = 3 chained
    LLM calls). Sweep continued past each timeout instead of wedging.
  - **M4 acceptance criteria: ✓ PASS** (`analyze_results --check-m4-acceptance`):
    - All 5 variants' Pareto curves monotonic within 1.5σ noise
    - Random dominated by all 4 LLM variants at k/M ∈ {0.10, 0.51}
    - Random dominated by llm_only + llm_pc at k/M=1.00 (planner_reasoner
      falls out due to its 8 timeouts contaminating its mean)
  - **§5.3 narrative confirmed at 30 seeds** (was a single-seed hypothesis
    from May 14): **DeepSeek v4 Flash + data summary dominates the Pareto.**
    LLM-only at k/M=1.00: **SHD=26, F1=0.75**. Every other variant clusters
    at SHD≈53-57 / F1≈0.40-0.42. The gap is dramatic and consistent.
  - **"Delegation has measurable cost" finding**: planner_reasoner F1 stays
    essentially flat from k=0.51 (0.385) to k=1.00 (0.397) — unlike every
    other variant which gains substantially with budget. Combined with its
    8 timeouts at k=59, the most-delegated variant is both worse and less
    reliable at maximum budget. A paper-worthy operational observation.
  - Figures: `runs/m4-pilot-figs/pareto_shd.png`, `pareto_f1.png`.
  - Sidecar: `runs/m4-pilot.jsonl` (450 lines, kept for audit).

**Metrics**:
- **Tests**: 2375 passing / 10 skipped (chamber pillar ~250; delegation graphs ~150; spend certification ~470)
- **Coverage**: 81%+
- **Integrations**: LiteLLM, LangChain, LangGraph, Google ADK, Claude Agent SDK, **Causal Chambers**


## Core Framework (Phase 1)

### Implementation

| Component | File | Purpose |
|-----------|------|---------|
| Contract | `core/contract.py` | Core data structures (C = I, O, S, R, T, Φ, Ψ) |
| Monitor | `core/monitor.py` | Real-time resource tracking |
| Tokens | `core/tokens.py` | Token counting & cost estimation |
| Enforcement | `core/enforcement.py` | Constraint enforcement & callbacks |
| LiteLLM | `integrations/litellm_wrapper.py` | 100+ LLM providers |

### Key Design Decisions

1. **Immutable Constraints**: Frozen dataclasses prevent accidental modification
2. **Event-Driven**: Callbacks for observability without tight coupling
3. **Strict vs Lenient**: Support both hard enforcement and soft monitoring
4. **Context Managers**: Pythonic `with` statement support
5. **Type Safety**: Strict mypy checking throughout

## Integrations

### LiteLLM (100+ Providers)
- Direct LLM calls with automatic tracking
- Streaming support
- Built-in token counting

### LangChain (Baseline)
**Value**: Governance & compliance for simple chains
- Multi-call budget protection
- Audit trails for compliance
- Policy enforcement
- **Limitation**: Cannot prevent single expensive call (tokens unknown until after API)

### LangGraph (Premium) ⭐
**Value**: Critical for complex multi-agent workflows
- Cycle/loop protection (prevents runaway costs)
- Multi-agent budget sharing
- Parallel execution governance
- **Use Case**: Validation loops, retry logic, multi-agent coordination

### Google ADK (Latest)
**Value**: Native Google AI integration
- Gemini model support
- Google AI Studio integration
- Vertex AI support


## Recent Additions (December 2025)

### SkillSpec (agentskills.io Standard)
**Value**: Industry-standard skill definitions for reusable agent behaviors
- Full compliance with agentskills.io open standard (Microsoft, OpenAI, Cursor, etc.)
- SKILL.md import/export (`to_skill_md()`, `from_skill_md()`)
- Progressive disclosure (metadata ~100 tokens, full instructions on activation)
- Name validation: 1-64 chars, lowercase alphanumeric + hyphens
- Backward compatible: `list[str | SkillSpec]` union type

**Files**:
- `core/contract.py` - `SkillSpec` dataclass (lines 395-612)
- `core/contract.py` - `Capabilities.skills` updated to accept union type
- Helper methods: `get_skill()`, `has_skill()`, `skill_names`, `skill_specs`

### Per-Tool Limits
**Value**: Fine-grained control over individual tool usage
- Individual limits per tool name: `per_tool_limits={"web_search": 5}`
- Aggregate limit still applies: `tool_invocations=20`
- Enforcement priority: per-tool checked first, then aggregate
- Helper methods: `can_use_tool()`, `get_remaining_tool_calls()`

**Files**:
- `core/contract.py` - `ResourceConstraints.per_tool_limits: dict[str, int]`
- `core/monitor.py` - `ResourceUsage.tool_usage_by_name: dict[str, int]`
- `core/monitor.py` - Per-tool limit checking in `check_constraints()`


### Indeterminacy-Aware LLM-as-Judge (Dec 23) ⭐
**Value**: Robust quality evaluation accounting for rating ambiguity

Implements the NeurIPS 2025 framework from "Validating LLM-as-a-Judge Systems
under Rating Indeterminacy" (Guerdan et al.). Standard LLM-as-judge approaches
can select suboptimal judges up to 31% worse than optimal when rating tasks
have inherent ambiguity.

**Key Concepts**:
- **Response Set Elicitation**: Ask judges "select ALL ranges that reasonably apply"
  instead of forcing single choice
- **Multi-label Vector (ω)**: P(option_k is reasonable) for each rating option
- **Indeterminacy Signal**: Judge disagreement indicates genuine ambiguity, not noise
- **MSE(srs/srs)**: Recommended metric (30% better than Hit Rate under ambiguity)

**Components**:
- `ResponseSet`: Set of options a judge deems reasonable
- `MultiLabelScore`: Probability vector + point estimate + indeterminacy level
- `IndeterminacyAwareScore`: Full score with response sets for all dimensions
- `IndeterminacyAwareEvaluator`: Main evaluator class

**Metrics**:
- `mse_srs_srs()`: MSE between soft response set vectors
- `decision_consistency()`: Agreement on downstream decisions at threshold τ
- `prevalence_bias()`: Systematic over/underestimation vs reference

**Files**:
- `benchmarks/research_agent/indeterminacy_evaluator.py` - Full implementation
- `tests/benchmarks/test_indeterminacy_evaluator.py` - 33 tests

**Reference**: https://github.com/lguerdan/indeterminacy

### Evaluation Pipelines (Dec 23)
**Value**: Systematic comparison of CONTRACTED vs UNCONTRACTED execution

Two complementary evaluation experiments demonstrating Agent Contracts' governance value:

**1. Research Pipeline** (`evaluation/research_pipeline/`)
- Multi-agent report generation (Researcher → Analyzer → Reporter)
- 25 curated research topics across 5 categories
- Conservation law enforcement for budget delegation
- Success criteria: sections complete, word count, citations

**2. Code Review Pipeline** (`evaluation/code_review_pipeline/`)
- Coder ↔ Reviewer iterative loop (Gemini 2.0 Flash)
- 175 LiveCodeBench problems (post-Feb 2025, contamination-free)
- Iteration limits prevent runaway agent loops
- Per-agent token and LLM call tracking

**Key Metrics Collected**:
- Total tokens consumed (contracted vs uncontracted)
- Iteration counts (runaway prevention)
- Success rates by difficulty
- Conservation law compliance

**Usage**:
```bash
# Research pipeline
python -m evaluation.research_pipeline.run_experiment --quick

# Code review pipeline
python -m evaluation.code_review_pipeline.run_experiment --n-problems 10
```


## Validation & Benchmarks

### Governance Validation (Nov 2)
**N=20 statistical validation**

✅ **What It Provides**:
- 100% budget enforcement (8/8 tests)
- 100% organizational policy compliance
- Quality improvement under constraints (77→86→95)
- High predictability (CV < 10%)

❌ **What It Doesn't**:
- Variance reduction (both agents already predictable at temp=0)
- Cost optimization (provides governance, not reduction)

**Value Proposition**: Organizational control over AI resources, not individual optimization

### Quality Framework (Nov 4, Enhanced Dec 23)
- **Original Evaluator**: Gemini 2.5 Flash, CV=5.2% (exceeds SOTA 10-15%)
- **Known Limitation**: Bimodal behavior at high quality (Q>90)
- **New**: `IndeterminacyAwareEvaluator` implements NeurIPS 2025 framework
  - Response set elicitation captures rating ambiguity
  - MSE(srs/srs) metric is 30% better than Hit Rate under indeterminacy
  - Judge disagreement treated as signal, not noise
- **Status**: Both evaluators production-ready

### Strategic Modes (Nov 3)
**H2 Hypothesis Validated**: Contract modes enable quality-cost-time tradeoffs

- **URGENT**: 87% quality, 50% faster
- **ECONOMICAL**: 81% quality, 32% fewer tokens
- **BALANCED**: 85% quality, balanced resources

**Pareto frontier confirmed** - no mode dominates another

## Key Learnings

### Technical
1. **Budget-awareness should be adaptive**: Only add cognitive overhead when budget tight (>70%)
2. **Complexity = Value**: More complex workflows → higher governance value (LangGraph > LangChain)
3. **Limitations can be strengths**: Focus on governance over single-call prevention

### Scientific Process
1. **Empirical validation critical**: N=3 showed 50% variance reduction, N=20 showed opposite
2. **Update beliefs based on evidence**: Changed positioning from "optimization" to "governance"
3. **User feedback invaluable**: "What's the real benefit?" forced honest assessment

### Integration Strategy
1. **LiteLLM**: Universal baseline
2. **LangChain**: Completeness (baseline feature)
3. **LangGraph**: Where real value is (premium feature)
4. **Google ADK**: Native Google integration

## Critical Bug Fixes

### LangChain Enforcement (Nov 6)
Four critical bugs fixed that made multi-call protection non-functional:

1. **Enforcer Never Used**: Created but never called
2. **Separate Monitors**: Enforcer tracked different monitor than wrapper
3. **Wrong Event Type**: Filtered for "violation", enforcer emitted "constraint_violated"
4. **State Management**: Contract marked FULFILLED after first call, blocked subsequent tracking

**Impact**: Multi-call protection now works correctly - Demo 3 stops after first violation

### Testing
- 325 tests passing (15 skipped - optional LangChain dependency)
- All enforcement tests updated to expect ACTIVE state (cumulative tracking)


## Superseded sections

The File Structure tree, Development Infrastructure and Next Steps as they stood before the 2026-12-14 slim-down (stale; see `claude.md` for the current versions).

### File Structure

```
agent-contracts/
├── src/agent_contracts/
│   ├── core/                    # Core framework
│   │   ├── contract.py          # Contract definitions
│   │   ├── monitor.py           # Resource monitoring
│   │   ├── tokens.py            # Token counting
│   │   ├── enforcement.py       # Enforcement
│   │   ├── wrapper.py           # Contract wrapper
│   │   ├── prompts.py           # Budget-aware prompts
│   │   └── planning.py          # Strategic planning
│   └── integrations/            # Framework integrations
│       ├── litellm_wrapper.py   # LiteLLM
│       ├── langchain.py         # LangChain
│       ├── langgraph.py         # LangGraph
│       └── google_adk.py        # Google ADK
├── tests/                       # 609+ tests, 91% coverage
├── benchmarks/                  # Live demonstrations
│   ├── langchain/              # LangChain demos
│   ├── langgraph/              # LangGraph demos
│   ├── google_adk/             # Google ADK demos
│   ├── governance/             # Governance validation
│   └── research_agent/         # Research agent demos
├── evaluation/                  # Experimental evaluations
│   ├── research_pipeline/      # Multi-agent research experiment
│   └── code_review_pipeline/   # Coder↔Reviewer experiment
└── docs/
    ├── whitepaper.md           # Theoretical foundation
    └── testing-strategy.md     # Test plan
```

### Development Infrastructure

### Build System
- **Package Manager**: uv
- **Python**: >=3.12
- **Build**: src-layout for isolation

### Code Quality
- **Pre-commit Hooks**: ruff (lint/format), mypy (type check), markdownlint
- **Testing**: pytest with coverage tracking
- **CI**: All checks must pass


### Next Steps (as of 2026-09-21)

**Active: M7 Phase 3.** The plan is **§8 of
`docs/superpowers/specs/2026-08-29-m7-mechanism-and-missing-arms.md`**;
`docs/chamber-results.md` holds the results and
`docs/chamber-harness-validity-register.md` the defects.

Where the pillar stands: two chambers, four models, M6's ladder run on both, M7
Phases 1-3, the coverage oracle found, the WT `team_varsplit` prediction
confirmed, the corpus re-scored on one BLAS backend at two row caps with every
headline verdict holding, and the cross-vendor replication complete.

**Remaining work is the AAMAS 2027 write-up** (`paper/aamas2027/`, untracked
like the rest of `paper/`). Hard dates: **abstract 1 Oct 2026, paper 8 Oct
2026** (AoE), 8 pages + unlimited references, `aamas.cls` unmodified, double
blind, every author on OpenReview. Area: **GAAI**. The AI-use disclosure is
mandatory and this project qualifies. See `paper/aamas2027/README.md` for the
verified rule table and the open items (S5 tool/version confirmation, S6
anonymised mirror).

**Optional, post-deadline:** the LT budget ends; a distinct-design /
overlap guard in the analyzer (fires only on `one_shot`, which is already
re-analysed, so it changes nothing retroactively); a System-One judge inside
`evaluation/indeterminacy_evaluator.py`'s ensemble.

**Other tracks (independent):** AutoGen and CrewAI integrations; audit
dashboards, policy management UI, cost attribution; **OR/optimization research
ideas** — stochastic/robust budget allocation in delegation, an OR-backed
chamber selection baseline, a heuristic-vs-optimum validation oracle
(`docs/or_optimization_research_ideas.md`).


### Chamber results section (headline bullets)

**All chamber-pillar results live in `docs/chamber-results.md`.** This file is
project memory loaded into every session: it holds rules, specs and status.
Results are a growing archive and belong in a document you open deliberately.
Harness defects live in `docs/chamber-harness-validity-register.md` — read it
before trusting a number.

Corpus as of 2026-09-20: **two chambers, four models, 19,384+ cells, ~$158.65,
zero errored cells.** The standing headlines, each with its detail, scope and
caveats in the results doc:

- **No LLM arm beats an LLM-free round-robin coverage rule**, on either chamber,
  at any budget, under four models across three vendors and two model classes.
- **Coordination is coverage**: `ΔF1 ≈ r · Δ(distinct variables)`, where `r` is
  an exchange rate measured with no model in the loop and depends on the chamber
  and the estimator's row cap. Eleven predictions, 8 close / 3 miss, two
  pre-registered out of sample. **Reasoning effort, model choice, vendor and
  call topology are one lever with four handles**: nine arms across four models,
  three vendors, two model classes and two effort settings fit one line at
  +0.0121 F1 per distinct variable (r = +0.82, 180 designs, residuals ≤ 0.032),
  and the top of that ladder is the LLM-free rule.
- **Where the comparison resolves, no fan-in topology beats a single sequential
  loop** — and the topology effect is `rate(cap) × gap(model)`, so a cheaper
  model with a smaller coverage gap shows none at the cap of record.
- **The running record is not load-bearing.** `one_shot` ties the loop
  everywhere measured; its one loss did not replicate.
- **The contract is a floor on effort, not only a ceiling on spend.**
- **The aggregator is inert by measurement**, not by omission.
- **Coverage is a plateau, not the ceiling** — but the oracle above it is an
  oracle for the estimator at a fixed cap, and beatable only at the budget ends.
- **Most of the MDE is PC noise, not arm variability.** No agent design closes a
  floor set by the inference procedure.


### Original References and footer

- **Chamber results**: `docs/chamber-results.md` (every experiment and what it showed)
- **Harness validity register**: `docs/chamber-harness-validity-register.md`
- **Whitepaper**: `docs/whitepaper.md`
- **Testing Strategy**: `docs/testing-strategy.md`
- **Causal Chamber Plan**: `docs/causal_chamber_validation_plan.md` (full M4/M5/M6 spec for AAMAS 2027 / ECAI 2027)
- **M7 plan + paper positioning**: `docs/superpowers/specs/2026-08-29-m7-mechanism-and-missing-arms.md` — **§8 is the current plan (revised 2026-08-31)**: the framing that survived Phase 2, the four ranked accept/reject threats, and a Phase 3 led by **cross-vendor replication (~$20-30, the highest-value remaining work)**. §1 holds the loop-vs-graph positioning; §5's phase list is superseded by §8's sequencing
- **OR/Optimization Ideas**: `docs/or_optimization_research_ideas.md` (backlog of 3 OR-inspired directions)
- **Repository**: https://github.com/flyersworder/agent-contracts

---


*Last Updated: 2026-09-21 (System-One follow-up, $0: the Jev verdict re-scored under GES and JCI-PC — resolved below the rule in four of five estimator x cap cells, widest under GES (-0.105); the fifth, GES@300, resolves nothing for anyone. Jev-vs-loop re-measured BACKEND-MATCHED, replacing a cross-BLAS figure in retraction 2: -0.039 / -0.060 against the DeepSeek loop, -0.047 / -0.076 against the GLM loop at `high`. Nine arms fit one coverage line at +0.0121 F1/variable, r = +0.82. Retraction 1's overlap caveat extended to `jev_fanout_F1` and `jev_in_rule_F2`.)*
*Status: Production-ready, v0.6.0, 2375 tests passing (10 skipped)*
*Integrations: LiteLLM, LangChain, LangGraph, Google ADK, Claude Agent SDK, Causal Chambers*
*Features: SkillSpec, Per-Tool Limits, Indeterminacy Evaluator, Evaluation Pipelines, JSONL Checkpoint Sidecar, Delegation Graphs, Spend Certification*
*Chamber corpus: two chambers, three arm models, 19,284 orchestrator cells / $158.58 — see `docs/chamber-results.md`*
*Next: the AAMAS 2027 draft. Abstract 1 Oct, paper 8 Oct 2026 (AoE); skeleton in `paper/aamas2027/`, untracked. All planned experiments are complete; the write-up is the remaining work.*

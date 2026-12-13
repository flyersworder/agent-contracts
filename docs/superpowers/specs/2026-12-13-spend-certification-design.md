# Spend certification: design

**Status:** draft for approval, revision 6 · 2026-12-13
**Builds on:** the pilot scripts in `evaluation/spend_certification/`
(`dabstep_pilot.py`, `tbench_report.py`) and `evaluation/chamber_pipeline/recertify.py`.
**Reviewed by:** a builder check (5 questions, answered in revision 1) and two
independent review rounds (Codex, `gpt-6.3-astra`). Round 1: 6 blockers, 11
should-fix, 4 minor. Round 2: of those, 9 resolved and 12 partly; 4 new
blockers, 8 should-fix, 4 minor. Round 3 (final, on revision 5): 19 resolved,
9 partly; 3 new blockers, 7 should-fix, 3 minor, all folded into revision 6. Every code claim in both rounds was checked
against source before being folded in; see "Review disposition" at the end.

## Intent

Agent evaluations compare designs (topologies, scaffolds, prompts) and report
which one wins. Eval frameworks already *enforce* budgets inside a run; nothing
checks, after the fact and from the recorded data alone, whether every run in
a comparison actually stayed within the budget it was declared to have, and
whether that budget is what decided the result.

This module produces that check. It reads per-run records from any harness,
certifies each run against its grant using the framework's own conservation
check, and reports, for a comparison of arms, where the ceiling bound and how
sensitive the headline gap is to it.

Positioning (settled in conversation): *your eval framework scores the arms;
this certifies they spent what they claim.* It works after the run, on logs, so
adoption costs the user nothing.

**What a certificate asserts** (every output must be consistent with this):

> For each checkable dimension, the run's recorded executed consumption was
> within the grant the harness applied, as derived by the named adapter, plus
> the stated time tolerance. Dimensions that could not be checked are listed,
> and a run with no checkable dimension is never certified.

`certified` therefore means *within budget*, with no exceptions. Any excess is
a violation, whoever caused it: a certificate for comparing arms answers "did
they use the resources they were granted?", and resources used after a late
stop are still used. Each violation carries a **label** saying what the record
shows about enforcement (no stop recorded / stopped late / stop status
unknown); the label informs, it never excuses. The certificate says nothing
about whether the grant was the benchmark's standard one (R7, C5) or what the
run would have scored under another grant.

### Why now: what the pilots showed

| Pilot | What the check found |
|---|---|
| DABStep (own, 6,416 runs) | Every run certified. The ceiling bound only the baselines; one of 12 contrasts (DeepSeek, contract vs `manual_prompt`) has 81% of its lead concentrated on capped tasks and does not survive the recorded-stop sensitivity bound. |
| Terminal-Bench 2.0 (external, 6,230 trials, 14 scaffolds) | The #1 entry ran under a 9x agent timeout (`agent_timeout_multiplier: 9.0`) while the other 13 ran at 1x; the leaderboard validator checks only `timeout_multiplier`. 69 of its trials ran past the standard limit, 57 scored solved; mechanically re-scored against the standard limit it moves from rank 1 to 7. Two standard-grant entries (MAYA 12, Terminus-KIRA 3) exceeded their own grant with no timeout recorded; cause unknown. |
| Chamber corpus (own) | `recertify.py` replays delegation-graph verdicts; H-C fails 35% even when budgets are matched by design. |

Each pilot also hit a defect in *reading* the data, and one in *deriving the
grant* (the 9x multiplier first read as 1x produced 69 false "unstopped
overruns"). Those defects are this design's requirements.

## Goals

1. A harness-neutral **run record**: the applied grant and, where known, the
   benchmark's standard grant; what the run executed; its outcome; the stops
   the harness recorded.
2. **Per-run certification** with three verdicts: `certified`, `violated`,
   `unverifiable`. Missing data, unknown grants and empty checks never pass.
3. **Comparison-level analysis** over an explicitly defined population.
4. Output as a structured object, Markdown, and JSON.
5. **Adapters** for the three sources above.

## Non-goals

- Online enforcement. `ResourceMonitor` and the integrations already do it.
- Significance testing, p-values, effect-size estimation.
- Cost estimation or pricing. Dollars are taken as recorded.
- Any LLM call or network access.
- A separate package (approach B, a possible later extraction).
- **Deferred from v1:** dynamic graph replay (releases, abandonment, refunds);
  per-node time limits; partial-credit scoring; C4 beyond paired designs;
  tolerance on any dimension other than time.

## Anti-goals (failure even if it "works")

- **Reimplementing the conservation inequality.** Conserved-dimension verdicts
  come from `DelegationGraph`'s own comparison code (see R1).
- **Treating missing measurements or unknown grants as compliance**, or letting
  the removal of evidence turn a violation into a certificate.
- **Counting requested work as consumed work** (a 205-request DABStep run
  executed 16).
- **Naming a cause the record cannot support.**
- **Authoritative-looking certificates for recording errors**: every
  certificate is traceable to the evidence and derivation it rests on.

## Delivery sequence

### Step 0: refresh dependencies and hooks (its own PR, first)

Decided: the module is built against current releases of the main
dependencies. This lands as its own branch and PR, merged before the module
work, so dependency churn never mixes with feature diffs. Its acceptance
criteria are its own and do not depend on certification.

1. `uv lock --upgrade`; `pre-commit autoupdate`.
2. **Inspect before applying anything.** Run ruff with the new version in
   check-only mode (`ruff check --no-fix` over the whole tree, plus
   `ruff check --statistics`) and review every newly reported rule's autofix
   semantics *before* any hook run that passes `--fix` (the `UP042` `StrEnum`
   lesson). Then `pre-commit run --all-files`.
3. **Inspect the resolved artifacts, not the requirement strings**: diff the
   lock for package count, every major-version bump, every added/removed
   package, and any platform wheel that disappeared (the google-adk and
   claude-agent-sdk lessons). Record notable moves in `CLAUDE.md`.
4. One linter version: the ruff hook rev equals the dev-group ruff the lock
   resolves; raise the dev floor if ruff moved.
5. Raise declared floors only where they drifted below the tested
   `major.minor`. No new ceilings, **except** a documented emergency ceiling
   (below).
6. **Final pass after all metadata changes**: `uv lock` again, `uv sync
   --all-extras`, then verify on that final environment.
7. Verify: full suite, `mypy --strict`, coverage held, and integration
   availability checked **at the defining module**, not the package aggregate.
   The defining-module flags are exactly: `langchain.LANGCHAIN_AVAILABLE`,
   `langgraph.LANGGRAPH_AVAILABLE`, `google_adk.GOOGLE_ADK_AVAILABLE`,
   `claude_agent_sdk.CLAUDE_AGENT_SDK_AVAILABLE`,
   `causalchamber.CAUSAL_CHAMBER_AVAILABLE`; `litellm_wrapper` has no flag
   (it imports `litellm.completion` unconditionally), so LiteLLM is checked by
   importing the wrapper and `from litellm import completion`. Plus a direct
   import of the SDK symbols each integration uses, and an offline
   construction smoke test where one needs no credentials. (The
   package-level `LANGGRAPH_AVAILABLE` and `LANGCHAIN_AVAILABLE` are `True`
   whenever the wrapper module imports, which it always does, so the PR #86
   check of "all six flags" proved less than recorded; correct that note.)
8. Re-check the latent items: ADK `BaseAgentConfig` deprecation; the
   `claude-agent-sdk` Windows wheel (a packaging check, separate from Python
   importability).

If an integration breaks and the fix is not one line: add an emergency ceiling
below the breaking release in `pyproject.toml` with a comment linking a
follow-up issue, and continue.

### Step 1: no network or integration loading on import (first commit of the feature branch)

Verified today: `import agent_contracts`, and also importing any single
integration submodule (`agent_contracts.integrations.langgraph`), runs
`integrations/__init__.py`, which imports all six integrations; importing
`causalchamber` fetches a dataset list from S3.

- Make **both** initializer layers lazy (module `__getattr__` in
  `agent_contracts/__init__.py` and `agent_contracts/integrations/__init__.py`),
  preserving every public name, the aggregate availability flags,
  missing-extra behaviour (`None` stubs), and static typing (`TYPE_CHECKING`
  imports).
- Guarantee: importing `agent_contracts.certification` loads no
  `agent_contracts.integrations` module and opens no socket. Importing a single
  integration loads only that integration.
- Test in **fresh subprocesses** (never in-process: the module cache hides it),
  with `socket.socket.connect` patched to fail before the first import, both
  with and without optional extras installed.

## Constraints

- Lives in `src/agent_contracts/certification/`. **No new runtime
  dependencies**; standard library and `agent_contracts.core` only. No pandas.
- One small **core addition** (R1): a public, exhaustive violation iterator on
  `DelegationGraph`, sharing the existing comparison code.
- Passes `mypy --strict` and the repo's ruff configuration.
- Python ≥ 3.12; frozen `kw_only` dataclasses; mapping fields use
  `field(default_factory=dict)` and are frozen on construction
  (`MappingProxyType` over a copy).
- Adapters live in `evaluation/spend_certification/adapters/` and may use
  pandas. Not shipped.
- Adapters never output secrets from source configs (the Terminal-Bench configs
  carry a credential in `env`); they read only whitelisted fields.

## Approaches considered

- **A. Core module in this library, adapters in `evaluation/`.** Chosen. Reuses
  `DelegationGraph`/`ResourceVector`, ships in the next release, keeps
  benchmark-specific parsing out of the package.
- **B. Separate package.** Most neutral next to eval frameworks, but splits
  maintenance before the format stabilises. A later extraction from A.
- **C. Keep the pilot scripts and generalise later.** Each new benchmark would
  re-derive the checks and repeat the reading bugs.

## Design

### Data model

```python
class Bound(StrEnum):
    FINITE = "finite"; UNBOUNDED = "unbounded"; UNKNOWN = "unknown"; NOT_APPLICABLE = "n/a"

@dataclass(frozen=True, kw_only=True)
class Limit:
    bound: Bound
    value: float | None = None          # set iff FINITE; finite and >= 0

@dataclass(frozen=True, kw_only=True)
class Derivation:
    adapter: str                        # "harbor@1"
    formula: str
    inputs: Mapping[str, str] = field(default_factory=dict)   # whitelisted values used
    harness_version: str | None = None
    benchmark_revision: str | None = None

SCALAR_DIMENSIONS = ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s")

@dataclass(frozen=True, kw_only=True)
class Grant:
    # MUST contain exactly one Limit for every SCALAR_DIMENSIONS key (a missing
    # key is a construction error, never "unbounded"); named tools are the
    # open namespace "tool:<name>", where an absent tool key means the tool has
    # no named limit. Any other key is rejected.
    limits: Mapping[str, Limit]
    derivation: Derivation

class Coverage(StrEnum):
    EXHAUSTIVE = "exhaustive"   # per_tool lists every tool used; sums to the aggregate
    PARTIAL = "partial"         # counts for present keys are exact; other tools unknown
    ABSENT = "absent"           # no per-tool information

@dataclass(frozen=True, kw_only=True)
class Consumption:
    # EXECUTED work. None = NOT RECORDED (never zero, never unbounded).
    tokens: int | None = None
    cost_usd: float | None = None
    tool_invocations: int | None = None
    iterations: int | None = None
    per_tool: Mapping[str, int] = field(default_factory=dict)
    per_tool_coverage: Coverage = Coverage.ABSENT
    elapsed_s: float | None = None
    lower_bound: frozenset[str] = frozenset()   # dims (incl. "tool:<name>") whose value is only a floor
    requested_tool_calls: int | None = None
    derived: Mapping[str, DerivedEvidence] = field(default_factory=dict)

@dataclass(frozen=True, kw_only=True)
class Stop:
    dimension: str              # as in Grant.limits, or "unknown"
    phase: str                  # "agent" | "setup" | "verifier"
    node: str = "root"
    source_event: str           # "AgentTimeoutError", "forced_answer", ...

class StopStatus(StrEnum):
    OBSERVED = "observed"           # the source reports stops; `stops` is complete
    NOT_REPORTED = "not_reported"   # the source cannot say

@dataclass(frozen=True, kw_only=True)
class RunRecord:
    run_id: str
    comparison: str
    arm: str
    task_id: str
    repeat: str
    attempt: int = 1
    grant: Grant                        # APPLIED
    standard_grant: Grant | None = None
    consumption: Consumption            # root / single node
    score: float | None                 # None = unscored
    stops: tuple[Stop, ...] = ()
    stop_status: StopStatus
    provenance: Mapping[str, str] = field(default_factory=dict)
    graph: GraphSpec | None = None
    source: str                         # file and record the adapter read

@dataclass(frozen=True, kw_only=True)
class IngestionResult:
    records: tuple[RunRecord, ...]
    issues: tuple[IngestionIssue, ...]  # unattributable corruption + per-run problems
    source_counts: Mapping[str, int]    # files / lines read, parsed, skipped
```

Each adapter declares the scalar dimensions it expects to recover; one it
cannot recover is recorded as `UNKNOWN`, never omitted.

Validation on construction: every count a non-negative `int` (booleans
rejected); every float finite; `score`, limits, elapsed, costs, edge
allocations, threshold and tolerance finite and non-negative where applicable.

### Conserved dimensions (R1)

**Exhaustive attribution.** `verify()` stops at the first failing node and the
first failing dimension, so a run's later excesses would go unreported and its
label could be wrong. v1 adds a
core method, `DelegationGraph.violations() -> list[FlowViolation]`, built by
refactoring the existing attribution loop in `_raise_flow_error` into a
generator over **every** node and **every** dimension, with the same comparison
semantics (exact integers; the core `1e-9` cost epsilon; the root's exogenous
per-tool rule). `verify()` keeps its contract and becomes "raise on the first
item of `violations()`"; a property test asserts `verify()` raises iff
`violations()` is non-empty. The certifier uses `violations()` and labels each
item with `label()`.

**Single-node records: root-only replay.** The root contract carries the
applied grant's FINITE limits (UNBOUNDED as `None`); the graph is sealed with no
other node; the root monitor is charged. Verified: a time-only grant with 10k
recorded tokens certifies; 41 calls on a 40 cap and 6 named calls on a
per-tool limit of 5 both fail. A funded child is not used: `allocate()`
defaults unstated dimensions to 0 and rejects unbounded ones.

**Charging, exactly once.** `add_tool_invocation(name)` increments both the
aggregate and the per-tool count, so each named call is charged once by name
and only `tool_invocations - sum(per_tool)` anonymously. `sum(per_tool) <=
tool_invocations` when both are recorded; with EXHAUSTIVE they must be equal.

**What per-tool coverage can prove:**

| Situation | Treatment |
|---|---|
| A named per-tool limit, tool present in `per_tool` (EXHAUSTIVE or PARTIAL) | checked exactly |
| A named per-tool limit, tool absent, coverage EXHAUSTIVE | used 0; checked |
| A named per-tool limit, tool absent, coverage PARTIAL or ABSENT | unverifiable on that dimension |
| A **non-root** node with positive tool use and coverage not EXHAUSTIVE | unverifiable: the graph forbids undeclared tools at non-root nodes, which anonymous charging cannot test, so removing names must not turn a violation into a certificate |
| Root, any coverage | aggregate checked; undeclared tools allowed (the root's budget is exogenous) |

**Lower bounds.** Any dimension, aggregate or `tool:<name>`, may be a floor
(e.g. a truncated trace: 41 confirmed calls, 6 confirmed `write` calls). A
floor that exceeds its limit is a **proven violation regardless of coverage**;
a floor within its limit is unverifiable on that dimension. Floors are never
charged into the graph (the certifier compares them directly, including any
outgoing commitments of the node); exact values are. Consistency: a named
floor may not exceed an exact aggregate. With any floor present, coverage can
be at most PARTIAL, and PARTIAL's exactness promise covers only keys not in
`lower_bound`. Excess statistics and C5 use floors only to prove a violation,
never as a measured amount.

**Multi-node records (v1: static sealed DAGs).** `GraphSpec`: nodes, edge
allocations, per-node consumption, and the root's **own local** consumption
(measured or explicitly zero). Rules:

- **The root grant plus the edges are authoritative** for every conserved
  limit, exactly as the core computes them. Node-level limits an adapter can
  also read are optional and only *validated* against the derived in-flow; a
  disagreement is an ingestion issue, not a second limit.
- `RunRecord.consumption` is the run total when the source records one; it
  must equal root-local plus node consumption (mismatch = ingestion issue).
  Root-local consumption lives in the `GraphSpec`.
- **Structural zeros.** A scalar dimension is *inapplicable to a node* when the
  root grant marks it NOT_APPLICABLE; it is not charged and not required. A
  dimension that is applicable but allocated 0 on every edge into a node is a
  real zero grant: the node's consumption on it must be recorded (an adapter
  may record an explicit 0 only where the source guarantees it, stated in the
  derivation).
- Edges allocated in topological order, sealed, charged, then `violations()`.
  Missing consumption at a node on an applicable dimension → unverifiable on
  it. An exception from `allocate()`/`seal()` is a malformed-record issue.
  Releases, abandonment and refunds → unverifiable with that reason.

**Derived consumption.** A dimension in `derived` counts as recorded only when
its `DerivedEvidence` names the method, the calibration, the population it was
validated on, and **independent evidence that identifies the derived value
itself**, and the adapter has checked it. A consistency identity that many
values satisfy is not such evidence. Otherwise unverifiable. Always disclosed.

### Time (R2)

Not graph-conserved; checked per run: `elapsed_s <= time_s + time_tolerance_s`.
Timestamps validated (both present, timezone-aware, end ≥ start).
**`time_tolerance_s` is the only tolerance in v1**, default 0, finite and
non-negative; the harbor adapter sets 60 s. Counts are compared exactly and
cost with the core's fixed `1e-9` epsilon; the report prints these rules.
Every finding records raw value, limit, excess and tolerance.

### Stop predicates (used everywhere, defined once)

- `matching_stop(run, dimension, phase, node)`: a recorded stop with that
  dimension, phase and node. A stop with dimension `"unknown"` never matches.
- **Enforcement phase of a check**: every R1/R2 item carries the phase whose
  limit it tests. Adapters declare it per dimension; for the three v1 adapters
  every dimension is enforced in the `agent` phase.
- **`label(item)`**, evaluated in order, the only labelling rule:
  1. a `matching_stop` exists → **"stopped late"**;
  2. else `stop_status == OBSERVED` → **"no stop recorded"**;
  3. else → **"stop status unknown"**.
  A record with `stop_status == NOT_REPORTED` must have no `stops` (validation
  error otherwise).
- `agent_stopped(run)`: any recorded stop with phase `agent`. Used by C2, C3,
  C4. Verifier and setup stops are reported separately and never count as a
  ceiling for scoring outputs.

### Per-run checks

Each check yields `Finding(check, run_id, severity, evidence)`; severity is
`violation`, `unverifiable` or `info`.

| # | Check | Severity | Origin |
|---|---|---|---|
| R1 | Each item of `violations()` | violation, labelled by `label()` | core |
| R2 | Time within the applied grant + tolerance | violation, labelled by `label()` | Terminal-Bench |
| R3 | Label **"no stop recorded"** (rule 2) | violation | Terminal-Bench (MAYA, Terminus-KIRA) |
| R4 | Label **"stopped late"** (rule 1) | violation; excess reported | Terminal-Bench (Crux 13 and Terminus-KIRA 2 agent phases ended >60 s past the limit with a timeout recorded, max 172 s); a count cap checked between calls |
| R5 | **Unverifiable**: FINITE limit with no recorded consumption; UNKNOWN limit; invalid derived evidence; the coverage rules above | unverifiable | review B4, B9 |
| R6 | **Requested vs executed**: `requested_tool_calls > executed` | info | DABStep |
| R7 | **Non-standard grant**: `standard_grant` known and its effective limits (bound and value per dimension; derivation ignored) differ from `grant`'s | info; cross-referenced by R3; the differing config inputs disclosed | Terminal-Bench (pilot-real 9x) |
| R8 | Label **"stop status unknown"** (rule 3) | violation | review S4 |

**R3 states the observation, never a cause.** Evidence: "recorded <dimension>
exceeds the grant as derived by <adapter> by <excess>; no stop recorded",
plus whether R7 fired for this run and the derivation's inputs. The report
appends an unranked checklist of candidate causes (grant mis-derived; stop
failed or late; record wrong). Report text says "exceeded the grant as
derived", never "overran", until a human confirms a cause.

**Late stops are violations** (decided, revision 5), labelled "stopped late".
The stop must match the exceeded item's dimension, phase **and node** to earn
that label. Every excess is reported as both raw excess and excess beyond
tolerance. "Stopped late" is summarised per **harness configuration and
dimension** (count, median and maximum excess, never mixing units); the
configuration key is the adapter name plus the derivation's harness version
and grant formula inputs. Finding text states only what the record shows:
"matching agent timeout recorded; measured agent duration exceeded the grant
by 90 s". It does not claim when the stop fired or why the phase ran on (the
record has no cancellation timestamp; teardown is one possible reason).

Why violations and not notes: (1) a certificate must mean *within budget*,
which a reader will assume anyway; (2) Harbor's timeout depends on the agent
cooperating with cancellation, so an agent that keeps working inside its
cleanup handler would earn a late, recorded stop and extra time, and notes
would certify it; (3) resources used after the limit can change the score.
Cost of the choice, measured on Terminal-Bench's 760 agent timeouts (agent
phase duration minus the limit): median 0.0 s, 90% within 0.8 s, 98% (745)
within 60 s; the other 15 ran 61-172 s past it, 3 of them solved.

**Run verdict:** `violated` if any violation; else `unverifiable` if any
unverifiable finding; else `certified`, provided at least one dimension was
checked (otherwise `unverifiable`, "nothing to certify"). A proven violation
stands even when other dimensions are unverifiable. A violated run's label is
its most serious item's: "no stop recorded" > "stop status unknown" >
"stopped late". `violations()` (R1) is exhaustive so that every excess is
reported and the run's label is right: with first-error verification, a
late-stopped token excess found first would hide an unstopped tool excess and
mislabel the run.

### Comparison population

`compare_arms` takes the records of **one** `comparison` (it raises on more
than one); `certify_runs` takes any records.

- **Uniqueness**: `(comparison, arm, task_id, repeat, attempt)` unique, or
  ingestion fails.
- **Attempt selection** (required): `"last"` or `"first"`. Discarded attempts
  are counted and still certified.
- **Manifest** (optional): the expected `(arm, task_id, repeat)` cells of this
  comparison. Without one, the report says coverage could not be established.
- **Counts per arm**: raw, selected, expected (manifest), absent, scored.
- **Certification is never filtered**: C1 covers every selected run.

**Scoring table.** A task's score for an arm is the mean of the solved
indicator (`score >= solved_threshold`, default 1.0) over the cells counted
below; the arm's score is the unweighted mean over tasks (task-weighted).

| Cell | `as_failure` | `exclude` | `complete_case` |
|---|---|---|---|
| scored | indicator | indicator | indicator |
| unscored | 0 | dropped from the task's denominator | dropped from the task's denominator |
| absent (manifest only) | 0 | dropped | dropped |
| task with no counted cell in an arm | task scores 0 for that arm | task dropped for that arm only | **task dropped for every arm** |

`complete_case` keeps a task only if every arm has at least one scored cell
for it. Ties in any ranking use minimum rank; ties and strict reversals are
reported separately.

**Sensitivity outputs freeze the baseline population.** C3 and C5 change only
the *outcome* of cells already counted by the baseline scoring; they never
add or remove cells or tasks. Under `exclude` and `complete_case`, an unscored
run stays out of scoring even when it is violated or stopped (it still appears
in C1). Under `as_failure`, an unscored cell is already 0, so C5 cannot lower
it and C3 does not raise it (C3 improves only scored, unsolved, stopped cells).
C4 uses the tasks counted for **both** arms; with none, it is reported as
undefined.

### Comparison-level outputs (binary solved indicator throughout)

| # | Output | Definition |
|---|---|---|
| C1 | Certification table | per arm, over all selected runs: certified / unverifiable / violated, with violated broken down by label (no stop recorded, stop status unknown, stopped late) |
| C2 | Recorded-stop rate | per arm: share of runs with `agent_stopped` among runs whose `stop_status` is OBSERVED; the NOT_REPORTED count beside it; accuracy on stopped runs |
| C3 | Recorded-stop sensitivity bound | per arm pair: the gap if every `agent_stopped`, unsolved run of the lower arm were solved, higher arm fixed, same scoring table. Reports the share of runs with unknown stop status beside it. |
| C4 | Concentration of the lead (paired designs) | reference arm's net lead (net solves and pp) on tasks where the comparator had `agent_stopped` in any repeat, beside its total lead; the ratio only when the total lead is positive, with the note that it can exceed 100% or be negative |
| C5 | Mechanical re-scoring | (a) runs with any violation of the applied grant (all three labels) scored as failures; (b) runs with a **measured excess over the standard grant** (time beyond `time_tolerance_s`; other dimensions by the exact comparison) scored as failures, regardless of stops (unknown standard grant or missing measurement: unchanged and counted). Re-ranked under each. A re-scoring of recorded outcomes, not a prediction of performance if re-run. |
| C6 | Provenance diagnostic | caller-named fields only: per-arm distributions with missing counts; for paired designs, share of tasks where arms differ. Identical marginals do not establish comparability. |
| C7 | Spend and utilisation | per arm, per dimension: `n_recorded` (exact values) and the median over them; `n_eligible` (positive finite limit), `n_used` (eligible and exact) and median utilisation over `n_used`; floors listed separately, never in a median. Zero-vs-missing is the adapter's, stated in its derivation (harbor: a non-positive reported cost or a zero output-token count is *not recorded*, as in the pilot). No automatic suppression. |

### Ingestion

Every adapter returns an `IngestionResult`. Issues are either **unattributable**
(corrupt bytes with no recoverable run identity: listed with their source
location, counted, and the comparison's coverage marked incomplete) or
**per-run** (attached to the run, making the affected dimensions unverifiable
or, for a proven floor, violated). `certify_runs`/`compare_arms` accept the
`IngestionResult` and carry its issues and source counts into the report.

| Problem | Treatment |
|---|---|
| Truncated JSONL line, corrupt gzip | unattributable or per-run, as identity allows |
| Trace ends after a tool request with no return | executed count is a lower bound |
| Trace identifiers do not match the run | fatal |
| Two task names normalising to one key | fatal, before lookup |
| A task with no grant | fatal |
| Reversed or naive timestamps | per-run, time unverifiable |
| Invalid numerics (negative, boolean, fractional count, NaN, inf) | fatal |
| A missing token component | tokens not recorded, never a partial sum |
| Harness version or benchmark revision outside the derivation's tested range | fatal unless explicitly allowed |
| Trial directories missing against the manifest | absent cells |

### Outputs

```python
@dataclass(frozen=True, kw_only=True)
class CertificationConfig:
    time_tolerance_s: float = 0.0
    solved_threshold: float = 1.0
    attempt: Literal["last", "first"]
    missing: Literal["complete_case", "as_failure", "exclude"]
    reference: str | None = None
    provenance_fields: tuple[str, ...] = ()
    manifest: frozenset[tuple[str, str, str]] | None = None

certify_runs(data: IngestionResult, config) -> CertificationReport
compare_arms(data: IngestionResult, config) -> ComparisonReport   # certifies internally
.to_markdown() / .to_json()
```

The JSON carries schema, library and adapter versions, the full config, the
ingestion summary, and a SHA-256 digest of the canonicalised input records
(key-sorted; floats as `repr`). The digest is an input identity check;
a report is verified by deterministic re-computation.

### Generic record format (added 2026-12-13)

Adapters translate harnesses that do not record grants and stops in this
module's terms. A harness that does can write records directly:
`write_records(path, records, ...)` and `load_records(path) -> IngestionResult`
use JSONL with a header line (format name, version `"1"`, the writing adapter
or harness and its version, the recommended time tolerance, notes) and one
`record` or `issue` object per line, each in the canonical form the digest
uses, except free-form `derivation.inputs`, which keep JSON-native types (the
digest cannot distinguish `9.0` from `"9.0"`). Loading follows the Ingestion table: an unparseable line is
unattributable; non-finite literals, unknown or missing fields and invalid
numerics are fatal; a record whose `grant.derivation.adapter` differs from the
header's is fatal. The writer is responsible for the grant's derivation exactly
as an adapter is: the format moves that responsibility, it does not remove it.
Records carrying a static `GraphSpec` use the same format version: edges are
`[source, target, allocation]` with typed values (counts as ints, cost as its
`repr`), per-node consumption takes the record's consumption form, and decoding
is equally strict, naming the field path.
Emitting records natively from `ResourceMonitor` and `DelegationGraph` is a
follow-up.

### Adapters (in `evaluation/`, not shipped)

Two kinds of acceptance, kept separate:

- **Historical reproduction**: the adapter can also emit the pilot's own
  legacy predicates (labelled `legacy`), which must reproduce the pilot numbers
  exactly.
- **Revised methodology**: the module's outputs on the same data. Any
  difference from the legacy numbers is listed with its reason in this spec
  when first run (expected sources below). The headline claims are re-stated
  under the revised methodology, not assumed.

| Adapter | Reads | Expected legacy/revised differences |
|---|---|---|
| `dabstep` | results JSONL + gzipped traces; executed calls from `tool-return` parts (source-specific, validated for its trace schema); `comparison` = model; attempt = retry order; `forced_answer` → `Stop(dimension="tool_invocations", phase="agent")` when executed calls equal the cap, else `Stop(dimension="unknown")` (counts for C2–C4, never for R4) | the pilot filtered DeepSeek to complete cases *before* certifying; C1 now certifies all selected runs |
| `harbor` | submission dirs + task timeouts at the benchmark commit; name normalisation with the collision check; whitelisted fields; applied grant by Harbor's own formula **including its Python truthiness**, `min(override or base, max or inf) x (agent_timeout_multiplier if not None else timeout_multiplier)` (Harbor `trial.py` uses `or`, so a 0 override or cap falls back; the pilot's `is not None` differs only on zeros, a listed legacy difference), read from the Harbor source at the run's version; standard grant = base; `time_tolerance_s` 60; `AgentTimeoutError` → `Stop(time_s, agent)`, verifier timeouts → `Stop(time_s, verifier)` | the pilot averaged trials (now task-weighted); suppressed the standard-limit flag on *any* timeout incl. verifier (C5(b) now ignores stops); pilot-real's rank 1 → 7 is re-verified under C5(b), not assumed |
| `chamber` | archived fan-in cells. Per-scout intervention counts are **recorded** only where the archive lists each scout's own purchases; then they are charged as exact. The overlap identity `distinct = |A| + |B| - shared` does **not** identify the split (5/5 and 6/4 with 2 shared both give 8 distinct), so where only the identity is available, per-tool checks are **unverifiable** in the revised methodology, while token checks (recorded per node) stand. The ceil/floor reconstruction is kept only for the labelled legacy reproduction. Original-grant certification is separate from corrected-grant replay; `_no_clipping` applies to the replay only. **Checked 2026-12-13: they do not.** The fan-in Parquet and JSONL archives record `overlap_frac`, `n_experiments_distinct`, per-scout tokens and hashed `selection_key`/`design_key` only, so per-tool checks on archived chamber cells are unverifiable in v1; recording each scout's purchases is a harness change for future sweeps. | the pilot charged reconstructed tools; the revised methodology may report fewer per-tool checks; the 300/300 agreement is on the blind-arm cohort with known verdicts, named as such |

The pilot scripts stay as the archived record.

#### Reconciliation (recorded 2026-12-13)

Opt-in runs on the real data, one subsection per adapter. "Historical" asks
whether `legacy()` reproduces the pilot; "revised" lists the new verdicts and
why they differ.

**Harbor (Terminal-Bench 2.0, 14 arms)**

- *Historical:* `legacy()` equals the pilot on all 14 arms.
- *Revised:*
  - MAYA: 445 of 445 UNVERIFIABLE. 418 trials carry naive (timezone-less)
    timestamps, which the Ingestion rule makes time-unverifiable, and 27 have
    no timing. Its 12 pilot overruns are therefore unverifiable, not
    violations. This is a ruling: the naive-timestamp rule outranks the plan's
    earlier "MAYA 12" expectation.
  - Terminus-KIRA: 5 VIOLATED, of which 3 have no stop recorded and 2 stopped
    late.
  - pilot-real: R7 (applied grant differs from the standard grant) on 445 of
    445. No time excess beyond tolerance on the applied grant. The legacy
    beyond-standard count is 69.
  - C5 "standard" re-scoring of pilot-real gives score 0.7011, rank 8. The
    pilot said rank 7.

**DABStep (four models x four arms)**

- *Historical:* legacy reproduces the pilot. Every model is 100% certified.
  DeepSeek v4 Flash vs `manual_prompt` worst-case contrast numerator is -10
  over 279 tasks = -3.6 pp.
- *Revised:*
  - C3 vs `manual_prompt`: gap 0.0932, bound_gap -10/279.
  - C4 vs `manual_prompt`: 22/27 (about 0.815) over the 283 tasks the pair
    shares. The pilot's 21/26 (about 0.808) used the 279 tasks scored in all
    four arms; this is a ruling that C4 is per pair. Both figures are pinned by
    the opt-in test.
  - 3 retried attempts share a trace file with a later attempt and are
    tool-unverifiable.

**Chamber (WT ladder, the 300-cell fan-in cohort)**

- *Historical:* `legacy()` equals the recorded `conservation_certified` on all
  300.
- *Revised:* 107 VIOLATED, exactly the cells whose recorded tokens exceed their
  grant; legacy also failed these 107. 193 UNVERIFIABLE, all of which legacy
  certified only via the reconstructed per-scout tool split, because per-scout
  tool use is not recorded.

## Testing

**Required synthetic cases** (each states its expected verdicts, counts and
scores):

1. A time-only grant with recorded tokens certifies.
2. UNKNOWN on a dimension, or no checkable dimension, is never certified; a
   `Grant` missing a scalar key fails construction.
3. **Two simultaneous excesses**: tokens with a matching stop and tool calls
   without one → two violations, labelled "stopped late" and "no stop
   recorded"; the run's label is "no stop recorded". Same across two graph
   nodes with a stop on only one node. A single matched excess → violated,
   "stopped late".
4. 16 named calls with aggregate 16 charge 16; a PARTIAL mapping against a named
   limit is unverifiable for absent tools, exact for present ones.
5. **Non-root anonymous tools**: a child with 5 calls to undeclared `write`
   violates; the same record with names removed (coverage ABSENT) is
   unverifiable, never certified.
6. A 9x trial certifies on its applied grant, carries R7, and fails under
   C5(b), without its certificate changing.
7. **Population fixture**: a manifest of 3 repeats; arm A = {solved, unscored,
   absent}, arm B = {solved, solved, solved}; expected task scores A = 1/3, 1/1,
   1/1 under `as_failure`, `exclude`, `complete_case`; a **retry** (same cell,
   attempt 2) resolved by the attempt policy; a **duplicate identity** (same
   cell, same attempt) failing ingestion; an unscored violated, stopped run
   that appears in C1 and leaves every C3/C5 score unchanged under all three
   policies.
8. A verifier-only timeout: not a matching stop for an agent-phase excess
   (label "no stop recorded"), not counted by C2–C4. A stop on the wrong node:
   "no stop recorded". `NOT_REPORTED` with an excess: "stop status unknown";
   `NOT_REPORTED` with a stop: validation error.
11. **Fan-in fixture**: recorded node spend, a NOT_APPLICABLE dimension, a
    non-zero outgoing allocation, and a supplied node limit that disagrees
    with the derived in-flow (ingestion issue).
12. A truncated trace with 6 confirmed `write` calls against a `write` limit
    of 5 and unknown aggregate: violated (floor), coverage PARTIAL.
9. A truncated trace with 41 confirmed calls on a 40 cap is violated; with 39
   confirmed it is unverifiable.
10. Pilot defects: 205 requested / 16 executed is not a violation; no elapsed
    time is unverifiable; `terminal-bench/install-windows-3-11` matches
    `install-windows-3.11`; `a.b` with `a-b` fails ingestion.

**Boundary tests**: 40/41 on a 40 cap; cost inside and outside `1e-9`; explicit
zero limits; UNBOUNDED; named limits at the root.

**Mutation test**, with preconditions stated: starting from a clean, fully
observed record with a finite target limit and no stops, pushing one dimension
beyond its effective boundary (limit + tolerance or epsilon) flips the verdict.

**Core tests**: every pre-existing `DelegationGraph` test passes unchanged;
`verify()` raises iff `violations()` is non-empty (API consistency); and,
independently of the refactor, `violations()` is non-empty at a node iff the
existing `_violates()` gate is true there, over random graphs including
undeclared tools at non-root nodes, the cost epsilon, abandonment snapshots,
and several simultaneous failures. Allocation-time errors keep their
behaviour.

**Import test** (Step 1): fresh subprocesses, socket connect patched to fail,
with and without extras.

**Secrets test**: the harbor adapter given a config with `env` emits none of it.

**Adapter tiers**: CI uses synthetic fixtures shaped like each source (no
third-party data, no credentials). Opt-in full-data tests read
`DABSTEP_RESULTS`, `TBENCH_DATA`, `CHAMBER_ARCHIVE` and are skipped when unset.

## Decided in conversation

- Approach A.
- Bounds, rates and mechanical re-scorings, not causal claims.
- **Late stops are violations, labelled "stopped late"** (revision 5; revised
  from "notes" after weighing the cancellation loophole and the meaning of
  "certified"; round 1 had recommended this).
- R3 lists candidate causes rather than naming one (kept unranked, in the
  report rather than per finding; round 2 suggested moving it to docs only).
- **Step 0 is a full dependency and pre-commit refresh**, its own PR merged
  first. (Round 2 preferred decoupling it; kept by decision, with its own
  acceptance criteria and an emergency-ceiling escape so a broken optional
  integration cannot block the module.)

## My calls (correct me if wrong)

- Exhaustive attribution through a new core `violations()`: verdicts no longer
  depend on it, but every excess must be listed and the run's label must be its
  most serious item's.
- Root-only replay for single-node records; per-dimension `Bound`; applied and
  standard grants both stored.
- Non-root tool use requires exhaustive per-tool records, else unverifiable.
- C5(b) ignores stops (observable); the legacy predicate is kept only for
  historical reproduction.
- Only time has a configurable tolerance in v1.
- Task-weighted scoring with the table above; `compare_arms` is one comparison.
- Chamber per-tool checks need recorded per-scout purchases; with only the
  overlap identity they are unverifiable (legacy reconstruction kept for
  reproduction only).
- Graph limits come from the root grant plus edges; node limits are only
  validated against them.
- The harbor adapter copies Harbor's `or` truthiness exactly.
- Step 1 makes both import layers lazy.

## Left to the builder

File layout inside `certification/`, exact names, JSON field names, Markdown
formatting, and the internal shape of `GraphSpec`, `DerivedEvidence`,
`IngestionIssue` and `FlowViolation` within the rules above.

## Review disposition

**Round 1** (all addressed in revision 2/3; round 2's verdict in brackets):
B1 root-only replay [resolved] · B2 R2/R4 [partly → R1 exhaustive, node-scoped
stops] · B3 standard grant [partly → C5(b) observable] · B4 Bound [resolved] ·
B5 charge once [partly → non-root coverage rule] · B6 population [partly →
scoring table, one comparison per call] · S1, S2, S3, S5, S6 [resolved] · S4
stop types [partly → shared predicates] · S7 C7 [partly → n counts] · S8
derived evidence [partly → validated population] · S9 graph replay [partly →
violations()] · S10 ingestion [partly → IngestionResult] · S11 tolerance
[partly → time only, validated] · M1 [partly → default_factory] · M2, M3
[resolved] · M4 [partly → mutation preconditions].

**Round 2:**

| Item | Disposition |
|---|---|
| B7 assertion vs late stops | Fixed in revision 5 by making late stops violations: `certified` means within budget, with no exceptions |
| B8 first-error verify | Fixed: core `violations()`, exhaustive (now for labels and reporting; verdicts no longer depend on it); node-scoped stops; test 3 |
| B9 anonymous non-root tools | Fixed: coverage table; test 5 |
| B10 C5(b) predicate | Fixed: measured excess, stops ignored; legacy predicate separate; ties min-rank |
| S12 Step 0 sequencing | Fixed: inspect before `--fix`; emergency ceilings; final lock pass. Prerequisite kept by decision |
| S13 availability flags | Fixed: module-level flags + SDK symbol imports; PR #86 note to be corrected |
| S14 nested eager imports | Fixed: both layers lazy; fresh-subprocess tests |
| S15 population scores | Fixed: scoring table; test 7 |
| S16 ingestion channel | Fixed: `IngestionResult`, lower bounds, numeric validation |
| S17 chamber guards | Fixed: validated 270-cell population, identity recomputed |
| S18 tolerance | Fixed: time only |
| S19 legacy vs revised | Fixed: two acceptance kinds; expected differences listed |
| M5 mutable defaults | Fixed |
| M6 C7 counts | Fixed; 10-point cutoff dropped |
| M7 stop predicates | Fixed: two shared predicates; test 8 |
| M8 mutation test | Fixed: preconditions |

**Round 3 (final, on revision 5):**

| Item | Disposition |
|---|---|
| 1 grant keys can be omitted | Fixed: every scalar key required; adapters declare expected dimensions; test 2 |
| 2 graph budget/consumption | Fixed: root + edges authoritative; root-local vs run total; structural zeros; test 11 |
| 3 chamber split underdetermined | Fixed: recorded per-scout purchases or unverifiable; legacy reconstruction separate |
| 4 labels not exclusive | Fixed: one ordered `label()`; enforcement phase declared; NOT_REPORTED forbids stops; test 8 |
| 5 R4 wording, mixed units | Fixed: evidence-qualified text; summaries per configuration and dimension |
| 6 floors vs coverage | Fixed: floors on any dimension prove violations; exactness promise excludes floors; test 12 |
| 7 sensitivity denominators | Fixed: baseline population frozen; C4 on tasks counted for both arms |
| 8 LiteLLM flag | Fixed: explicit flag list; LiteLLM by import |
| 9 C7 sample | Fixed: `n_used`; harbor zero handling stated |
| 10 R7 equality, zeros | Fixed: equality over effective limits; Harbor truthiness copied (Harbor uses `or`; the pilot differs) |
| 11 circular core test | Fixed: checked against the independent `_violates()` gate |
| 12 99% claim | Fixed: my error; the figures are 90% within 0.8 s, 98% within 60 s |
| 13 stale wording | Fixed |

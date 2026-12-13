# Spend Certification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A dependency-free `agent_contracts.certification` module that certifies each recorded agent run against the grant its harness applied, and reports how sensitive an arm comparison is to those grants, plus adapters for Terminal-Bench (Harbor), DABStep and the chamber corpus.

**Architecture:** Per-run verdicts come from the core `DelegationGraph` (a new exhaustive `violations()` method; single-node runs replay on a root-only graph). Time is checked per run. Every certificate keeps its input record, so a report can be rendered and re-verified from the report alone. A comparison layer applies an explicit population and scoring policy and computes C1–C7. Benchmark parsing lives in `evaluation/spend_certification/adapters/`, outside the shipped package.

**Tech Stack:** Python ≥3.12, stdlib (`dataclasses`, `enum`, `fractions`, `hashlib`, `json`); `agent_contracts.core`; pytest with the repo's **seeded-generator** property style (`random.Random` over `SEEDS`, as in `tests/core/test_delegation_graph_properties.py`; no Hypothesis, which is not a dependency), mypy `--strict`, ruff; pandas only in adapters.

**Spec:** `docs/superpowers/specs/2026-12-13-spend-certification-design.md` (revision 6). Executors read both; where this plan is silent, the spec governs.

**Revision 2 of this plan** folds in an independent review (Codex, 8 blockers / 16 should-fix / 5 minor). The fixes are inline; the disposition table is at the end.

## Global Constraints

- Shipped code (`src/agent_contracts/certification/`, `core/delegation_graph.py`) imports only the stdlib and `agent_contracts.core`. No pandas, no network, no LLM calls.
- `uv run mypy --strict --ignore-missing-imports` and `uv run ruff check` / `ruff format --check` clean on every task.
- Frozen `kw_only` dataclasses. Mapping fields are frozen **recursively** in `__post_init__` (`_freeze(value)`: dict → `MappingProxyType` of frozen values; list → tuple) via `object.__setattr__`. Serialisation never uses `dataclasses.asdict` (it cannot deep-copy mapping proxies); it uses the canonical serialiser from Task 6.
- `SCALAR_DIMENSIONS = ("tokens", "cost_usd", "tool_invocations", "iterations", "time_s")`; named tools are `"tool:<name>"`. **Count dimensions** are `tokens`, `tool_invocations`, `iterations` and every `tool:<name>`: their limits, allocations and consumption are `int` everywhere inside the module (adapters normalise with `as_count`; the model rejects a non-`int` count, including `5.0` and `True`).
- Counts compared exactly; cost with the core's `_COST_EPSILON = 1e-9`; `time_tolerance_s` (default `0.0`, finite, ≥ 0) is the only tolerance.
- Label strings exactly: `"stopped late"`, `"no stop recorded"`, `"stop status unknown"`; run label precedence `no stop recorded > stop status unknown > stopped late`.
- Report wording: "exceeded the grant as derived"; never "overran" or "violated its budget".
- Adapters read whitelisted config fields only; no adapter output (records, issues, derivation inputs, JSON, Markdown) may contain a value from a config `env` block.
- A record's identity is `RecordKey = (comparison, arm, task_id, repeat, attempt)`; `run_id` is display-only. Issues attach by `RecordKey`.
- Ratios and reversal classification use `fractions.Fraction` on integer counts; floats only for display. Tests compare displayed floats with `pytest.approx`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. `CLAUDE.md` is tracked as `claude.md`: `git add claude.md`.
- CI tests never read `runs/`, `runs-vps/` or third-party data; full-data tests are opt-in via `DABSTEP_RESULTS`, `TBENCH_DATA` + `TBENCH_TIMEOUTS`, `CHAMBER_ARCHIVE` and skip when unset. Historical figures are asserted as **integer counts**; a published percentage is compared only after rounding to its published precision.

## Review Focus

1. **Integral floats from Parquet/JSON** (`7211.0` tokens): adapters convert integral floats to `int`; a non-integral count is an ingestion error, never truncated. Test in Task 9 and Task 12.
2. **A comparison where filtering leaves nothing** (`complete_case` drops every task, or an arm has no records): C1 still reports; scoring outputs say "no eligible tasks" instead of raising `ZeroDivisionError`. Test in Task 8.
3. **`reference` names an arm not in the data**, or `compare_arms` receives one arm: a `ValueError` naming the arms present. Test in Task 8.
4. **Pipes, backticks and newlines in arm or task names** break Markdown tables: `to_markdown` escapes them. Test in Task 10.
5. **A Harbor directory with job-level `result.json` files, `config.json` siblings, and trials with no `agent_execution`**: job files are skipped and counted in `source_counts`; a trial without timing is unverifiable on `time_s`, not dropped. Test in Task 7.

---

## File Structure

| Path | Responsibility |
|---|---|
| `src/agent_contracts/__init__.py`, `src/agent_contracts/integrations/__init__.py` | Modify: lazy integration loading (Task 1) |
| `tests/fixtures/integration_surface.json` | Captured on `main` before Task 1: the public integration surface under each missing extra (Task 1) |
| `.github/workflows/ci.yml` | Add a base-install (no extras) import-isolation job (Task 1) |
| `src/agent_contracts/core/delegation_graph.py` | Modify: `FlowViolation`, `violations()`, refactored attribution (Task 2) |
| `src/agent_contracts/certification/__init__.py` | Public exports, grown task by task |
| `.../certification/model.py` | Records, grants, consumption, stops, issues, ingestion types, validation, `_freeze` (Task 3); `GraphSpec` (Task 11) |
| `.../certification/replay.py` | Conserved-dimension checking: root-only replay, charging, coverage, floors (Task 4); multi-node (Task 11) |
| `.../certification/checks.py` | Issue resolution, time check, `label()`, R1–R8, `RunCertificate`, `certify_run` (Task 5) |
| `.../certification/canonical.py` | Canonical JSON serialiser and `records_digest` (Task 6) |
| `.../certification/population.py` | `CertificationConfig`, attempt selection, manifest, scoring table, `certify_runs` (Task 6) |
| `.../certification/compare.py` | `compare_arms`, C1–C7 result types, `ComparisonReport` (Task 8) |
| `.../certification/records_io.py` | Generic JSONL record format: encode/decode records and issues, `write_records`, `load_records` (Task 9b; graphs in Task 11) |
| `.../certification/render.py` | Markdown and JSON (Task 10) |
| `evaluation/spend_certification/adapters/{__init__,harbor,dabstep,chamber}.py` | Adapters, each with `load()` and `legacy()` (Tasks 7, 9, 12) |
| `tests/certification/` | Module tests (`conftest.py` holds the `make_record(**overrides)` builder); `tests/core/test_delegation_graph_violations.py`; `tests/evaluation/test_spend_cert_{harbor,dabstep,chamber}.py`; `tests/test_import_isolation.py` |

---

## Phase 0 — dependency and hook refresh (branch `chore/deps-refresh-2026-12`, its own PR, merged before Phase 1)

### Task 0: Refresh dependencies and pre-commit hooks

**Files:** Modify `uv.lock`, `.pre-commit-config.yaml`, `pyproject.toml` (floors, dev ruff, any emergency ceiling), `claude.md` (dependency notes; correct the PR #86 "all six flags" sentence). Any files touched by reviewed autofixes. Scratch files go in the session scratchpad (`$SCRATCH` below), never the repo.

- [ ] **Step 1: Baselines on `main`, before anything moves.** `git switch -c chore/deps-refresh-2026-12 main`; `cp uv.lock $SCRATCH/uv.lock.before`; `git ls-files '*.py' | xargs uv run ruff check --no-fix --output-format=concise > $SCRATCH/ruff-before.txt` (exit status ignored) and the same with `--statistics > $SCRATCH/ruff-stats-before.txt`.
- [ ] **Step 2:** `uv lock --upgrade && pre-commit autoupdate`.
- [ ] **Step 3: Align linters before any autofix.** Set the ruff hook `rev` in `.pre-commit-config.yaml` to the ruff version the new lock resolves (`uv lock` output / `uv run ruff --version` after `uv sync --all-extras`), and raise the dev `ruff>=` floor if its minor moved.
- [ ] **Step 4: Inspect before any fix.** Re-run Step 1's two `ruff check --no-fix` commands into `ruff-after*.txt` and `diff` against the baselines. For every new diagnostic, read the rule's autofix semantics; for `UP042`-style changes confirm every stringification goes through `.value`. Record each new rule and the decision in the PR body.
- [ ] **Step 5:** `uv run pre-commit run --all-files`; re-run until clean; review the diff of every autofixed file against Step 4's decisions. If the resolved ruff changes later in this task, repeat Steps 3–5.
- [ ] **Step 6: Resolved-artifact diff.** A scratch script parses `uv.lock.before` and `uv.lock` with `tomllib` and prints the package count before/after and, per package: version before/after, added/removed, and the set of wheel platform tags (from each wheel filename) before/after. List every major bump, added/removed package and lost platform tag (check `claude-agent-sdk` `win_amd64`). Write the notable moves into `claude.md` under "Dependency Notes" as a dated subsection, and correct the PR #86 sentence (package-level `LANGGRAPH_AVAILABLE`/`LANGCHAIN_AVAILABLE` are `True` whenever the wrapper imports, so that check proved less than recorded).
- [ ] **Step 7:** Raise any declared floor below the tested `major.minor`; no new ceilings except Step 9's.
- [ ] **Step 8: Final pass on the final metadata.** `uv lock && uv sync --all-extras`, then:
  - `uv run pytest -q` → all pass (baseline: 1718 passed / 1 skipped);
  - `uv run mypy --strict --ignore-missing-imports src` → no errors; coverage ≥ 91% (`uv run pytest --cov=agent_contracts -q`);
  - defining-module flags, each `True`: `langchain.LANGCHAIN_AVAILABLE`, `langgraph.LANGGRAPH_AVAILABLE`, `google_adk.GOOGLE_ADK_AVAILABLE`, `claude_agent_sdk.CLAUDE_AGENT_SDK_AVAILABLE`, `causalchamber.CAUSAL_CHAMBER_AVAILABLE` (each `from agent_contracts.integrations import <module>`);
  - **the SDK symbols each wrapper actually imports** — read the `try:` import block of each integration module and import exactly those names. At minimum: `litellm.completion`; LangChain's gate imports plus `LLMResult`, `Runnable`; `langgraph.graph.StateGraph`; ADK `LlmAgent`, `Event`, `InMemoryRunner`, `RunConfig`; Claude SDK `query`, `AssistantMessage`, `ClaudeAgentOptions`, `HookMatcher`, `ResultMessage`; Causal Chamber `Dataset`, `ground_truth.graph`;
  - **offline construction:** construct each wrapper class that needs no credentials, copying the constructor calls the existing `tests/integrations/` tests use, with sockets blocked;
  - the ADK `BaseAgentConfig` deprecation is still only a warning.
- [ ] **Step 9 (only if needed):** an integration broken beyond a one-line fix gets `pkg<X.Y` in `pyproject.toml` with `# emergency ceiling: <issue URL>` and a GitHub issue; then **return to Step 6** (re-run the artifact diff on the new lock) and Step 8.
- [ ] **Step 10:** Commit (`chore(deps): refresh lock and pre-commit hooks`), push, open the PR, wait for CI green and merge. Phase 1 starts from the merged `main`.

---

## Phase 1 — certification (branch `feat/spend-certification` from the merged `main`)

### Task 1: Lazy integration loading; no network on import

**Files:** Modify `src/agent_contracts/__init__.py:84-114`, `src/agent_contracts/integrations/__init__.py`, `.github/workflows/ci.yml`. Create `tests/test_import_isolation.py`, `tests/fixtures/integration_surface.json`. First commit of the branch also adds the spec, this plan and the untracked pilot scripts in `evaluation/spend_certification/`.

**Interfaces:** Produces: **byte-for-byte unchanged public behaviour** — every name in `agent_contracts.__all__`'s integration part (`ContractedLLM`, `LITELLM_AVAILABLE`, `LANGCHAIN_AVAILABLE`, `ContractedChain`, `create_contracted_chain`) and every name in `integrations.__all__` (including the `LangChainContractedLLM` alias) resolves to the same value, `None` stub or flag as on `main`, under every combination tested below — now on first attribute access. The aggregate flags keep their current semantics (LangChain/LangGraph `True` whenever the wrapper imports; ADK/Claude/Chamber re-check the defining-module flag; LiteLLM `True` iff the wrapper imports).

- [ ] **Step 1:** `git switch -c feat/spend-certification main && git add docs/superpowers/specs/2026-12-13-spend-certification-design.md docs/superpowers/plans/2026-12-13-spend-certification.md evaluation/spend_certification/ && git commit -m "docs: spend certification design, plan and pilot scripts"`.
- [ ] **Step 2: Capture the current surface, before touching code.** A script run on this commit, once per scenario in a fresh subprocess, records for every public integration name in both initialisers, keyed `"<initialiser module>:<name>"` (e.g. `agent_contracts:ContractedLLM`, `agent_contracts.integrations:ContractedLLM`), `{"is_none": bool, "value": <bool for flags>, "type": type(v).__name__, "qualname": <module.qualname for classes/functions>}`, plus `"aliases"`: groups of keys bound to the same object (`id` equality), e.g. `LangChainContractedLLM` with `ContractedChainLLM`. Scenarios: `none` (all extras present), and one per blocked SDK, set with `sys.modules[mod] = None` before importing: `litellm`, `langchain_core`, `langgraph`, `google.adk`, `claude_agent_sdk`, `causalchamber`. Save as `tests/fixtures/integration_surface.json` (scenario → name → record) and commit it with the script's source in its docstring.
- [ ] **Step 3: Failing tests** in `tests/test_import_isolation.py`. Each runs CODE via `subprocess.run([sys.executable, "-c", CODE], capture_output=True, text=True)` and asserts `proc.returncode == 0, proc.stderr`. A `BLOCK` prelude patches `socket.socket.connect` and `socket.create_connection` to raise `RuntimeError("network")`.
  - `test_core_import_loads_no_integration` (BLOCK): `import agent_contracts.core.delegation_graph` → no `sys.modules` key starts with `agent_contracts.integrations`.
  - `test_top_level_import_opens_no_socket` (BLOCK): `import agent_contracts` → same assertion.
  - `test_single_integration_loads_only_itself` (BLOCK): `import agent_contracts.integrations.langgraph` → the set of loaded integration **wrappers** (`agent_contracts.integrations.<name>` with `<name>` not starting with `_`) is exactly `{"agent_contracts.integrations.langgraph"}`; private helpers such as `_token_utils` (imported by `langgraph.py:53`) are allowed.
  - `test_surface_matches_main[scenario]` (no BLOCK; parametrised over the fixture's scenarios): with the scenario's SDK blocked, resolving every recorded key gives the recorded record, and every alias group is still one object (`is`). This test passes on the eager code too; it guards the refactor.
- [ ] **Step 4:** `uv run pytest tests/test_import_isolation.py -q` → the first three FAIL, the surface tests PASS.
- [ ] **Step 5:** Replace each `try/except ImportError` block in both initialisers with a module-level `__getattr__(name: str) -> object` backed by a table `name -> resolver`; each resolver reproduces its current block exactly (including the ADK/Claude/Chamber flag re-check and the LangChain alias); cache with `globals()[name] = value`. Keep `__all__`; add `__dir__`. Add `if TYPE_CHECKING:` imports of the same names. `agent_contracts.templates` stays eager.
- [ ] **Step 6: Base-install job.** Add a CI job `import-isolation-base` (same pinned actions as `test`): `uv sync --dev --frozen` (no extras), then `uv run pytest tests/test_import_isolation.py tests/certification -q -k "not surface_matches_main"`. If collection imports an extra, move that import, don't skip.
- [ ] **Step 7:** `uv run pytest tests/test_import_isolation.py -q` → PASS; `uv run pytest -q` → full suite passes; mypy clean.
- [ ] **Step 8:** Commit `refactor: load integrations lazily so core imports touch no network`.

### Task 2: Exhaustive `DelegationGraph.violations()`

**Files:** Modify `src/agent_contracts/core/delegation_graph.py` (`_raise_flow_error` 592-673, `check_node` 487-497, `verify` 500-516). Create `tests/core/test_delegation_graph_violations.py`.

**Interfaces:** Produces:
```python
@dataclass(frozen=True)
class FlowViolation:
    node_id: str
    dimension: str            # "tokens" | "cost_usd" | "tool_invocations" | "iterations" | "tool:<name>" | "unknown"
    in_flow: float | None     # None = the in-flow does not declare that tool
    consumed: float
    out_flow: float
    deficit: float
DelegationGraph.violations(self) -> list[FlowViolation]   # every node (abandoned included), every dimension, node order then the existing dimension order
```

- [ ] **Step 1: Snapshot messages on the unchanged code.** For three graphs (scalar token overspend at a child; undeclared tool at a child; per-tool overspend), record `str(exc)` and every attribute of the `FlowConservationError` from `verify()`, and the same for two **allocation-time** errors (`allocate()` over-funding a child; `seal()` rejecting a non-propagated per-tool limit, if it raises `FlowConservationError`); paste them as literals into `test_error_messages_unchanged`.
- [ ] **Step 2: Failing tests.** Remember `allocate()` defaults every unstated scalar to **0**, and `add_tool_invocation(name)` increments both the aggregate and the named count.
  - `test_two_dimensions_both_reported`: root `tokens=100, tool_invocations=40`, sealed, root charged 110 tokens and 50 calls → `[(v.node_id, v.dimension) for v in g.violations()] == [("root","tokens"), ("root","tool_invocations")]`.
  - `test_two_nodes_both_reported`: root funds `a` and `b` with `tokens=10` each; both consume 11 → node ids `["a","b"]`.
  - `test_clean_graph_empty`: within limits → `[]`.
  - `test_undeclared_tool_at_child`: child funded `tokens=10, tool_invocations=5`, one `add_tool_invocation("write")` → exactly one violation, `dimension == "tool:write"`, `in_flow is None`.
  - `test_undeclared_tool_with_zero_aggregate`: child funded `tokens=10` only, one `write` call → exactly two: `("child","tool_invocations")` with `in_flow == 0, deficit == 1`, and `("child","tool:write")` with `in_flow is None`.
  - `test_scalar_and_named_together`: one node over on `tokens` and on a declared `tool:search` → both, in dimension order.
  - `test_abandoned_node_reported`: an abandoned node over its frozen pre-refund in-flow is listed.
  - `test_cost_epsilon`: cost limit 1.0, consumed `1.0 + 5e-10` → `[]`; `1.0 + 2e-9` → one violation.
  - `test_error_messages_unchanged`: Step 1's literals.
  - **Seeded properties** over `SEEDS`, building graphs with `_random_dag`, `_grant` and `_saturate` imported from `tests.core.test_delegation_graph_properties` (`_random_dag` returns an **unsealed** graph: call `graph.seal()` before `_saturate`, as the existing tests do at lines 280 and 310), then perturbing consumption with the same `rng` (random extra tokens, cost near epsilon, undeclared tool calls, abandoning a random node):
    - `test_verify_raises_iff_violations`: `bool(g.violations()) == raises(g.verify)`, and when raising, the error's `(node_id, dimension)` equals `g.violations()[0]`'s.
    - `test_violations_match_violates_gate`: for every node `n`, `any(v.node_id == n for v in g.violations()) == g._violates(n, **dict(zip(("in_flow", "consumed", "out_flow"), g._flow_state(n))))`.
    - `test_violations_exact_oracle`: for each node, an **independent test oracle** computes the violating dimension set straight from `_flow_state(n)` (scalars: `in is not None and consumed + out > in`, cost with epsilon; named: undeclared-with-use at non-root, or `consumed + out > in`); assert `{v.dimension for v in g.violations() if v.node_id == n}` equals it exactly, deficits equal, and `"unknown"` never appears.
- [ ] **Step 3:** `uv run pytest tests/core/test_delegation_graph_violations.py -q` → FAIL (`violations` missing).
- [ ] **Step 4:** Refactor `_raise_flow_error`'s body into `_attribute(self, name, *, in_flow, consumed, out_flow) -> list[FlowViolation]` that appends instead of raising, returning `[FlowViolation(name, "unknown", None, 0, 0, 0)]` only where the old code reached its catch-all. `_raise_flow_error` raises `FlowConservationError` from `_attribute(...)[0]` with its existing message text per `kind`. `violations()` loops `self._nodes`, calls `_flow_state`, and extends with `_attribute` when `_violates` is true. `verify()` keeps its docstring and raises on the first violation.
- [ ] **Step 5:** New tests PASS; `uv run pytest tests/core -q` → every pre-existing test passes unchanged; mypy clean.
- [ ] **Step 6:** Commit `feat(core): DelegationGraph.violations() lists every flow violation`.

### Task 3: Data model and validation

**Files:** Create `src/agent_contracts/certification/__init__.py`, `model.py`; `tests/certification/__init__.py`, `conftest.py`, `test_model.py`.

**Interfaces:** Produces, in `model.py` (fields exactly as spec "Data model", plus the following):
```python
SCALAR_DIMENSIONS: tuple[str, ...]
COUNT_DIMENSIONS: frozenset[str]                 # tokens, tool_invocations, iterations; plus any "tool:<name>"
def is_count(dimension: str) -> bool
class Bound(StrEnum); class Coverage(StrEnum); class StopStatus(StrEnum)
Limit.value: int | float | None                  # int for count dimensions
Grant.phase: Mapping[str, str] = field(default_factory=dict)   # dimension -> enforcement phase; missing = "agent"
Stop(*, dimension: str, phase: str, node: str = "root", source_event: str)   # all keyword-only
class RecordKey(NamedTuple): comparison: str; arm: str; task_id: str; repeat: str; attempt: int   # repeat is str, as the spec's RunRecord and manifest cells
RunRecord.key -> RecordKey                       # property
@dataclass(frozen=True, kw_only=True) class DerivedEvidence: method: str; calibration: str; population: str; evidence: str; checked: bool
    def complete(self) -> bool                   # every str non-empty and checked
@dataclass(frozen=True, kw_only=True) class IngestionIssue:
    source: str; message: str
    key: RecordKey | None = None                 # None = unattributable
    dimensions: frozenset[str] = frozenset()     # empty with a key = every dimension
    node: str | None = None                      # None = every node; else only that node's checks
@dataclass(frozen=True, kw_only=True) class IngestionResult:
    records: tuple[RunRecord, ...]; issues: tuple[IngestionIssue, ...]; source_counts: Mapping[str, int]
    adapters: Mapping[str, str]                  # adapter name -> version, e.g. {"harbor": "1"}
    recommended_time_tolerance_s: float = 0.0
    notes: tuple[str, ...] = ()                  # informational (e.g. an allowed untested revision); never affects verdicts or coverage
class IngestionError(ValueError)                 # fatal problems
def as_count(value: object, *, field: str) -> int | None   # None passes; int; integral float -> int; bool/negative/fractional/NaN/inf -> IngestionError naming field
def _freeze(value: object) -> object             # recursive
```
`RunRecord.graph` is typed `object | None` until Task 11 replaces it with `GraphSpec | None`.

- [ ] **Step 1: Failing tests** (`test_model.py`; `conftest.py` defines `make_record(**overrides)` returning a fully observed single-node record with FINITE limits `tokens=1000, cost_usd=1.0, tool_invocations=40, iterations=10, time_s=600` and consumption within all of them):
  - `test_grant_requires_every_scalar_key`: a grant with only `tokens` raises `ValueError` naming the four missing keys.
  - `test_grant_rejects_unknown_key`: `"wallclock"` raises; `"tool:search"` is accepted.
  - `test_limit_value_iff_finite`: `Limit(bound=FINITE)` raises; `Limit(bound=UNBOUNDED, value=3)` raises; `value=-1`, `value=float("nan")` raise.
  - `test_count_limits_are_ints`: a FINITE `tokens` or `tool:search` limit of `5.0` or `True` raises; `cost_usd=0.5` passes; `0` passes (explicit zero).
  - `test_mappings_frozen_deeply`: `record.provenance["x"] = "y"` raises `TypeError`; mutating a nested dict that was passed in (e.g. `derivation.inputs["agent"]["x"]`) changes nothing in the record.
  - `test_not_reported_forbids_stops`: `stop_status=NOT_REPORTED` with non-empty `stops` raises.
  - `test_stop_keyword_only`: `Stop("time_s", "agent")` raises `TypeError`.
  - `test_exhaustive_coverage_sums`: `per_tool={"a": 3}`, `tool_invocations=4`, EXHAUSTIVE raises; PARTIAL passes; `sum(per_tool) > tool_invocations` raises for any coverage.
  - `test_floor_caps_coverage`: `"tool:a"` in `lower_bound` with EXHAUSTIVE raises; a named floor above an exact aggregate raises.
  - `test_as_count`: `as_count(7211.0, field="tokens") == 7211`; `1.5`, `True`, `-1`, `float("inf")` raise `IngestionError` whose message names `tokens`; `None` → `None`.
  - `test_score_and_elapsed_validated`: `score=float("nan")` and `elapsed_s=-1` raise.
  - `test_derived_evidence_complete`: `checked=True` with an empty `calibration` → `complete() is False`.
- [ ] **Step 2:** `uv run pytest tests/certification/test_model.py -q` → FAIL.
- [ ] **Step 3:** Implement `model.py`; validation in each `__post_init__`. Export the model names from `certification/__init__.py` (each later task adds its own exports).
- [ ] **Step 4:** PASS; mypy clean. Add `import agent_contracts.certification` to the BLOCK isolation tests in `tests/test_import_isolation.py` (`test_certification_import_isolated`: no integration module loaded, no socket).
- [ ] **Step 5:** Commit `feat(certification): run record data model`.

### Task 4: Conserved-dimension replay (single node)

**Files:** Create `certification/replay.py`, `tests/certification/test_replay.py`.

**Interfaces:**
- Consumes: Task 2 `violations()`, Task 3 model.
- Produces (node-scoped from the start, so Task 11 adds no new shape):
```python
@dataclass(frozen=True, kw_only=True)
class Excess:
    node: str; dimension: str; phase: str
    limit: int | float | None        # effective in-flow; None = tool not declared at this node
    used: int | float                # the node's OWN consumption (exact, or the floor)
    out_flow: int | float            # committed onward (0 for a single node)
    excess: int | float              # used + out_flow - (limit or 0): raw excess
    tolerance: float                 # 0 except time
    beyond_tolerance: int | float    # excess - tolerance
    floor: bool                      # proven from a lower bound
Check = tuple[str, str]                                  # (node, dimension)
@dataclass(frozen=True, kw_only=True)
class ReplayResult:
    excesses: tuple[Excess, ...]
    checked: frozenset[Check]                            # compared (exact or proven floor)
    unverifiable: Mapping[Check, str]                    # -> reason
def replay(record: RunRecord, *, skip: frozenset[tuple[str | None, str]] = frozenset()) -> ReplayResult   # time_s is not handled here; skip = (node, or None for every node; dimension) pairs made unverifiable by issues
```

- [ ] **Step 1: Failing tests** (`make_record` with overrides):
  - `test_time_only_grant_with_tokens_checks_nothing_conserved`: tokens/cost/tools/iterations UNBOUNDED, `tokens=10_000` → `excesses == ()`, `checked == frozenset()`.
  - `test_tool_cap_40_41`: cap 40 → 40 calls clean, `("root","tool_invocations") in checked`; 41 → one `Excess(dimension="tool_invocations", limit=40, used=41, out_flow=0, excess=1, beyond_tolerance=1, floor=False)`.
  - `test_named_once`: `tool_invocations=16, per_tool={"search": 16}`, EXHAUSTIVE, `tool:search` limit 16 → clean (16 charged, not 32).
  - `test_mixed_coverage_charging`: aggregate exact 16, `per_tool={"search": 10, "write": 6}`, `"tool:write"` in `lower_bound` (PARTIAL), aggregate limit 16 → clean: `search` charged 10 by name, 6 anonymously, the `write` floor never charged; aggregate limit 15 → excess 1.
  - `test_partial_absent_tool_unverifiable`: limit on `tool:write`, `per_tool={"search": 3}`, PARTIAL → `("root","tool:write") in unverifiable`; a `tool:search` limit of 2 → excess.
  - `test_exhaustive_absent_tool_is_zero`: same with EXHAUSTIVE → `tool:write` checked, clean.
  - `test_unknown_limit_unverifiable` and `test_finite_limit_missing_consumption_unverifiable`.
  - `test_floor_proves_violation`: `tool_invocations=41` in `lower_bound`, cap 40 → `Excess(floor=True)`; 39 → unverifiable.
  - `test_named_floor_with_unknown_aggregate` (spec test 12): `tool_invocations=None`, `per_tool={"write": 6}`, `"tool:write"` in `lower_bound`, PARTIAL, limit 5 → excess with `floor=True`.
  - `test_derived_needs_complete_evidence`: tokens in `derived` with `checked=False` → unverifiable; with `checked=True` but empty `population` → unverifiable; complete → checked.
  - `test_skip_marks_unverifiable`: `skip={(None, "tokens")}` on an over-budget token record → no token excess, `("root","tokens")` unverifiable with reason `"ingestion issue"`.
  - `test_cost_epsilon`: limit 1.0, used `1.0 + 5e-10` → clean; `+2e-9` → excess; a cost **floor** of `1.0 + 5e-10` → unverifiable, `1.0 + 2e-9` → excess with `floor=True`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement `replay`. Build the root contract from FINITE limits only:
  ```python
  root = Contract(id=f"replay:{record.run_id}", name="certification replay",
                  resources=ResourceConstraints(tokens=..., cost_usd=..., tool_invocations=..., iterations=..., per_tool_limits=...))
  graph = DelegationGraph(root); graph.seal()
  usage = graph.monitor_for(DelegationGraph.ROOT).usage
  ```
  Charge exact (non-floor, recorded, non-skipped) values: named calls by name for exact named counts, then `aggregate - sum(exact named charged)` anonymously; named floors are never charged. Floors (`record.consumption.lower_bound`) are compared directly: `floor + out_flow > limit` (cost: `> limit + _COST_EPSILON`) → `Excess(floor=True)`; otherwise unverifiable. Map `violations()` to `Excess`; node `"root"`; `phase = record.grant.phase.get(dim, "agent")`.
- [ ] **Step 4:** PASS; mypy clean.
- [ ] **Step 5:** Commit `feat(certification): root-only replay of conserved dimensions`.

### Task 5: Per-run checks, issue resolution and verdict

**Files:** Create `certification/checks.py`, `tests/certification/test_checks.py`.

**Interfaces:**
- Consumes: `replay`, `Excess`, model.
- Produces:
```python
class Verdict(StrEnum): CERTIFIED = "certified"; VIOLATED = "violated"; UNVERIFIABLE = "unverifiable"
class Label(StrEnum): STOPPED_LATE = "stopped late"; NO_STOP = "no stop recorded"; UNKNOWN = "stop status unknown"
@dataclass(frozen=True, kw_only=True)
class Finding:
    check: str                       # "R1" | "R2" | "R5" | "R6" | "R7" | "derived"
    severity: Literal["violation", "unverifiable", "info"]
    evidence: str
    node: str | None = None; dimension: str | None = None; phase: str | None = None
    label: Label | None = None; excess: Excess | None = None
    source_event: str | None = None  # raw stop event, kept beside the readable evidence
    r7_fired: bool = False
    derivation_inputs: Mapping[str, object] = field(default_factory=dict)
@dataclass(frozen=True, kw_only=True)
class RunCertificate:
    record: RunRecord                # the input itself: reports render and re-verify from it
    verdict: Verdict; label: Label | None
    findings: tuple[Finding, ...]; excesses: tuple[Excess, ...]
    checked: frozenset[Check]; unverifiable: Mapping[Check, str]
    issues: tuple[IngestionIssue, ...]
def describe_stop(stop: Stop) -> str                 # "agent timeout", "agent token stop", "agent tool-call stop", else "<phase> stop"
def matching_stop(record: RunRecord, excess: Excess) -> Stop | None   # same dimension, phase and node
def label(record: RunRecord, excess: Excess) -> Label
def run_label(labels: Iterable[Label]) -> Label | None                 # precedence rule
def certify_run(record: RunRecord, *, time_tolerance_s: float = 0.0, issues: Sequence[IngestionIssue] = ()) -> RunCertificate
```
Issue resolution: `issues` are this record's per-run issues (`issue.key == record.key`). Their `(node, dimension)` targets (all dimensions when `dimensions` is empty; all nodes when `node` is None) are passed to `replay(skip=...)` and skipped in the time check, **except** that a floor in `record.consumption.lower_bound` that proves an excess is still reported (an issue never hides a proven violation). Violations on unaffected dimensions stand. Each issue also yields an `R5` finding quoting its message.

Time: `Excess(node="root", dimension="time_s", phase=..., limit, used=elapsed, out_flow=0, excess=elapsed - limit, tolerance=t, beyond_tolerance=elapsed - limit - t, floor="time_s" in record.consumption.lower_bound)`, flagged when `beyond_tolerance > 0`. A time floor within `limit + t` is unverifiable, never certified.

- [ ] **Step 1: Failing tests:**
  - `test_within_time_certified` and `test_tolerance_boundary`: limit 600, tolerance 60 → 660 certified; 660.5 violated with `excess == 60.5`, `beyond_tolerance == 0.5`.
  - `test_raw_and_beyond_tolerance`: 690 s, limit 600, tolerance 60 → `excess == 90`, `beyond_tolerance == 30`, and the finding evidence contains both `"90"` and `"30"`.
  - `test_matching_timeout_stopped_late`: 690 s with `Stop(dimension="time_s", phase="agent", source_event="AgentTimeoutError")`, OBSERVED, tolerance 0 → violated, `label == Label.STOPPED_LATE`; evidence contains `"matching agent timeout recorded"` and `"exceeded the grant by 90 s"`, not `"overran"`; `finding.source_event == "AgentTimeoutError"`.
  - `test_time_floor`: `elapsed_s=590` in `lower_bound`, limit 600 → `UNVERIFIABLE`; `700` floor → violated, `excess.floor is True`.
  - `test_two_excesses_run_label` (spec test 3): token excess with a matching stop + tool excess without → two violation findings labelled stopped late / no stop recorded; run label `NO_STOP`.
  - `test_verifier_timeout_does_not_match` (spec test 8): agent excess with only a verifier-phase stop → `NO_STOP`; a stop on the wrong `node` → `NO_STOP`.
  - `test_not_reported_unknown`: NOT_REPORTED + excess → `Label.UNKNOWN`.
  - `test_run_label_precedence`: `run_label([STOPPED_LATE, UNKNOWN]) == UNKNOWN`; `run_label([UNKNOWN, NO_STOP]) == NO_STOP`; `run_label([]) is None`.
  - `test_nothing_to_certify`: every limit UNBOUNDED/N/A → `UNVERIFIABLE` with reason `"nothing to certify"`.
  - `test_violation_beats_unverifiable`: one proven excess + one unverifiable dimension → `VIOLATED`.
  - `test_issue_makes_dimension_unverifiable`: a clean-looking record plus a per-run issue on `tokens` → `UNVERIFIABLE` (not certified), with an `R5` finding quoting the issue.
  - `test_issue_does_not_hide_independent_violation`: an issue on `tokens` plus a 41/40 tool excess → `VIOLATED`.
  - `test_issue_does_not_hide_proven_floor`: an issue on `tool_invocations` plus `tool_invocations=41` in `lower_bound` → `VIOLATED`.
  - `test_whole_run_issue`: an issue with empty `dimensions` → every dimension unverifiable.
  - `test_missing_elapsed_unverifiable` and `test_requested_vs_executed_info` (205 requested, 16 executed, cap 40 → certified + one `info` finding `R6`).
  - `test_r7_effective_equality`: `standard_grant` with equal limits but a different `Derivation` → no R7; time 900 vs 100 → an `R7` info finding whose evidence names `time_s` and both values.
  - `test_r3_unknown_standard`: `standard_grant=None` → evidence says `"of unknown standing"`, never `"standard"`.
  - `test_floor_wording`: a floor excess's evidence contains `"by at least"`.
  - `test_r7_lists_inputs`: applied `agent_timeout_multiplier=9`, standard `1` → the R7 evidence names `agent_timeout_multiplier` with both values.
  - `test_r3_evidence`: a no-stop excess on a run where R7 fired → `finding.r7_fired is True`, evidence says the grant is non-standard, `finding.derivation_inputs == record.grant.derivation.inputs`.
  - `test_derived_disclosed`: a record whose tokens are derived with complete evidence → certified, and a `"derived"` info finding names the method and calibration.
  - `test_certificate_keeps_record`: `certify_run(r).record is r` for a clean run with no findings.
  - **Seeded mutation** over `SEEDS`: from `make_record()`, raising one randomly chosen dimension past `limit + tolerance` (counts by 1, cost by `2e-9`, time by `t + 0.5`) → `VIOLATED`; staying at the boundary → `CERTIFIED`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Implement. `R3`/`R4`/`R8` are the labels, not separate findings. Evidence templates (exact):
  - excess: `"recorded {dim} exceeds the grant as derived by {adapter} by {excess} ({beyond_tolerance} beyond the {tolerance} tolerance)"` (tolerance clause only for time) +
    - `"; no stop recorded; grant is {standard | non-standard (R7) | of unknown standing (no standard grant)}"`,
    - `"; matching {describe_stop(stop)} recorded; measured {phase} duration exceeded the grant by {excess} s"` (time) or `"; matching {describe_stop(stop)} recorded"` (other dimensions),
    - `"; the source does not report stops"`.
  - A floor excess says `"by at least {excess}"`, never `"by {excess}"`.
  - R7: `"applied grant differs from the standard grant on {dims}: {dim} {applied} vs {standard}, ...; derivation inputs differ on {keys}: {key} {applied} vs {standard}, ..."` (the inputs clause lists every differing `Derivation.inputs` key, or `"none"`).
- [ ] **Step 4:** PASS; mypy clean.
- [ ] **Step 5:** Commit `feat(certification): per-run checks, labels, issues and verdicts`.

### Task 6: Configuration, population, canonical form and `certify_runs`

**Files:** Create `certification/canonical.py`, `certification/population.py`, `tests/certification/test_canonical.py`, `tests/certification/test_population.py`.

**Interfaces:**
- Produces:
```python
# canonical.py
def canonical(value: object) -> object          # JSON-ready: mappings key-sorted, frozensets sorted, tuples -> lists, enums -> value, floats via repr
def records_digest(records: Iterable[RunRecord]) -> str   # sha256 hex of json.dumps(canonical(sorted by key), sort_keys=True, separators=(",", ":"))
# population.py
@dataclass(frozen=True, kw_only=True)
class CertificationConfig: ...                   # fields exactly as spec "Outputs"; attempt and missing have no defaults;
                                                 # __post_init__ validates the literals, threshold in [0, 1], tolerance finite and >= 0
@dataclass(frozen=True, kw_only=True)
class Population: raw: int; selected: int; discarded_attempts: int; expected: int | None; absent: int | None; scored: int; unscored: int
@dataclass(frozen=True, kw_only=True)
class CertificationReport:
    certificates: tuple[RunCertificate, ...]     # every attempt, selected or not
    selected: frozenset[RecordKey]               # the attempts the comparison uses
    unattributable: tuple[IngestionIssue, ...]
    coverage_complete: bool                      # False iff any unattributable issue
    source_counts: Mapping[str, int]
    adapters: Mapping[str, str]
    config: CertificationConfig
    effective_time_tolerance_s: float
    digest: str                                  # records_digest of all input records
    population: Mapping[str, Mapping[str, Population]]   # comparison -> arm (Task 6 fix-round ruling)
    notes: tuple[str, ...]
def select_attempts(records: Sequence[RunRecord], policy: Literal["last", "first"]) -> tuple[list[RunRecord], int]
def task_scores(records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]) -> dict[str, dict[str, Fraction]]   # arm -> task -> score, after the scoring table
def certify_runs(data: IngestionResult, config: CertificationConfig) -> CertificationReport
def rank(scores: Mapping[str, Fraction]) -> dict[str, int]     # minimum rank on ties
def population(records: Sequence[RunRecord], config: CertificationConfig, arms: Sequence[str]) -> dict[str, Population]
```
`certify_runs` checks key uniqueness (duplicate `RecordKey` → `IngestionError`), rejects a per-run issue whose key matches no record (`IngestionError`), routes each record's issues to `certify_run`, and uses `config.time_tolerance_s`. When it differs from `data.recommended_time_tolerance_s`, a note says so with both values.

- [ ] **Step 1: Failing tests:**
  - `test_canonical_order_independent`: the digest is equal under record order and dict insertion order; it changes when one token count changes; frozensets serialise sorted; a record containing nested mapping proxies serialises.
  - `test_config_validated`: `attempt="latest"`, `missing="drop"`, `solved_threshold=1.5`, `time_tolerance_s=-1` or `inf` each raise `ValueError`.
  - `test_duplicate_identity_fatal`: two records with an identical `RecordKey` → `IngestionError`.
  - `test_issue_for_unknown_key_fatal`.
  - `test_issue_routed`: a per-run token issue on one record → that certificate `UNVERIFIABLE`, others untouched.
  - `test_unattributable_marks_coverage`: one unattributable issue + a complete-looking manifest → `coverage_complete is False`, the issue listed.
  - `test_retry_selection`: attempts 1 and 2 → `"last"` selects 2, `"first"` selects 1, `discarded_attempts == 1`; both attempts appear in `certificates`; `selected` holds only the chosen key.
  - `test_scoring_table` (spec test 7): manifest of 3 repeats; A = {solved, unscored, absent}, B = 3 solved → A's task score `Fraction(1, 3)`, `1`, `1` under `as_failure`, `exclude`, `complete_case`.
  - `test_task_weighted`: task t1 solved once (1 repeat), task t2 failed three times (3 repeats) → arm mean `Fraction(1, 2)` (trial-weighted would be `1/4`).
  - `test_complete_case_drops_for_every_arm`: arm A has only unscored cells for task t → t absent from both arms' scores.
  - `test_manifest_only_arm`: an arm present only in the manifest → every cell absent; under `complete_case` every task drops; `Population.absent` counts them.
  - `test_no_manifest_disclosed`: `manifest=None` → `Population.expected is None` and a note says absent cells cannot be counted.
  - `test_unscored_violation_certified`: an unscored violated run appears in `certificates` with `VIOLATED` under every policy.
  - `test_tie_ranks`: `rank({a: ½, b: ½, c: ⅕})` → `1, 1, 3`.
  - `test_tolerance_note`: `recommended_time_tolerance_s=60`, config 0 → a note naming both.
- [ ] **Step 2:** FAIL. **Step 3:** implement (task-weighted: mean over a task's cells, then unweighted mean over tasks, in `Fraction`). **Step 4:** PASS; mypy clean.
- [ ] **Step 5:** Commit `feat(certification): population rules, canonical digest and certify_runs`.

### Task 7: Harbor (Terminal-Bench) adapter

**Files:** Create `evaluation/spend_certification/adapters/__init__.py`, `adapters/harbor.py`; `tests/evaluation/test_spend_cert_harbor.py` (with a `write_trial(tmp_path, ...)` helper producing Harbor-shaped `result.json`/`config.json`).

**Interfaces:**
```python
HARBOR_ADAPTER = ("harbor", "1")
TIME_TOLERANCE_S = 60.0
TESTED_REVISIONS: frozenset[str]          # the terminal-bench 2.0 commit(s) the pilot ran against, from the timeouts file
def harbor_timeout(base: float, cfg: Mapping[str, Any]) -> float   # Harbor trial.py:110-117 exactly, `or` truthiness
def load(data_dir: Path, timeouts: Mapping[str, Any], *, model: str, allow_untested: bool = False) -> IngestionResult   # recommended_time_tolerance_s = 60
def config(**fields: Any) -> CertificationConfig   # CertificationConfig(time_tolerance_s=TIME_TOLERANCE_S, **fields)
def legacy(data: IngestionResult) -> dict[str, dict[str, int]]  # the pilot's predicates per arm, computed from the adapter's records
```
`timeouts` is the whole timeouts JSON (`{"commit": ..., "tasks": {...}}`). Mapping (from the spec's adapter table): `comparison = f"terminal-bench-2.0/{model}"`; `arm` = submission dir name; `task_id` normalised `removeprefix("terminal-bench/").replace(".", "-")`; `repeat` = `str` of the 1-based rank of `started_at` within (arm, task); `attempt = 1`. Config source: the `config` embedded in `result.json` (as the pilot reads it), including nested `agent` overrides; a sibling `config.json` that differs on a whitelisted field → per-run issue on `time_s`. Grant: `time_s` FINITE `harbor_timeout(...)`, all other scalars UNBOUNDED, `phase = {"time_s": "agent"}`; a non-positive applied grant → `IngestionError`. `standard_grant` time = base. Stops: `AgentTimeoutError → Stop(dimension="time_s", phase="agent", source_event=...)`, `VerifierTimeoutError → phase="verifier"`, `AgentSetupTimeoutError`/`EnvironmentStartTimeoutError → phase="setup"`; `stop_status = OBSERVED`. Tokens = input + output only when both present and output > 0, else None; cost None when ≤ 0. `score` = `verifier_result.rewards.reward` (None → unscored). `Derivation`: `adapter="harbor"`, `harness_version` = the Harbor version field the trial records if the whitelisted `result.json` has one, else `"unrecorded"` with an `IngestionResult.notes` entry saying the formula was read from Harbor `trial.py` at the commit cited in the adapter docstring; `benchmark_revision` = commit, `inputs` = only `timeout_multiplier`, `agent_timeout_multiplier`, `override_timeout_sec`, `max_timeout_sec`, `base`.

- [ ] **Step 1: Failing tests:**
  - `test_harbor_timeout_formula`: `(900, {}) → 900`; `agent_timeout_multiplier=9.0, timeout_multiplier=1.0 → 8100`; `override_timeout_sec=0 → 900` (truthiness); `max_timeout_sec=600 → 600`; `max_timeout_sec=0 → 900` (a zero cap falls back to no cap, by truthiness); `agent_timeout_multiplier=None, timeout_multiplier=2 → 1800`; `agent_timeout_multiplier=0.0 → 0.0` (mirrors Harbor) and `load` on such a trial → `IngestionError`.
  - `test_task_normalisation`: `"terminal-bench/adaptive-rejection-sampler"` → `adaptive-rejection-sampler`; the real pair `"terminal-bench/install-windows-3-11"` (trial) and `"install-windows-3.11"` (timeouts key) meet at `install-windows-3-11`.
  - `test_name_collision_fatal`: tasks `a.b` and `a-b` in `timeouts["tasks"]` → `IngestionError`.
  - `test_unmatched_task_fatal`; `test_timeouts_need_commit`: no `"commit"` → `IngestionError`.
  - `test_untested_revision`: a commit outside `TESTED_REVISIONS` → `IngestionError`; with `allow_untested=True` it loads and `data.notes` names the revision; `certify_runs` carries it into `CertificationReport.notes`.
  - `test_config_precedence`: embedded `agent_timeout_multiplier=9` with a sibling `config.json` saying `1` → grant uses 9, plus a per-run issue on `time_s`.
  - `test_bad_timestamps`: naive or reversed `agent_execution` timestamps → the trial loads with `elapsed_s is None` and a per-run `IngestionIssue(dimensions={"time_s"})`.
  - `test_job_level_and_missing_timing` (Review Focus 5): a job-level `result.json` (no `task_name`) is skipped and counted in `source_counts["skipped_job_files"]`; a trial without `agent_execution` loads with `elapsed_s is None`.
  - `test_tolerance_reaches_certification` (through the public entry point): base 900, 1× → `certify_runs(data, harbor.config(attempt="last", missing="exclude"))` certifies 930 s and 960 s and flags 960.5 s. (The C5(b) half of this check lives in Task 8, where `compare_arms` exists.)
  - `test_nine_x_trial` (spec test 6): 9× multiplier, 4,000 s on a 900 s base → certified, R7 info present.
  - `test_agent_timeout_late`: `AgentTimeoutError`, 990 s on 900 s, tolerance 60 → violated, stopped late, `excess == 90`, `beyond_tolerance == 30`.
  - `test_legacy_predicates`: on a three-trial fixture, `legacy(data)` returns the pilot's per-arm counts (`trials`, `solved`, `overran_unstopped`, `beyond_standard`) equal to what `tbench_report.load_trials`/`scaffold_table` compute on the same files.
- [ ] **Step 2:** FAIL. **Step 3:** implement with whitelisted reads (never iterate a config dict generically). **Step 4:** PASS.
- [ ] **Opt-in** `test_full_tbench` (skip unless `TBENCH_DATA` and `TBENCH_TIMEOUTS`): **historical** — `legacy(load(...))` equals the archived `tbench_report` functions on the same identified trials (per arm: trial count, solved count, `overran_unstopped`; `beyond_standard` computed from `load_trials()` rows), e.g. pilot-real 445 trials and the solved count behind the published 82.0%; **revised** — pilot-real carries R7 on every trial and no time excess on its applied grant; MAYA has 12 `NO_STOP` time excesses, Terminus-KIRA 3. Print a reconciliation table and record it in the spec's adapter section. The secrets check below runs here too.
- [ ] **Step 5:** Commit `feat(spend-cert): Harbor adapter`.

### Task 8: Comparison outputs C1–C7

**Files:** Create `certification/compare.py`, `tests/certification/test_compare.py`.

**Interfaces:**
- Consumes: `certify_runs`, `task_scores`, `select_attempts`, `rank`.
- Produces:
```python
@dataclass(frozen=True, kw_only=True) class StopRate: n_selected: int; n_observed: int; n_not_reported: int; n_agent_stopped: int; rate: float | None; accuracy_on_stopped: float | None
@dataclass(frozen=True, kw_only=True) class PairBound: higher: str; lower: str; gap: float; bound_gap: float; reversal: Literal["none", "tie", "strict"]; unknown_stop_share: float
@dataclass(frozen=True, kw_only=True) class Concentration: reference: str; other: str; shared_tasks: int; stopped_tasks: int; net_on_stopped: Fraction; net_total: Fraction; ratio: Fraction | None; lead_pp_stopped: float | None; lead_pp_total: float | None; note: str | None   # net solves are sums of task-score differences, so fractional
@dataclass(frozen=True, kw_only=True) class Rescore: scores: Mapping[str, float]; ranks: Mapping[str, int]; n_rescored: Mapping[str, int]; n_unknown_standard: Mapping[str, int]; n_missing_measurement: Mapping[str, int]; ties: tuple[tuple[str, str], ...]; reversals: tuple[tuple[str, str], ...]
@dataclass(frozen=True, kw_only=True) class Provenance: marginal: Mapping[str, Mapping[str, int]]; paired_mismatch_share: Mapping[tuple[str, str], float | None]
@dataclass(frozen=True, kw_only=True) class SpendStat: n_recorded: int; median: float | None; n_floor: int; n_eligible: int; n_used: int; median_utilisation: float | None
@dataclass(frozen=True, kw_only=True) class LateStopSummary: count: int; n_floor: int; median_excess: float | None; max_excess: float | None   # over exact excesses only; None when every excess is a floor
@dataclass(frozen=True, kw_only=True)
class ComparisonReport:
    comparison: str; arms: tuple[str, ...]; config: CertificationConfig
    population: Mapping[str, Population]        # = certification.population
    c1: Mapping[str, Mapping[str, int]]         # arm -> {"certified","unverifiable","violated","stopped late","no stop recorded","stop status unknown"}, over SELECTED attempts
    c2: Mapping[str, StopRate]
    stops_by_phase: Mapping[str, Mapping[str, int]]   # arm -> phase -> runs with a stop in that phase (setup and verifier reported here only)
    c3: tuple[PairBound, ...]
    c4: tuple[Concentration, ...] | None        # None unless reference set and the design is paired
    c5: Mapping[str, Rescore]                   # "original" | "applied" | "standard"
    c6: Mapping[str, Provenance]                # field -> provenance
    c7: Mapping[str, Mapping[str, SpendStat]]   # arm -> dimension
    late_stops: Mapping[str, Mapping[str, LateStopSummary]]   # config key -> dimension
    notes: tuple[str, ...]
    certification: CertificationReport
def compare_arms(data: IngestionResult, config: CertificationConfig) -> ComparisonReport
```
C2–C4 count a run as stopped iff it has a stop with phase `"agent"`. C5: a proven floor over the applied or standard grant counts as a measured excess (the run is re-scored failed); a floor that proves nothing counts in `n_missing_measurement`. C3 and C5 are computed on the population frozen by the scoring table (spec "Sensitivity outputs"), so unscored runs never move them. C4 is computed per (reference, comparator) pair on the tasks **that pair** shares under the config; no shared tasks → `ratio is None` with a note. Percentage-point leads divide net solves by `shared_tasks` (total) and by `stopped_tasks` (stopped subset).

- [ ] **Step 1: Failing tests** (hand-built records; float outputs via `pytest.approx`; categorical outputs exactly):
  - `test_one_comparison_only`, `test_reference_must_exist`, `test_one_arm_rejected` (Review Focus 3): mixed `comparison` values, an unknown `reference`, or a single arm → `ValueError` listing the arms present.
  - `test_empty_population` (Review Focus 2): `complete_case` dropping every task → `c1` populated, `"no eligible tasks"` in `notes`, no exception.
  - `test_c1_selected_only`: a discarded attempt that violated is absent from `c1` but present in `certification.certificates`.
  - `test_c2_agent_only`: a verifier-only stop counts in `stops_by_phase[arm]["verifier"]` and in none of C2–C4.
  - `test_c3_bound`: A 8/10, B 6/10 with 3 stopped-unsolved B runs → `bound_gap == approx(-0.1)`, `reversal == "strict"`; with 2 → `bound_gap == approx(0.0)`, `"tie"` (decided on `Fraction`).
  - `test_unscored_stopped_violated_is_inert[policy]` (all three `missing` policies): a baseline already containing one unscored B cell; changing **only that cell's** stops and grant so it becomes agent-stopped and violated leaves every C3 `bound_gap`/`reversal` and every C5 score and rank unchanged (diagnostic counts such as C1 and C2 may change).
  - `test_c4_signed`: explicit 18-task paired fixture, one repeat each: reference wins 10 stopped tasks and loses 8 others → `net_on_stopped == 10`, `net_total == 2`, `ratio == approx(5.0)`, note mentions >100%; total ≤ 0 → `ratio is None`.
  - `test_c4_unequal_repeats_and_no_shared_tasks`: a task the reference scores 1/2 and the comparator 0 contributes `Fraction(1, 2)`; disjoint tasks → `shared_tasks == 0`, `ratio is None`; a third arm missing a task does not shrink the (reference, comparator) intersection.
  - `test_c5_harbor_tolerance`: Harbor fixture, base 900, `harbor.config(...)` → under C5 `"standard"`, a solved 960 s run stays solved and a solved 960.5 s run is scored failed.
  - `test_c5_standard`: a 9× arm whose solved runs exceed the standard 900 s by more than 60 s loses them under `"standard"` and keeps them under `"applied"`; ranks use min-rank; ties and strict reversals listed separately; a run with no standard grant counts in `n_unknown_standard`, one with no `elapsed_s` in `n_missing_measurement`.
  - `test_c6_paired_mismatch`: two arms with identical marginals over `provider_tag` but swapped values on every paired task → marginals equal, `paired_mismatch_share[("A", "B")] == approx(1.0)`.
  - `test_c7_counts`: `n_used` = eligible ∩ exact; floors counted in `n_floor`, excluded from medians.
  - `test_late_stop_summary`: two harness configurations (key = `Derivation.adapter` + `harness_version` + sorted `inputs`) with stopped-late time and token excesses → summarised per key and per dimension, never pooling seconds with tokens; a group whose excesses are all floors has `median_excess is None`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS; mypy clean. Run the Harbor opt-in again and add: revised C5 `"standard"` rank of pilot-real (record whether it is still 7).
- [ ] **Step 5:** Commit `feat(certification): comparison outputs C1-C7`.

### Task 9: DABStep adapter

**Files:** Create `adapters/dabstep.py`, `tests/evaluation/test_spend_cert_dabstep.py`.

**Interfaces:** `load(results_dir: Path, runs: Mapping[str, str] = RUNS, *, allow_untested: bool = False) -> IngestionResult` and `legacy(data: IngestionResult) -> dict[str, object]`, with `RUNS` and `MAX_TOOL_CALLS = 40` as in `dabstep_pilot.py:43-56`. `RUNS` is the tested population: a results file not in it → `IngestionError` unless `allow_untested`. Mapping: `comparison` = model key; `repeat = "1"`; `attempt` = 1-based line order per (task, arm); grant `tokens = token_cap`, `tool_invocations = 40`, `iterations = request_limit` FINITE, `cost_usd` UNBOUNDED, `time_s` NOT_APPLICABLE; `Derivation.inputs` = `token_cap`, `request_limit`, `max_tool_calls`. Consumption: `tokens = input + output` (None if either is missing; never a partial sum), `iterations = turns`, `requested_tool_calls = len(tool_calls)`, `tool_invocations` from the trace (below). `stop_status = OBSERVED`. `forced_answer` → `Stop(dimension="tool_invocations", phase="agent", source_event="forced_answer")` when the executed count is **exact** and equals 40, else `Stop(dimension="unknown", phase="agent", source_event="forced_answer")`. Score `verdict == "correct"` → 1.0, `"incorrect"` → 0.0, else None. Provenance `provider_tag`, `quantization`, `reasoning_effort`.

**Trace schema and validation.** A trace is a gzipped JSON **list** of message objects; each message has a `parts` list of objects with a string `part_kind`. Count `tool-return` parts. Classification:
| Trace state | Result |
|---|---|
| valid, last message not an unanswered tool request | exact count |
| valid, ends after a tool request with no return | count in `lower_bound` (floor) |
| missing file | per-run issue on `tool_invocations` |
| corrupt gzip / invalid JSON | per-run issue on `tool_invocations` (the row identifies the run) |
| valid JSON, wrong schema (not a list, a part without `part_kind`) | per-run issue on `tool_invocations`; never counted as zero |
| trace path names a different task or arm | `IngestionError` |
A results line that is not valid JSON is unattributable (`key=None`), counted in `source_counts["bad_lines"]`.

- [ ] **Step 1: Failing tests** on synthetic JSONL + gzip traces in `tmp_path`: executed vs requested (205 requested / 16 returns → certified, R6 info); forced with 40 exact returns → tool stop; forced with 12 returns → `"unknown"` stop; forced with 40 returns but a truncated trace → floor and `"unknown"` stop, verdict not certified; retried pair → two attempts; `verdict="error"` → unscored; integral-float tokens accepted, `12.5` fatal (Review Focus 1); missing `output_tokens` → `tokens is None`; missing trace, corrupt gzip, wrong-schema trace → per-run issue, `tool_invocations` unverifiable; trailing request → `lower_bound`; mismatched trace path → `IngestionError`; truncated results line → unattributable issue counted; untested results file → `IngestionError`; `legacy()` on a fixture equals `dabstep_pilot.certify`/`annotate` on the same rows.
- [ ] **Opt-in** `test_full_dabstep` (`DABSTEP_RESULTS`): **historical** — `legacy(load(...))` equals the archived `dabstep_pilot` functions on the same identified rows (100% certified; DeepSeek's worst-case contrast against `manual_prompt`, compared at its integer counts and at the published −3.6 pp after rounding); **revised** — `compare_arms(data_deepseek, CertificationConfig(attempt="last", missing="complete_case", reference="contract"))`, where `data_deepseek` is the `IngestionResult` filtered to the DeepSeek comparison: C4 ratio `== approx(21/26)` (≈ 0.81) and the C3 `PairBound` against `manual_prompt` has `bound_gap < 0`. Print and record the reconciliation.
- [ ] **Steps 2-4:** FAIL → implement → PASS. **Step 5:** Commit `feat(spend-cert): DABStep adapter`.

### Task 9b: Generic record format (JSONL)

Added 2026-12-13 at the user's request: an adapter-free path for any harness that records its own grant, consumption and stops. Spec: "Generic record format".

**Files:** Create `certification/records_io.py`, `tests/certification/test_records_io.py`.

**Interfaces:**
```python
RECORD_FORMAT = "agent-contracts/run-records"
RECORD_FORMAT_VERSION = "1"
def record_to_dict(record: RunRecord) -> dict[str, object]       # canonical(record); a non-None graph raises TypeError until Task 11
def record_from_dict(data: Mapping[str, object]) -> RunRecord    # strict: unknown or missing fields -> IngestionError; values validated by the model constructors
def issue_to_dict(issue: IngestionIssue) -> dict[str, object]
def issue_from_dict(data: Mapping[str, object]) -> IngestionIssue
def write_records(path: str | os.PathLike[str], records: Iterable[RunRecord], *, adapter: str, adapter_version: str,
                  issues: Iterable[IngestionIssue] = (), recommended_time_tolerance_s: float = 0.0, notes: Sequence[str] = ()) -> None
def load_records(path: str | os.PathLike[str]) -> IngestionResult
```
Layout: UTF-8, one JSON object per line, written with `sort_keys=True` and `allow_nan=False`. Line 1 is `{"kind": "header", "format": RECORD_FORMAT, "version": "1", "adapter": ..., "adapter_version": ..., "recommended_time_tolerance_s": ..., "notes": [...]}`; every later line is `{"kind": "record", "record": {...}}` or `{"kind": "issue", "issue": {...}}`. Encoding is `canonical()`, so floats travel as `repr` strings and the decoder, which knows each field's type, converts them back bit-exactly. Loading follows the spec's Ingestion table: a missing header or another format or version → `IngestionError`; a line that is not valid JSON (a truncated final line) → an unattributable issue with source `"<path>:<line>"`, loading continues; `NaN`/`Infinity` literals (`parse_constant`), unknown or missing fields and invalid numerics → `IngestionError` naming the line; a record whose `grant.derivation.adapter` differs from the header's `adapter` → `IngestionError`. `source_counts = {"lines", "records", "issues", "unparsed"}`; `adapters = {adapter: adapter_version}`. Shipped code: stdlib only.
- [ ] **Step 1: Failing tests:**
  - `test_roundtrip_digest`: `write_records` then `load_records` → equal `records_digest`, equal issues, and `certify_runs` gives the same verdicts (including a floor excess and a clean-looking run made unverifiable by an issue).
  - `test_float_repr_exact`: `cost_usd=0.1`, `elapsed_s=1e-9` and a FINITE float limit survive bit-exactly.
  - `test_header_required`: no header, another `format`, `version="2"` → `IngestionError`.
  - `test_truncated_last_line`: the earlier records load; one unattributable issue; `certify_runs(...).coverage_complete is False`.
  - `test_nan_literal_fatal`, `test_unknown_field_fatal`, `test_missing_field_fatal`, `test_negative_count_fatal`: each `IngestionError` names the line number.
  - `test_adapter_mismatch_fatal`.
  - `test_hand_written_minimal`: a JSONL written by hand in the documented form (not by `write_records`; kept as a fixture string in the test) with one record and one issue loads and certifies. This is the documented example Task 13 copies.
- [ ] **Steps 2-4.** **Step 5:** Commit `feat(certification): generic JSONL record format`.

### Task 10: Rendering

**Files:** Create `certification/render.py`, `tests/certification/test_render.py`. Add `to_markdown()`/`to_json()` methods on `ComparisonReport` and `CertificationReport` delegating here.

**Interfaces:** `to_json(report) -> str` with payload keys `schema_version` (`"1"`), `library_version`, `adapters`, `config`, `effective_time_tolerance_s`, `ingestion` (source counts, unattributable issues, `coverage_complete`, notes), `digest`, `notes`, and per-certificate `record` (canonical), `issues` (its per-run issues), `verdict`, `label`, `findings`; plus the comparison fields for a `ComparisonReport`. All via `canonical()`, which encodes any mapping with non-string keys (tuple keys such as `Check` or arm pairs) reversibly as a list of `{"key": [...], "value": ...}` entries, sorted by key. `to_markdown(report) -> str` renders the same content, escaping `|`, backticks and newlines in every cell.
- [ ] **Step 1: Failing tests:**
  - `test_clean_run_renders`: a report with one certified run and no findings renders its arm, task, adapter and version, grant, consumption and digest in both JSON and Markdown.
  - `test_json_roundtrip_and_reverify`: `json.loads(to_json(r))` contains the config and tolerance; rebuilding records **and their issues** from the JSON with `record_from_dict`/`issue_from_dict` (Task 9b) and re-running `certify_runs` gives the same verdicts (including a clean-looking run made unverifiable by an issue) and the same digest.
  - `test_tuple_keys_roundtrip`: a `ComparisonReport` with `paired_mismatch_share[("A","B")]` and a certificate's `unverifiable[("a","tokens")]` serialises and decodes back to the same keys.
  - `test_certification_report_renders`: a `CertificationReport` from `certify_runs` alone (no comparison) renders to JSON and Markdown.
  - `test_markdown_content`: prints the tolerance and its source note, the comparison rules sentence, the missing policy with counts, the R3 candidate-cause checklist **once** (unranked: grant mis-derived; stop failed or late; record wrong) when any `NO_STOP` finding exists and not otherwise, R7 status and derivation inputs beside each no-stop finding, raw excess and excess beyond tolerance per violation, derived-evidence disclosures, `coverage_complete` when false, and never the words `overran` / `violated its budget`.
  - `test_markdown_escapes` (Review Focus 4): arm ``a|b`c`` and task `"x\ny"` render inside one table cell each.
  - `test_secrets_absent`: a Harbor fixture whose config has `agent.env = {"CLAUDE_CODE_OAUTH_TOKEN": "sk-ant-test-SECRET"}`, carried through `load` → `compare_arms` → `to_json` and `to_markdown` → `"SECRET"` appears in none of: the JSON and Markdown of **both** the `CertificationReport` and the `ComparisonReport`, any issue message, any `derivation_inputs`, `repr` of either report.
- [ ] **Steps 2-4.** **Step 5:** Commit `feat(certification): Markdown and JSON reports`.

### Task 11: Multi-node `GraphSpec`

**Files:** Modify `certification/model.py` (replace the placeholder type), `certification/replay.py`, `certification/population.py` (route graph consistency issues), `certification/records_io.py` (graph encoding); create `tests/certification/test_graph.py`.

**Interfaces:**
```python
@dataclass(frozen=True, kw_only=True)
class GraphSpec:
    nodes: tuple[str, ...]                                     # excludes "root"
    edges: tuple[tuple[str, str, Mapping[str, int | float]], ...]   # (source, target, allocation; "tool:<name>" keys); count values int
    consumption: Mapping[str, Consumption]                     # per node; "root" = root-LOCAL
    node_limits: Mapping[str, Mapping[str, int | float]] = field(default_factory=dict)  # optional; only validated against the derived in-flow
    history: tuple[str, ...] = ()                              # unsupported dynamic events seen in the source (release, abandon, refund)
def graph_issues(record: RunRecord) -> tuple[IngestionIssue, ...]   # node-limit disagreement; run total != root-local + nodes
```
`replay(record)` dispatches on `record.graph`: edges allocated in topological order (`allocate(source, target, **scalars, per_tool={name: n})` with every applicable scalar stated explicitly on every edge — never rely on the zero default silently). **The root grant plus the edges are authoritative** (spec "Multi-node records"): a child's grant is what its edges carry, even when the root's own limit on that dimension is UNBOUNDED (Chamber: unbounded root aggregate tools, finite scout `tool_invocations`); an edge allocation of 0 is a real zero grant. A dimension NOT_APPLICABLE at the root is neither allocated nor charged anywhere; one UNKNOWN at the root is unverifiable at every node. An edge missing an applicable scalar key → per-run issue (malformed record), not a silent zero. Then sealed, charged per node, `violations()` mapped to node-scoped `Excess` with `out_flow` filled. A non-empty `history` → every check unverifiable with reason `"dynamic graph history not supported in v1"`. An exception from `allocate()`/`seal()` → per-run issue (malformed record). `certify_run` itself adds `graph_issues(record)` to the issues it was given, so a direct `certify_run` call and `certify_runs` agree.

- [ ] **Step 1: Failing tests** (spec tests 5 and 11):
  - `test_undeclared_named_tool_at_child`: child funded `tool_invocations=5` without a `tool:write` key, 5 exact `write` calls → excess `("child","tool:write")` with `limit is None`.
  - `test_names_removed_never_certifies`: same calls recorded only as an aggregate (coverage ABSENT) → `("child","tool:*")` unverifiable, verdict not certified.
  - `test_out_flow_in_excess`: node in-flow 100 tokens, 60 delegated onward, 50 consumed → `Excess(used=50, out_flow=60, limit=100, excess=10)`.
  - `test_same_dimension_two_nodes`: `("a","tokens")` checked and `("b","tokens")` unverifiable coexist.
  - `test_not_applicable_not_charged`: a NOT_APPLICABLE dimension is neither charged nor required at any node.
  - `test_unbounded_root_finite_edge`: root `cost_usd` UNBOUNDED, edge allocates `cost_usd=2.0`, child spends $3 → one `("child","cost_usd")` excess of $1; root `tool_invocations` UNBOUNDED with a scout edge of 5 and 6 scout calls → excess 1.
  - `test_edge_missing_scalar_is_issue`: an edge whose allocation omits an applicable scalar → per-run issue, that dimension unverifiable at the target.
  - `test_node_scoped_issue`: a token issue scoped to node `a` leaves node `b`'s proven token excess reported.
  - `test_node_limit_disagreement_is_issue`: a `node_limits` entry disagreeing with the derived in-flow → a per-run issue on that dimension (not `IngestionError`), the dimension unverifiable.
  - `test_run_total_mismatch_is_issue`: run total ≠ root-local + nodes → per-run issue.
  - `test_history_unverifiable`: `history=("release",)` → `UNVERIFIABLE` with the v1 reason.
  - `test_two_nodes_both_over` → two excesses.
  - `test_graph_record_serialises` (moved from Task 10, which runs before `GraphSpec` exists): a record with a `GraphSpec` serialises; mutating the nested allocation dict originally passed in changes neither the record nor its digest.
  - `test_jsonl_graph_record`: extend `record_to_dict`/`record_from_dict` (Task 9b) to `GraphSpec`; a graph record round-trips through `write_records`/`load_records` with an equal digest and equal verdict.
- [ ] **Steps 2-4.** **Step 5:** Commit `feat(certification): static multi-node graph replay`.

### Task 12: Chamber adapter

**Files:** Create `adapters/chamber.py`, `tests/evaluation/test_spend_cert_chamber.py`.

**Interfaces:**
```python
def load(frame: pd.DataFrame, *, chamber: str, c95_negotiate: int, calibration_source: str, allow_untested: bool = False) -> IngestionResult
def corrected(frame: pd.DataFrame, *, chamber: str, original_c95_negotiate: int, corrected_c95_negotiate: int) -> IngestionResult
def legacy(frame: pd.DataFrame, *, chamber: str, c95_negotiate: int) -> pd.Series   # recertify.replay_conservation per row (ceil/floor tool reconstruction), labelled legacy
```
`c95_negotiate` is **required**: it is the constant the cells actually ran on (WT `team`: 4138, LT's figure, not today's `_C95_NEGOTIATE_BY_CHAMBER["wt"] = 6102`); it and `calibration_source` go into `Derivation.inputs`. `corrected()` first calls `recertify._no_clipping(frame, chamber=chamber, c95_negotiate=original_c95_negotiate)` (clipping is judged against the grant that generated the observations) and then loads with the corrected constant, marking the derivation `"corrected"`; it is never merged with `load()`'s output. `recertify` is imported **inside** these functions. Its import chain (`recertify` → `orchestrator:50` → `agent_contracts.integrations.causalchamber` → the `causalchamber` SDK) contacts the network; that is pre-existing chamber-pipeline behaviour that `tests/evaluation/test_recertify.py` already incurs, and the adapter is evaluation-only, not shipped. v1 accepts it and says so in the adapter docstring; isolating the calibration constants from `orchestrator` is a follow-up, not part of this plan.

Identity: `comparison = f"chamber/{chamber}/{model_id}"`, `arm = agent_name`, `task_id = f"k{budget_k}"`, `repeat = str(seed)`, `attempt = 1`; the caller passes one sweep, and a duplicate key is fatal (Task 6). Root-local consumption: before writing it, confirm in `orchestrator.py` that the fan-in root node makes no LLM call; if so, record root-local `tokens = 0` with that line cited in `Derivation.inputs["root_local"]`; if not, root-local tokens are `None` (unverifiable at the root). Tested range: `TESTED_CHAMBERS = {"lt", "wt"}` and the fan-in arms `get_spec()` knows; anything else → `IngestionError` unless `allow_untested=True` (which adds a note).

Extraction from `graph = recertify._graph(chamber, budget_k, arm, c95_negotiate)`: root grant tokens = `graph.in_flow(DelegationGraph.ROOT).tokens` (from `n * max(scout c95)`, which can exceed the sum of scout edges); root aggregate tools UNBOUNDED; root named limits `tool:intervene = k`, `tool:observe = 0`; `cost_usd`, `iterations`, `time_s` NOT_APPLICABLE. Edges from `graph.edges()` (a method) → `(edge.source, edge.target, {scalars from edge.amount, plus f"tool:{n}": v for n, v in edge.amount.per_tool.items()})`, counts via `as_count`; aggregator edges keep their explicit zero tool grants. Per-node `tokens` exact from `scout_a_tokens`, `scout_b_tokens`, `aggregator_tokens` via `as_count`; per-node tool consumption None with coverage ABSENT; `stop_status = NOT_REPORTED`.

- [ ] **Step 1: Failing tests** (synthetic frame):
  - `test_over_tokens_violated`: a cell over its token grant → violated, label `"stop status unknown"`.
  - `test_within_tokens_unverifiable`: a cell within tokens → `UNVERIFIABLE` (scout tool use unrecorded), never certified.
  - `test_asymmetric_scouts`: scouts with different c95 → root tokens equal `in_flow(ROOT).tokens`, greater than the sum of scout edges.
  - `test_original_vs_corrected`: a WT `team` cell whose scout spend lies between the 4138-based and the 6102-based ceilings → token excess under `load(c95_negotiate=4138)`, none under `corrected(...)`.
  - `test_clipping_guard`: a cell spending exactly its 4138-based ceiling → `corrected()` raises `RecertifyUnsoundError`.
  - `test_c95_required`: calling `load` without `c95_negotiate` → `TypeError`.
  - `test_integral_float_tokens`: `7211.0` accepted; `7211.5` → `IngestionError`.
  - `test_missing_column`: a missing token column → `IngestionError` listing `REQUIRED_COLUMNS`.
  - `test_adapter_import_offline` (subprocess, BLOCK prelude): `import evaluation.spend_certification.adapters.chamber` opens no socket (only the module import is offline; `load()` is not — see above).
  - `test_identity`: two seeds of one arm at one budget → two records with `repeat` `"<seed>"`; a duplicated row → `IngestionError`.
  - `test_untested_chamber`: `chamber="xx"` → `IngestionError`.
- [ ] **Opt-in** `test_full_chamber` (`CHAMBER_ARCHIVE` = the WT Parquet used by `tests/evaluation/test_recertify.py`): select the known cohort exactly as that test does (`conservation_certified.notna()`, `len == 300`); **historical** — `legacy(...)` equals `conservation_certified` on all 300; **revised** — `load(...)` gives `VIOLATED` on exactly the cells whose recorded **tokens** exceed their grant, every other cell `UNVERIFIABLE`; list where revised and legacy differ (expected: cells legacy certified only via the reconstructed tool split) and record the counts in the spec.
- [ ] **Steps 2-4.** **Step 5:** Commit `feat(spend-cert): chamber adapter`.

### Task 13: Documentation and release notes

**Files:** Modify `claude.md` (status line, a "Spend certification" section: module, adapters, the four decided semantics), `CHANGELOG.md` (unreleased: `DelegationGraph.violations()`, lazy integrations, `agent_contracts.certification`), the spec (record opt-in results and reconciliations in the adapter section); create `docs/spend-certification-record-format.md` (the JSONL header, one record and one issue, copied from Task 9b's `test_hand_written_minimal`, and the loading rules).
- [ ] **Step 1:** `test_public_api` in `tests/certification/test_public_api.py`: `from agent_contracts.certification import` every name in its `__all__` — the model types, `GraphSpec`, `CertificationConfig`, `CertificationReport`, `ComparisonReport`, `certify_runs`, `compare_arms`, `records_digest`, `write_records`, `load_records`, `record_from_dict` — succeeds.
- [ ] **Step 2:** `uv run pytest -q` → all pass; `uv run mypy --strict --ignore-missing-imports src` clean; `uv run pre-commit run --all-files` clean.
- [ ] **Step 3:** Write the docs; commit `docs: spend certification`.
- [ ] **Step 4:** Push and open the PR (body: summary, the opt-in reconciliation tables, test counts).

---

## Review disposition (plan revision 2)

| Finding | Where fixed |
|---|---|
| B1 Hypothesis not a dependency | Tech stack; Tasks 2, 5 use seeded generators from the existing property tests |
| B2 invalid `Contract` | Task 4 Step 3 (`id`, `name`; `DelegationGraph.ROOT`) |
| B3 zero-default allocation | Task 2 tests fund `tool_invocations=5`; separate two-violation test; Task 11 likewise |
| B4 reports lose inputs | `RunCertificate.record`; digest, adapters, tolerance in `CertificationReport` (Task 6); clean-run render test (Task 10) |
| B5 issues never reach verdicts | `RecordKey`; `IngestionIssue.key/dimensions`; resolution in `certify_run`; `coverage_complete` (Tasks 3, 5, 6) |
| B6 Harbor tolerance disconnected | `recommended_time_tolerance_s`, `harbor.config()`, note on mismatch, 930/960/960.5 through public entry points (Tasks 3, 6, 7) |
| B7 multi-node representation | node-scoped `Excess`/`Check` with `limit None`, `out_flow`, tolerance, phase (Task 4); `history`; issues not errors (Task 11) |
| B8 chamber grant | required `c95_negotiate`; `corrected()` with `_no_clipping` on the original (Task 12) |
| S1, S2 refresh ordering and checks | Task 0 Steps 1–9 |
| S3 availability semantics | captured surface fixture; resolvers reproduce current blocks (Task 1) |
| S4 vacuous isolation tests | return codes, exact module sets, flag resolution unblocked, base-install CI job, certification import (Tasks 1, 3) |
| S5 weak attribution tests | exact oracle, abandoned nodes, message snapshots (Task 2) |
| S6 count typing | Global Constraints; Task 3 tests |
| S7 floors and derived evidence | time floors, `out_flow` in floor comparison, mixed-coverage charging, `complete()` (Tasks 3–5) |
| S8 late-stop template | `describe_stop`, `source_event` kept; `run_label` helper (Task 5) |
| S9 evidence and R3 | `Finding` fields; checklist and disclosures in render tests (Tasks 5, 10) |
| S10 population denominators | Task 6 and Task 8 tests |
| S11 C4–C7 types | nested result types (Task 8) |
| S12 float equality | `Fraction` + `approx` (Global Constraints, Task 8) |
| S13 versions and config precedence | `TESTED_REVISIONS`, `RUNS`, `allow_untested`, embedded config wins (Tasks 7, 9, 12) |
| S14 DABStep evidence | trace schema table (Task 9) |
| S15 historical validation | adapters emit `legacy()`; compared row-for-row with archived code (Tasks 7, 9, 12) |
| S16 chamber extraction and import | extraction spelled out; lazy `recertify` import; offline import test (Task 12) |
| M1 signatures | `as_count(..., field=)`; `compare_arms(data, config)` |
| M2 exports | grown per task; Task 13 public-API test |
| M3 deep freezing, canonical form | `_freeze`; `canonical()` (Tasks 3, 6) |
| M4 C4 fixture | Task 8 |
| M5 secrets, backticks | Task 10 |
| Precision of historical figures | Global Constraints: integer counts first |

### Round 3 (verification of revision 2)

| Finding | Where fixed |
|---|---|
| N1 unbounded root dropped child grants | Task 11: root + edges authoritative; edge missing a scalar is an issue; tests |
| N2 mutable dataclass defaults | `field(default_factory=dict)` in Tasks 3, 5, 11 |
| N3 `_token_utils` in module set | Task 1: assert wrappers only |
| N4 Task 7 used `compare_arms` | C5(b) half moved to Task 8 (`test_c5_harbor_tolerance`) |
| N5 repeat type | `repeat: str` everywhere (Tasks 3, 7, 9, 12) |
| N6 JSON lost issues, tuple keys | Task 10: issues serialised; reversible non-string keys |
| N7 floor location, cost epsilon | `record.consumption.lower_bound`; epsilon on cost floors (Tasks 4, 5) |
| N8 coarse issue scope | `IngestionIssue.node`; `(node, dim)` skip; graph issues in `certify_run` (Tasks 3–5, 11) |
| N9 C4 population and types | per-pair intersection; `Fraction` net solves; both pp leads (Task 8) |
| N10 unscored invariance test | rewritten on a frozen baseline (Task 8) |
| N11 floors in C5 and late stops | C5 floor rule; `LateStopSummary` `n_floor`, nullable medians (Task 8) |
| N12 unsupported claims in evidence | unknown-standing state; "by at least" for floors (Task 5) |
| N13 no notes channel | `IngestionResult.notes` → report notes (Tasks 3, 6, 7) |
| N14 chamber network on `load()` | accepted as pre-existing, evaluation-only; documented; isolation is a follow-up (Task 12) |
| N15 chamber identity, root-local | spelled out, root-local confirmed against `orchestrator.py` first (Task 12) |
| N16–N20 | fixture keys and alias groups (Task 1); seal before `_saturate` (Task 2); mapping paths (Task 8); `CertificationReport.population` (Task 6); `install-windows-3-11` and zero-cap cases (Task 7) |
| S2, S5, S9, S13, M3, M5 partials | package count + re-diff after ceilings (Task 0); `_violates` gate + allocation-time snapshots (Task 2); R7 lists differing inputs (Task 5); Harbor version provenance, chamber tested range (Tasks 7, 12); nested-graph mutation and tuple-key tests, `CertificationReport` rendering (Task 10) |

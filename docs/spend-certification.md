# Spend certification

`agent_contracts.certification` checks, after the fact and from recorded data
alone, whether every run in a comparison stayed within the budget it was
declared to have, and how sensitive the headline gap is to that ceiling. Your
eval framework scores the arms; this certifies they spent what they claim. It
works on logs, so adoption costs nothing at run time.

To certify a harness without writing an adapter, write the JSONL record format
described in [spend-certification-record-format.md](spend-certification-record-format.md)
and call `load_records` and `certify_runs`.

## What certification is and is not

> For each checkable dimension, the run's recorded executed consumption was
> within the grant the harness applied, as derived by the named adapter, plus
> the stated time tolerance. Dimensions that could not be checked are listed,
> and a run with no checkable dimension is never certified.

- The outputs are bounds, rates and mechanical re-scorings, not causal claims.
  A re-scoring of recorded outcomes is not a prediction of performance if
  re-run.
- `certified` means within budget, with no exceptions. Any excess is a
  violation, whoever caused it.
- A certificate says nothing about whether the grant was the benchmark's
  standard one (check R7, output C5) or what the run would have scored under
  another grant.
- The grant is only as good as the adapter's derivation of it. A wrong grant
  certifies against the wrong ceiling.
- Report text says "exceeded the grant as derived by <adapter>", never
  "overran", until a human confirms a cause. The report lists unranked
  candidate causes (grant mis-derived; stop failed or late; record wrong).

## Verdicts and labels

A run is `violated` if any dimension exceeds its grant (a proven violation
stands even when other dimensions are unverifiable); else `unverifiable` if any
dimension could not be checked; else `certified`, provided at least one
dimension was checked (otherwise `unverifiable`, "nothing to certify").

Each violation carries a label saying what the record shows about enforcement,
chosen in order:

1. **stopped late**: a recorded stop matches the exceeded dimension, phase and
   node;
2. **no stop recorded**: the source reports stops and none matches;
3. **stop status unknown**: the source cannot say.

A violated run's label is its most serious item's: no stop recorded > stop
status unknown > stopped late. The label informs; it never excuses.

## Decided rules

- **Late stops are violations**, labelled "stopped late". A certificate must
  mean within budget, a harness that depends on the agent cooperating with
  cancellation would otherwise earn a free pass, and resources used after the
  limit can change the score.
- **A missing value is not recorded, never zero.** A dimension with a finite
  limit and no recorded consumption is unverifiable.
- **A floor above its limit is a proven violation**; a floor within its limit
  is unverifiable. Floors are never used as a measured amount.
- **Time** is checked per run as `elapsed_s <= time_s + time_tolerance_s`.
  Start and end must be present, ordered, and recorded the same way: both with a
  timezone or both without. Two stamps without one are accepted, because only the
  duration matters and both come from one clock. The Harbor adapter calls time
  unverifiable when only one stamp has a timezone, a stamp has no time of day,
  the times have no timezone and lie within two hours of a US or EU clock
  change, another trial of the submission has the same times, or the agent phase
  lies outside its own trial. (Until 2026-12-29 any stamp without a timezone
  made time unverifiable.) `time_tolerance_s` is the only tolerance
  (default 0; the Harbor adapter recommends 60 s). Counts are compared exactly,
  int against int, cost with a fixed 1e-9 epsilon.
- **Cost and time inputs are exactly representable as binary64.** Every cost
  and time input (`cost_usd`, `elapsed_s`, the `cost_usd` and `time_s`
  limits, edge allocations and `node_limits` on cost, the time tolerances) is
  a float or an int with `abs(value) <= 2**53` (numpy ints and floats
  included); anything else, `Decimal`, `Fraction`, `str` and `bool` among
  them, is rejected at input with a `ValueError` (`IngestionError` from the
  loader) that names the field, and the bound where it applies, never the
  value. The rule checks inputs only: a sum of representable inputs may
  exceed 2**53 and is never rejected, so a record the loader accepts never
  makes certification raise. At or below 2**53 an int converts to a float
  exactly, so cost arithmetic is ordinary float arithmetic, governed by the
  epsilon as for all-float inputs. Counts (`tokens`, `tool_invocations`,
  `iterations`, `tool:<name>`) are unbounded ints and never pass through
  float. Every reported figure is a plain number, a float when a float took
  part and an int otherwise; a figure beyond float range is the int
  truncated toward zero, never an error. An excess is computed only once a
  violation is decided.
- **Core precision scope.** `DelegationGraph` conservation and every
  node-level cost decision it makes (in-flow and out-flow as sums of edges,
  `used + allocated`, `consumed + out_flow`) use IEEE-754 double arithmetic
  plus the absolute 1e-9 epsilon. A sum of k cost terms can round by up to
  about `(k - 1) * 2**-53` times the sum of their magnitudes. A node
  decision compares two such rounded sums (consumption plus out-flow, against
  the in-flow) with `limit + epsilon`, so its slack is up to the two sums'
  bounds combined on top of the epsilon: about 9e-10 at $1,000,000 with five
  terms per side, roughly the size of the epsilon itself, and about 9e-12 at
  $10,000. An overspend within that slack can go undetected at node level.
  Certification decides more strictly on its own checks. The run boundary's
  sums are exact for all operands, so spend beyond the root grant is caught
  there whatever the node-level rounding. The floor check (a floor plus its
  node's out-flow against the node's cap) and the time comparison are exact
  when an int takes part; with all-float operands they follow float
  semantics, with the epsilon on cost and the time tolerance on time. The
  in-flow and out-flow a node is judged with are still core's sums.
- **The run boundary.** In a graph every finite conserved dimension of the
  root grant is also judged once for the whole run, against the stronger of
  two lower bounds on the run's spend: the recorded run total, and the sum of
  the usable node values. Either may be exact or a floor; the excess is a
  floor when the proving bound is. This needs no edge, so it proves an excess
  even where an edge omits a value, and per-node cost epsilons cannot add up
  past the root grant. It needs no graph either: it runs even when the graph
  cannot be built. Its sum is always exact. An issue on a node's or
  the run's consumption of a dimension makes the run total unusable there and
  the node sum a floor. A structural issue does not: an omitted edge value, a
  malformed graph, a non-root node limit disagreeing with its edges, or a node
  with no consumption entry (missing telemetry, which only makes the node sum
  a floor). A ROOT node limit disagreeing with the grant disputes the very cap
  the boundary compares against, so the boundary skips that dimension, graph
  built or not (the root check needs only the record). The excess is reported
  at the root with `scope` `"run"` and rendered as the run total ("run total
  cost_usd exceeds the root grant ..."), never as the root's own value; a node
  excess has `scope` `"node"`, which the canonical form and JSON omit.
- **A disputed cap is unknown.** Where a node's `node_limits` entry disagrees
  with the in-flow its edges derive, no node-level comparison uses either
  value on that dimension, exact or floor: it is unverifiable there ("ingestion
  issue"). The run boundary still applies, except on a disputed root cap.
- **A run total that contradicts its node values is not resolved.** A mismatch
  between the run total and root-local plus node consumption is contradictory
  telemetry for that dimension, so every node's exact value on it is skipped
  and only a surviving floor can prove an excess: such a run can be
  unverifiable where one of its nodes did overspend, never certified.
- **Per-tool limits** are checked exactly where the tool is recorded;
  unverifiable where per-tool coverage is partial or absent. At a non-root
  node where tool use is judged, only exhaustive per-tool coverage or a usable
  exact `tool_invocations` of 0 shows that no tool ran; a floor of 0 does not,
  so the node is otherwise unverifiable. Two rules decide what an omitted key
  means:
  - In the ROOT grant, an omitted per-tool key means no limit, not zero.
  - At a non-root node, a tool its in-flow does not declare is an excess
    (reported with limit "undeclared"), and any root `tool:<name>` key
    activates this per-tool regime at every node, even under a
    NOT_APPLICABLE aggregate.
  - Only a NOT_APPLICABLE `tool_invocations` with no root `tool:<name>` key
    leaves tool use unjudged.
- **Static sealed graphs only.** Releases, abandonment and refunds make a run
  unverifiable with that reason.
- **Late stops are grouped by harness configuration**, and the configuration
  key is the adapter, the harness version and every derivation input. Where
  the inputs vary per task (a per-task timeout base, for example), each task
  is therefore its own group: the grouping is per task wherever the inputs
  are.
- **Comparison**: one `comparison` per `compare_arms`; records unique on
  `(comparison, arm, task_id, repeat, attempt)`; attempt selection (`last` or
  `first`) required; scoring is task-weighted; `as_failure`, `exclude` and
  `complete_case` define how unscored and absent cells count. Certification is
  never filtered by the scoring choice. C3 and C5 change only outcomes of
  cells the baseline already counted.
- **The digest is an input identity**, not a type check. A report's digest
  (`inputs_digest`) covers the canonical records, the input issues
  (unattributable ones included) and the graph issues derived from the
  records. Removing an input issue changes it, but restating a derived issue
  as an input does not, since the derived one is covered either way;
  `records_digest` covers the records alone. A report is verified by
  deterministic re-computation.

## Comparison outputs

| # | Output | One line |
|---|---|---|
| C1 | Certification table | Per arm, over all selected runs: certified / unverifiable / violated, with violated split by label. |
| C2 | Recorded-stop rate | Per arm: share of runs with an agent-phase stop among runs whose stop status is observed, with the not-reported count and accuracy on stopped runs. |
| C3 | Recorded-stop sensitivity bound | Per arm pair: the gap if every stopped, unsolved run of the lower arm were solved. |
| C4 | Concentration of the lead | Per pair, over the tasks both arms share: the reference arm's net lead on tasks where the comparator was stopped, beside its total lead. |
| C5 | Mechanical re-scoring | Runs violating the applied grant (a), or measurably exceeding the standard grant (b), scored as failures and the arms re-ranked. |
| C6 | Provenance diagnostic | Caller-named fields: per-arm distributions with missing counts; identical marginals do not establish comparability. |
| C7 | Spend and utilisation | Per arm and dimension: recorded count and median spend, eligible and used counts, median utilisation; floors listed apart. |

## Adapters

The adapters live in `evaluation/spend_certification/adapters/` and are not
shipped in the wheel. Each can also emit its pilot's legacy predicate
(`legacy()`), which must reproduce the pilot exactly. Each `load()` refuses
data outside its tested range unless `allow_untested=True`. The chamber
adapter's `corrected()` and `legacy()` take no such flag and always refuse an
untested chamber, and a chamber arm that is unknown, not a fan-in arm or not
two-scout is always an error, flag or not.

The three `legacy()` functions have different shapes, deliberately left as the
pilots defined them:

- `harbor.legacy(data)` takes the loaded `IngestionResult` and returns, per
  arm, the pilot's counts (`trials`, `solved`, `overran_unstopped`,
  `beyond_standard`).
- `dabstep.legacy(data)` takes the loaded `IngestionResult` and returns, per
  model, the pilot's summary (certified share, tool overruns, refusals,
  per-arm counts and the worst-case contrast bounds).
- `chamber.legacy(frame, *, chamber, c95_negotiate)` takes the raw frame, not
  an `IngestionResult`, and returns a boolean `pandas.Series` indexed like the
  frame.

| Adapter | Reads | Tested range |
|---|---|---|
| `harbor` | Terminal-Bench submission directories and task timeouts; applied grant by Harbor's own formula including its Python truthiness; `time_tolerance_s` 60 | Terminal-Bench 2.0 at revision `69671fbaac6d67a7ef0dfec016cc38a64ef7a77c`; grant formula read from Harbor `trial.py` at `741a57db87a46a5258a175ae916433e727f9dcf4` |
| `dabstep` | Results JSONL plus gzipped traces; `tool_invocations` is successful tool calls, the distinct `tool_call_id`s with a `tool-return` (see below) | The four recorded model runs (`RUNS` in the adapter) |
| `chamber` | Archived fan-in cells; tokens charged per node; per-tool checks unverifiable because per-scout tool use is not recorded | The `lt` and `wt` chambers |

**DABStep executed tool calls.** For DABStep, `tool_invocations` means
SUCCESSFUL tool calls, matching pydantic-ai's `tool_calls_limit`
(`_usage_attribution.record_tool_call` counts "one successful tool call"). A
call answered by a tool `retry-prompt` (a `ModelRetry` or an argument-validation
failure) is answered but not counted. A `retry-prompt` with no `tool_name` is
an output-validation retry, which answers no tool call, and is ignored. Calls
and answers (`tool-return`, tool `retry-prompt`) are matched by `tool_call_id`
across the whole trace. The count is exact only when every call and answer
carries an id, no call id repeats, every answer belongs to a call, every call
is answered at most once, every call sits in a `response` message and every
answer in a later `request` message, and every call is answered, with one
exception: the batch that provably tripped the cap. Unanswered calls are
allowed when they all sit in the last message, that message is a `response`
holding no answer, and the successful count plus the batch size exceeds the
run's derived `tool_invocations` limit (40). pydantic-ai's `_tool_execution`
checks `tool_calls_limit` against projected usage before it executes a batch,
so only such a batch is proven never to have run; the harness's
`_trim_dangling_tool_calls` (`dce/agent.py`) documents the transcript ending
"with a ModelResponse carrying ToolCallParts that never ran". A final batch
within the cap may have been stopped by a token or request guard after it ran,
which the trace cannot show. Anything else, such as an unanswered call in an
earlier message or a final message that mixes answers with an unanswered call,
makes the count a floor.

The metadata an adapter copies from its source is held to a controlled
vocabulary, because a format check cannot tell a pasted credential from a
value of the right shape. A value outside its vocabulary is recorded as
`unlisted:` plus the first 12 hex digits of its SHA-256, with one note per
field giving the count; distinct values stay distinct, so C6 still separates
them, and none is reproduced anywhere. The vocabularies are module constants
beside each adapter's tested-range constants:

| Adapter | Field | Vocabulary |
|---|---|---|
| `harbor` | `exception_type` | `EXCEPTION_TYPES`: the classes in the real Terminal-Bench 2.0 trials (AgentSetupTimeoutError, AgentTimeoutError, EnvironmentStartTimeoutError, NonZeroAgentExitCodeError, RewardFileNotFoundError, VerifierTimeoutError, AttributeError, KeyError, NameError, OSError, RuntimeError) plus common Python builtins |
| `harbor` | `harbor_version` | `KNOWN_HARBOR_VERSIONS`: empty, since no real trial records a version, so every recorded value is unlisted; only the adapter's own `unrecorded` sentinel, written when a trial records none, appears verbatim |
| `harbor` | benchmark `commit` | `TESTED_REVISIONS`: an untested revision is unlisted everywhere, including the untested-revision error and note |
| `dabstep` | `provider_tag` | `PROVIDER_TAGS`: `baidu/fp8`, `bedrock-eu/eu.anthropic.claude-sonnet-5`, `openai`, `z-ai` |
| `dabstep` | `quantization` | `QUANTIZATIONS`: `fp4`, `fp6`, `fp8`, `fp16`, `bf16`, `fp32`, `int4`, `int8`, `unknown` |
| `dabstep` | `reasoning_effort` | `REASONING_EFFORTS`: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` |

Harbor's `legacy_timed_out` is computed from the raw exception string before
it is mapped. A lone surrogate (JSON `"\ud800"`) is hashed with
`surrogatepass`, never raised.

A raw Harbor cost or timeout input that is an int beyond 2**53 is never
converted to a float: the trial's cost is not recorded (or its time grant is
`unknown`) and an issue on `cost_usd` (or `time_s`) says why. The raw value
stays in the derivation inputs, so `legacy()` still sees what the pilot saw.

Identity fields (task ids, arms, run ids, models, trial paths) are copied
verbatim: they are the join key, and must round-trip, stay auditable against
the source and stay stable across reruns. Run untrusted sources through your
own identity mapping first.

## Reconciliation (recorded 2026-12-13)

Opt-in runs on the real data, one subsection per adapter. "Historical" asks
whether `legacy()` reproduces the pilot; "revised" lists the new verdicts and
why they differ.

**Harbor (Terminal-Bench 2.0, 14 arms)**

- *Historical:* `legacy()` equals the pilot on all 14 arms.
- *Revised:*
  - MAYA: 406 certified, 12 VIOLATED (no stop recorded), 27 unverifiable. Its 418 trials with timing have no timezone on either stamp,
    and 27 have no timing. Until 2026-12-29 all 445 were unverifiable, by a rule
    that required timezones. The rule was dropped after checking all 4,802 such
    trials in the 75 submissions: no trial mixes the two kinds of stamp and no span
    lies within 30 hours of a US or EU clock change. Where Harbor's message states the
    limit (465 trials), the fit is looser than for the others (11.0% more than 5 s
    off, against 4.8%), but no duration is more than 172 s off, so none is an hour
    out.
  - Terminus-KIRA: 5 VIOLATED, of which 3 have no stop recorded and 2 stopped
    late.
  - pilot-real: R7 (applied grant differs from the standard grant) on 445 of
    445. No time excess beyond tolerance on the applied grant. The legacy
    beyond-standard count is 69.
  - C5 "standard" re-scoring of pilot-real gives score 0.7011, rank 7, as the
    pilot said. (Rank 8 until 2026-12-29.)
  - These two figures use the pilot's settings: `legacy()` leaves timed-out
    trials out of the 69, and `missing="exclude"` drops the trials without a
    score. The paper counts every trial past the standard grant (70) and uses
    `missing="as_failure"`, as Harbor's own summaries do: 0.692, joint rank 7.
  - Adapter version 3 (2026-12-31): a trial that records no configuration has an
    unknown grant, where version 2 assumed Harbor's default multiplier of 1, and
    a trial without the `exception_info` field has an unknown stop status. All
    32,803 trials record both, so no verdict changed.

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

## Not built yet (assessed 2026-12-14)

Both items below are on hold until a user appears.

**Native records from `ResourceMonitor` / `DelegationGraph`.** Write a
`RunRecord` from the live objects at the end of a run, so nothing has to be
reconstructed. The caller would supply identity (comparison, arm, task,
repeat) and the score. Its distinctive value is per-node grants in a
delegation graph, and the only known code that runs those is the chamber
harness.

**A pydantic-evals bridge.** pydantic-ai already enforces budgets
(`UsageLimits`) and pydantic-evals checks them per case (`MaxToolCalls`,
`MaxModelRequests`, `MaxDuration`). Delegate agents share one usage pool, so
there are no per-node grants. What certification would add is the
unverifiable-versus-violated distinction, late stops, and the comparison
outputs (C1-C7). An adapter that reads only a report is not feasible:

- A case whose task raises, including `UsageLimitExceeded`, is a failure and
  keeps no metrics, so every stopped run would be UNVERIFIABLE.
- The applied `UsageLimits` are not in the report.
- Tool calls are counted from the live span tree, not stored as a metric.
- Cost is a `Decimal`, which the binary64 input rule refuses.

A working design needs a small task wrapper. It runs the agent under its
`UsageLimits`, catches `UsageLimitExceeded`, and records the limits, the run's
`RunUsage` (tool calls included) and the stop as eval metrics and attributes.
A converter then turns the report into records. Unchecked: whether a report
round-trips through a file, and how per-case duration maps onto the time
check.

See also the [record format](spend-certification-record-format.md).

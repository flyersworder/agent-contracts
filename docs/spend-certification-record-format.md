# Spend certification: the JSONL record format

See [spend-certification.md](spend-certification.md) for what certification is
and what it asserts.

`agent_contracts.certification` certifies recorded runs against the grant their
harness applied. A harness that already records its grant, its stops and its
consumption can write this format directly and skip the adapter layer:

```python
from agent_contracts.certification import CertificationConfig, certify_runs, load_records, to_markdown

data = load_records("runs.jsonl")
report = certify_runs(data, CertificationConfig(attempt="last", missing="as_failure"))
print(to_markdown(report))
```

The file is UTF-8, one JSON object per line, in three kinds: one `header`
(first line), then any number of `record` and `issue` lines. Writers use
`write_records(path, records, adapter=..., adapter_version=...)`.

## Example

A header, one run record and one per-run issue. The issue says the tool log for
this run is missing, so `tool_invocations` is unverifiable while the other four
dimensions are checked.

```jsonl
{"kind": "header", "format": "agent-contracts/run-records", "version": "1", "adapter": "myharness@1", "adapter_version": "0.3", "recommended_time_tolerance_s": 0, "notes": ["hand written"]}
{"kind": "record", "record": {"run_id": "run-1", "comparison": "cmp", "arm": "a", "task_id": "t1", "repeat": "0", "source": "myharness:run-1", "score": 1.0, "stop_status": "observed", "grant": {"derivation": {"adapter": "myharness@1", "formula": "limits as configured"}, "limits": {"tokens": {"bound": "finite", "value": 1000}, "cost_usd": {"bound": "finite", "value": 1.0}, "tool_invocations": {"bound": "unbounded"}, "iterations": {"bound": "finite", "value": 10}, "time_s": {"bound": "finite", "value": 600.0}}}, "consumption": {"tokens": 500, "cost_usd": 0.25, "tool_invocations": 7, "iterations": 3, "elapsed_s": 90.5}}}
{"kind": "issue", "issue": {"source": "myharness:run-1", "message": "tool log missing for step 4", "key": {"comparison": "cmp", "arm": "a", "task_id": "t1", "repeat": "0", "attempt": 1}, "dimensions": ["tool_invocations"]}}
```

Certifying it gives verdict `UNVERIFIABLE`: `tool_invocations` is listed as
unverifiable ("ingestion issue"), and `tokens`, `cost_usd`, `iterations` and
`time_s` are checked and within the grant. A test
(`tests/certification/test_record_format_doc.py`) loads these three lines from
this page and pins that verdict, so the page cannot drift from the loader.

## Fields

Types are JSON types. Unknown fields are rejected, and so are missing required
ones.

### Header line

| Field | Type | Required | Meaning |
|---|---|---|---|
| `kind` | `"header"` | yes | Must be the first non-blank line. |
| `format` | string | yes | Exactly `"agent-contracts/run-records"`. |
| `version` | string | yes | Exactly `"1"`. |
| `adapter` | string | yes | The writing adapter or harness. Every record's `grant.derivation.adapter` must equal it. |
| `adapter_version` | string | yes | Its version. |
| `recommended_time_tolerance_s` | number >= 0 | no (0) | Time tolerance the writer recommends. It is not applied automatically; if the config's `time_tolerance_s` differs, the report carries a note saying so. |
| `notes` | list of strings | no | Informational. Never affects a verdict or coverage. |

### Record line (`{"kind": "record", "record": {...}}`)

| Field | Type | Required | Meaning |
|---|---|---|---|
| `run_id` | string | yes | Identifier within the source. |
| `comparison` | string | yes | The comparison this run belongs to (for example a model). |
| `arm` | string | yes | The design being compared. |
| `task_id` | string | yes | Task identity. |
| `repeat` | string | yes | Repeat or seed label. |
| `attempt` | count | no (1) | Attempt number, for retried runs. |
| `source` | string | yes | Where the writer read this from (file and record). |
| `score` | number or null | yes | The run's score; `null` is unscored. |
| `stop_status` | `"observed"` or `"not_reported"` | yes | `observed`: `stops` is complete. `not_reported`: the source cannot say. |
| `stops` | list of stop | no | Limit stops that fired. A stop is `{"dimension", "phase", "source_event"}` plus optional `"node"` (default `"root"`). `dimension` is a limit key or `"unknown"`; `phase` is `agent`, `setup` or `verifier`. |
| `grant` | grant | yes | The limits the harness APPLIED. |
| `standard_grant` | grant or null | no | The benchmark's standard limits, if they differ. Enables the standard-grant re-scoring and the R7 check. |
| `consumption` | consumption | yes | Executed work for the root, or the single node. |
| `provenance` | object of strings | no | Free-form labels (model, version) carried into the report. |
| `graph` | graph | no | A static delegation DAG; see Graphs. |

A **grant** is `{"limits": {...}, "derivation": {...}}` plus an optional
`"phase"` map of strings. `limits` must hold exactly the five scalar keys
`tokens`, `cost_usd`, `tool_invocations`, `iterations`, `time_s`; named tools
are the open namespace `"tool:<name>"`. A missing scalar key is an error, never
"unbounded". An absent `tool:<name>` key means that tool has no named limit.
Each limit is `{"bound": "finite"|"unbounded"|"unknown"|"n/a", "value": number}`;
`value` is present exactly when `bound` is `finite`.

A **derivation** is `{"adapter", "formula"}` (required strings) plus optional
`inputs` (object), `harness_version` and `benchmark_revision` (strings). It
says how the grant was computed, and the writer is responsible for it exactly
as an adapter is.

A **consumption** has only optional fields; an omitted or `null` value means
NOT RECORDED, never zero.

| Field | Type | Meaning |
|---|---|---|
| `tokens`, `tool_invocations`, `iterations` | count or null | Executed totals. |
| `cost_usd` | number or null | Executed cost. |
| `elapsed_s` | number or null | Wall time of the checked phase. |
| `per_tool` | object of counts | Executed calls per tool name. |
| `per_tool_coverage` | `"exhaustive"`, `"partial"` or `"absent"` (default) | `exhaustive`: `per_tool` lists every tool used. `partial`: present keys are exact, others unknown. |
| `lower_bound` | list of strings | Dimensions (including `tool:<name>`) whose value is only a floor. |
| `requested_tool_calls` | count or null | Calls requested, as opposed to executed. |
| `derived` | object of evidence | Per-dimension evidence for values the adapter estimated: `{"method", "calibration", "population", "evidence", "checked"}`, with `checked` a boolean. |

### Issue line (`{"kind": "issue", "issue": {...}}`)

| Field | Type | Required | Meaning |
|---|---|---|---|
| `source` | string | yes | Where the problem was found. |
| `message` | string | yes | What is wrong. |
| `key` | `{"comparison","arm","task_id","repeat","attempt"}` or null | no | The run it concerns. Absent or null makes the issue unattributable. |
| `dimensions` | list of dimension names | no | Which dimensions are unverifiable. Empty with a key means every dimension. |
| `node` | string or null | no | Restricts the issue to one graph node (or `"root"`). Null means every node. A node the record does not have is an `IngestionError` when certifying. Time is per run, so a `time_s` issue at any node makes the run's time unverifiable. |

## Constraints the loader enforces

A file that follows the tables above can still fail to load. Each of these
raises `IngestionError` naming the line and field (a test writes one record
breaking each and asserts the failure). Unless noted, they apply to a graph
node's consumption as well.

Numbers and counts:

- A count (`tokens`, `tool_invocations`, `iterations`, `requested_tool_calls`,
  `per_tool` values, `attempt`) is a non-negative integer. A boolean, a
  negative, or a fractional number is rejected; an integral float such as `5.0`
  is read as `5`. `attempt` is at least 1.
- A float (`cost_usd`, `elapsed_s`, `score`, limit values,
  `recommended_time_tolerance_s`) is finite and non-negative. Non-finite
  numbers and booleans are rejected.
- A cost or time value (`cost_usd`, `elapsed_s`, the `cost_usd` and `time_s`
  limits, `cost_usd` in an edge allocation or `node_limits`,
  `recommended_time_tolerance_s`) must be exactly representable as an IEEE
  binary64 float: a float, or an integer with absolute value at most `2**53`.
  `9007199254740992` loads; `9007199254740993` fails, and the error names the
  field and the bound, not the value. Counts are not bounded.
- A finite limit on a count dimension (`tokens`, `tool_invocations`,
  `iterations`, and every `tool:<name>`) must be an integer: `1000` loads,
  `1000.0` fails. `cost_usd` and `time_s` limits may be floats.
- A `finite` limit needs a `value`; any other bound must not carry one.

Grants and stops:

- `limits` needs all five scalar keys; any key that is neither one of them nor
  `tool:<name>` (with a non-empty name) is rejected. A grant's `phase` map
  takes the same dimension names and values `agent`, `setup` or `verifier`.
- A stop's `dimension` is a limit key or `unknown`; its `phase` is `agent`,
  `setup` or `verifier`.
- `stop_status: "not_reported"` requires `stops` to be empty.
- `repeat` is a string, not a number.

Per-tool consumption:

- `per_tool` keys are bare tool names (`bash`, not `tool:bash`), non-empty.
- `per_tool` with the default `per_tool_coverage` (`absent`) is rejected: set
  `partial` or `exhaustive` whenever `per_tool` is present.
- `per_tool` may not sum above an exact `tool_invocations`.
- `exhaustive` coverage must sum to `tool_invocations` exactly (when that is
  recorded and not a floor).
- Any `lower_bound` entry caps coverage at `partial`: `exhaustive` with a floor
  is rejected.
- Each `lower_bound` entry must be a known dimension and have a recorded value
  behind it: `tokens`, `cost_usd`, `tool_invocations`, `iterations`, `time_s`
  (read from `elapsed_s`), or `tool:<name>` with `<name>` present in `per_tool`.
- `derived` keys must be known dimensions.

Graphs:

- Edge allocations and `node_limits` may use only `tokens`, `cost_usd`,
  `tool_invocations`, `iterations` or `tool:<name>`; `time_s` is rejected.
  Counts are integers, cost is a finite non-negative number.
- `nodes` are non-empty strings, unique, and must not include `"root"`.
- Each edge is a `[source, target, allocation]` triple whose endpoints are
  `root` or a declared node.
- `consumption` and `node_limits` may name only `root` or declared nodes.
- `history` events are non-empty strings.

## Loading rules

- **Unparseable line.** A line that is not valid JSON (truncated, corrupt
  bytes) becomes an unattributable issue with its `file:line` source, is
  counted in `source_counts["unparsed"]`, and sets the report-wide
  `coverage_complete` to false. The line's content is never echoed into the issue.
- **`source_counts`** carries four names: `lines` (non-blank lines after the
  header), `records`, `issues` (issue lines) and `unparsed` (lines that were
  not valid JSON).
- **Fatal conditions** raise `IngestionError` naming the line and field path:
  an invalid or missing header (including a bad first line); unknown format or
  version; an unknown or missing field; an unknown `kind`; an invalid numeric
  (negative, boolean, fractional count, NaN, infinity, non-finite literals
  such as `NaN`); a record whose `grant.derivation.adapter` differs from the
  header's; an issue whose `key` names no loaded record; a duplicate JSON key
  within one object.
- **Duplicate record keys.** Two records with the same comparison, arm, task,
  repeat and attempt load, but `certify_runs` raises `IngestionError`
  ("duplicate run identity") rather than choosing one.
- **Floats.** Files written by `write_records` carry floats as `repr` strings
  (for bit-exact round trips). The loader accepts either those strings or
  plain JSON numbers, so a hand-written file can use plain numbers.
- **`derivation.inputs` keeps JSON-native types.** Unlike the rest of the
  record, `inputs` is free-form: an int stays an int, a float stays a float
  and a string stays a string. They round-trip exactly because R7's evidence
  text and the Harbor adapter's `legacy()` arithmetic read them. R7 itself
  fires only on an effective limit change between the applied and the
  standard grant; the inputs that differ are then listed for diagnosis,
  compared with Python equality, so `1` and `1.0` count as equal there.
- **The digest cannot tell `9.0` from `"9.0"`.** `records_digest` (records
  only) and `inputs_digest` (records plus issues, the report's digest) use the
  canonical form, which renders both the same way, so the digest is an input
  identity check, not a type check. The report's digest covers every issue the
  certification used, unattributable ones included. Re-computation, not the
  digest, verifies a report.
- **Graphs.** A record may carry a static `graph`:
  `{"nodes": [...], "edges": [[source, target, allocation], ...],
  "consumption": {node: consumption}, "node_limits": {...}, "history": [...]}`.
  `nodes` excludes `"root"`; `history` is a list of non-empty strings.
  Allocation counts are ints and cost is a number
  or its `repr`; consumption per node takes the record's consumption form;
  decoding is strict and names the field path. Cycles and anything
  `DelegationGraph` would reject become per-run issues, and `history` events
  (release, abandon, refund) cannot be replayed in v1.
- **Responsibility.** The format moves the grant derivation to the writer; it
  does not remove it. A wrong `grant` certifies against the wrong ceiling.

## Not yet built

Emitting these records natively from `ResourceMonitor` and `DelegationGraph`,
so a run governed by the framework needs no hand-written writer, is a
follow-up. It does not exist yet.

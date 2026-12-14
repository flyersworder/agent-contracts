"""The generic JSONL record format: any harness can be certified without an adapter.

Layout (UTF-8, one JSON object per line, written with sorted keys)::

    {"kind": "header", "format": "agent-contracts/run-records", "version": "1",
     "adapter": ..., "adapter_version": ..., "recommended_time_tolerance_s": ...,
     "notes": [...]}
    {"kind": "record", "record": {...}}
    {"kind": "issue", "issue": {...}}

Encoding is :func:`canonical`, so floats travel as ``repr`` strings and the
decoder, which knows each field's type, turns them back bit-exactly. Plain JSON
numbers are accepted on input as well, so a file can be written by hand.
Except for the free-form ``derivation.inputs`` of a grant, which keep their
JSON-native types (a float stays a JSON number, so ``9.0`` and ``"9.0"`` and
``9`` round-trip as themselves). The digest cannot distinguish ``9.0`` from
``"9.0"``: it uses :func:`canonical`, which renders both the same way.

Decoding is strict: an unknown or missing required field is an
:class:`IngestionError` naming the field. Loading never echoes a line's
content into an issue.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterable, Mapping, Sequence
from enum import Enum
from pathlib import Path
from typing import NoReturn

from agent_contracts.certification.canonical import canonical
from agent_contracts.certification.model import (
    Bound,
    Consumption,
    Coverage,
    Derivation,
    DerivedEvidence,
    Grant,
    GraphSpec,
    IngestionError,
    IngestionIssue,
    IngestionResult,
    Limit,
    RecordKey,
    RunRecord,
    Stop,
    StopStatus,
    _binary64_value,
    as_count,
    is_count,
    is_dimension,
)
from agent_contracts.core.contract import BINARY64_EXACT_INT_BOUND

RECORD_FORMAT = "agent-contracts/run-records"
RECORD_FORMAT_VERSION = "1"

_HEADER_FIELDS = {"kind", "format", "version", "adapter", "adapter_version"}
_HEADER_OPTIONAL = {"recommended_time_tolerance_s", "notes"}


# ---------------------------------------------------------------- decoding helpers


def _fail(where: str, message: str) -> NoReturn:
    raise IngestionError(f"{where}: {message}")


def _obj(value: object, where: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        _fail(where, "expected an object")
    return value


def _check_fields(
    data: Mapping[str, object], where: str, required: Iterable[str], optional: Iterable[str] = ()
) -> None:
    allowed = set(required) | set(optional)
    for name in data:
        if name not in allowed:
            _fail(where, f"unknown field {name!r}")
    for name in required:
        if name not in data:
            _fail(where, f"missing field {name!r}")


def _str(value: object, where: str) -> str:
    if not isinstance(value, str):
        _fail(where, "expected a string")
    return value


def _opt_str(value: object, where: str) -> str | None:
    return None if value is None else _str(value, where)


def _num(value: object, where: str) -> int | float:
    """An int, a finite float, or the ``repr`` string of a finite float."""
    if isinstance(value, bool):
        _fail(where, "a boolean is not a number")
    if isinstance(value, (int, float)):
        number: int | float = value
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            _fail(where, "not a number")
        if repr(number) != value:
            _fail(where, "not the repr of a float")
    else:
        _fail(where, "not a number")
    try:
        finite = math.isfinite(number)
    except OverflowError:
        finite = False
    if not finite:
        _fail(where, "not a finite number")
    return number


def _check_inputs(value: object, where: str) -> None:
    """Reject non-finite numbers anywhere inside free-form derivation inputs."""
    if isinstance(value, float) and not math.isfinite(value):
        _fail(where, "not a finite number")
    elif isinstance(value, Mapping):
        for k, v in value.items():
            _check_inputs(v, f"{where}.{k}")
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _check_inputs(v, f"{where}[{i}]")


def _native(value: object, where: str) -> object:
    """JSON-native rendering of free-form inputs: floats stay JSON numbers."""
    if isinstance(value, Enum):
        raise TypeError(f"{where}: enums cannot be rendered as JSON-native inputs")
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise TypeError(f"{where}: non-finite float {value!r}")
        return value
    if isinstance(value, Mapping):
        out: dict[str, object] = {}
        for k in sorted(value):
            if not isinstance(k, str):
                raise TypeError(f"{where}: mapping key of type {type(k).__name__}")
            out[k] = _native(value[k], f"{where}.{k}")
        return out
    if isinstance(value, (list, tuple)):
        return [_native(v, f"{where}[{i}]") for i, v in enumerate(value)]
    raise TypeError(f"{where}: cannot render a {type(value).__name__}")


def _opt_num(value: object, where: str) -> int | float | None:
    return None if value is None else _num(value, where)


def _count(value: object, where: str) -> int | None:
    if isinstance(value, str):
        _fail(where, "not a number")
    return as_count(value, field=where)


def _str_list(value: object, where: str) -> list[str]:
    if not isinstance(value, (list, tuple)):
        _fail(where, "expected a list")
    return [_str(v, f"{where}[{i}]") for i, v in enumerate(value)]


def _str_map(value: object, where: str) -> dict[str, str]:
    return {k: _str(v, f"{where}.{k}") for k, v in _obj(value, where).items()}


# ---------------------------------------------------------------- component decoders


def _limit(data: object, where: str) -> Limit:
    d = _obj(data, where)
    _check_fields(d, where, ("bound",), ("value",))
    return Limit(
        bound=Bound(_str(d["bound"], f"{where}.bound")),
        value=_opt_num(d.get("value"), f"{where}.value"),
    )


def _derivation(data: object, where: str) -> Derivation:
    d = _obj(data, where)
    _check_fields(
        d, where, ("adapter", "formula"), ("inputs", "harness_version", "benchmark_revision")
    )
    inputs = _obj(d.get("inputs", {}), f"{where}.inputs")
    _check_inputs(inputs, f"{where}.inputs")
    return Derivation(
        adapter=_str(d["adapter"], f"{where}.adapter"),
        formula=_str(d["formula"], f"{where}.formula"),
        inputs=inputs,
        harness_version=_opt_str(d.get("harness_version"), f"{where}.harness_version"),
        benchmark_revision=_opt_str(d.get("benchmark_revision"), f"{where}.benchmark_revision"),
    )


def _grant(data: object, where: str) -> Grant:
    d = _obj(data, where)
    _check_fields(d, where, ("limits", "derivation"), ("phase",))
    limits = {
        k: _limit(v, f"{where}.limits.{k}") for k, v in _obj(d["limits"], f"{where}.limits").items()
    }
    return Grant(
        limits=limits,
        derivation=_derivation(d["derivation"], f"{where}.derivation"),
        phase=_str_map(d.get("phase", {}), f"{where}.phase"),
    )


def _evidence(data: object, where: str) -> DerivedEvidence:
    d = _obj(data, where)
    fields = ("method", "calibration", "population", "evidence", "checked")
    _check_fields(d, where, fields)
    checked = d["checked"]
    if not isinstance(checked, bool):
        _fail(f"{where}.checked", "expected a boolean")
    return DerivedEvidence(
        method=_str(d["method"], f"{where}.method"),
        calibration=_str(d["calibration"], f"{where}.calibration"),
        population=_str(d["population"], f"{where}.population"),
        evidence=_str(d["evidence"], f"{where}.evidence"),
        checked=checked,
    )


def _consumption(data: object, where: str) -> Consumption:
    d = _obj(data, where)
    _check_fields(
        d,
        where,
        (),
        (
            "tokens",
            "cost_usd",
            "tool_invocations",
            "iterations",
            "per_tool",
            "per_tool_coverage",
            "elapsed_s",
            "lower_bound",
            "requested_tool_calls",
            "derived",
        ),
    )
    per_tool: dict[str, int] = {}
    for k, v in _obj(d.get("per_tool", {}), f"{where}.per_tool").items():
        n = _count(v, f"{where}.per_tool.{k}")
        if n is None:
            _fail(f"{where}.per_tool.{k}", "expected a count")
        per_tool[k] = n
    return Consumption(
        tokens=_count(d.get("tokens"), f"{where}.tokens"),
        cost_usd=_opt_num(d.get("cost_usd"), f"{where}.cost_usd"),
        tool_invocations=_count(d.get("tool_invocations"), f"{where}.tool_invocations"),
        iterations=_count(d.get("iterations"), f"{where}.iterations"),
        per_tool=per_tool,
        per_tool_coverage=Coverage(
            _str(d.get("per_tool_coverage", Coverage.ABSENT.value), f"{where}.per_tool_coverage")
        ),
        elapsed_s=_opt_num(d.get("elapsed_s"), f"{where}.elapsed_s"),
        lower_bound=frozenset(_str_list(d.get("lower_bound", []), f"{where}.lower_bound")),
        requested_tool_calls=_count(d.get("requested_tool_calls"), f"{where}.requested_tool_calls"),
        derived={
            k: _evidence(v, f"{where}.derived.{k}")
            for k, v in _obj(d.get("derived", {}), f"{where}.derived").items()
        },
    )


def _allocation(data: object, where: str) -> dict[str, int | float]:
    """Typed allocation values: counts as ints, cost as a number or its repr."""
    out: dict[str, int | float] = {}
    for k, v in _obj(data, where).items():
        if not is_dimension(k):
            _fail(f"{where}.{k}", "not a dimension name")
        if is_count(k):
            n = _count(v, f"{where}.{k}")
            if n is None:
                _fail(f"{where}.{k}", "expected a count")
            out[k] = n
        else:
            out[k] = _num(v, f"{where}.{k}")
    return out


def _graph(data: object, where: str) -> GraphSpec:
    d = _obj(data, where)
    _check_fields(d, where, ("nodes", "edges", "consumption"), ("node_limits", "history"))
    edges_raw = d["edges"]
    if not isinstance(edges_raw, (list, tuple)):
        _fail(f"{where}.edges", "expected a list")
    edges: list[tuple[str, str, dict[str, int | float]]] = []
    for i, edge in enumerate(edges_raw):
        at = f"{where}.edges[{i}]"
        if not isinstance(edge, (list, tuple)) or len(edge) != 3:
            _fail(at, "expected a [source, target, allocation] triple")
        edges.append(
            (_str(edge[0], f"{at}[0]"), _str(edge[1], f"{at}[1]"), _allocation(edge[2], f"{at}[2]"))
        )
    consumption = {
        k: _consumption(v, f"{where}.consumption.{k}")
        for k, v in _obj(d["consumption"], f"{where}.consumption").items()
    }
    node_limits = {
        k: _allocation(v, f"{where}.node_limits.{k}")
        for k, v in _obj(d.get("node_limits", {}), f"{where}.node_limits").items()
    }
    try:
        return GraphSpec(
            nodes=tuple(_str_list(d["nodes"], f"{where}.nodes")),
            edges=tuple(edges),
            consumption=consumption,
            node_limits=node_limits,
            history=tuple(_str_list(d.get("history", []), f"{where}.history")),
        )
    except ValueError as exc:
        _fail(where, str(exc))


def _stop(data: object, where: str) -> Stop:
    d = _obj(data, where)
    _check_fields(d, where, ("dimension", "phase", "source_event"), ("node",))
    return Stop(
        dimension=_str(d["dimension"], f"{where}.dimension"),
        phase=_str(d["phase"], f"{where}.phase"),
        node=_str(d.get("node", "root"), f"{where}.node"),
        source_event=_str(d["source_event"], f"{where}.source_event"),
    )


def _key(data: object, where: str) -> RecordKey:
    d = _obj(data, where)
    _check_fields(d, where, ("comparison", "arm", "task_id", "repeat", "attempt"))
    attempt = _count(d["attempt"], f"{where}.attempt")
    if attempt is None:
        _fail(f"{where}.attempt", "expected a count")
    return RecordKey(
        _str(d["comparison"], f"{where}.comparison"),
        _str(d["arm"], f"{where}.arm"),
        _str(d["task_id"], f"{where}.task_id"),
        _str(d["repeat"], f"{where}.repeat"),
        attempt,
    )


# ---------------------------------------------------------------- public (de)serialisers


def record_to_dict(record: RunRecord) -> dict[str, object]:
    """The canonical JSON-ready form of ``record``.

    A ``GraphSpec`` takes the same canonical form: each edge is
    ``[source, target, allocation]`` with count values as JSON ints and cost as
    its ``repr`` string.
    """
    out = canonical(record)
    assert isinstance(out, dict)
    out["grant"]["derivation"]["inputs"] = _native(record.grant.derivation.inputs, "grant.inputs")
    if record.standard_grant is not None:
        out["standard_grant"]["derivation"]["inputs"] = _native(
            record.standard_grant.derivation.inputs, "standard_grant.inputs"
        )
    return out


def record_from_dict(data: Mapping[str, object]) -> RunRecord:
    """Strict inverse of :func:`record_to_dict`."""
    where = "record"
    d = _obj(data, where)
    _check_fields(
        d,
        where,
        (
            "run_id",
            "comparison",
            "arm",
            "task_id",
            "repeat",
            "grant",
            "consumption",
            "score",
            "stop_status",
            "source",
        ),
        ("attempt", "standard_grant", "stops", "provenance", "graph"),
    )
    graph = d.get("graph")
    stops = d.get("stops", [])
    if not isinstance(stops, (list, tuple)):
        _fail("record.stops", "expected a list")
    attempt = _count(d["attempt"], "record.attempt") if "attempt" in d else 1
    if attempt is None:
        _fail("record.attempt", "expected a count")
    standard = d.get("standard_grant")
    try:
        return RunRecord(
            run_id=_str(d["run_id"], "record.run_id"),
            comparison=_str(d["comparison"], "record.comparison"),
            arm=_str(d["arm"], "record.arm"),
            task_id=_str(d["task_id"], "record.task_id"),
            repeat=_str(d["repeat"], "record.repeat"),
            attempt=attempt,
            grant=_grant(d["grant"], "record.grant"),
            standard_grant=None if standard is None else _grant(standard, "record.standard_grant"),
            consumption=_consumption(d["consumption"], "record.consumption"),
            score=_opt_num(d["score"], "record.score"),
            stops=tuple(_stop(s, f"record.stops[{i}]") for i, s in enumerate(stops)),
            stop_status=StopStatus(_str(d["stop_status"], "record.stop_status")),
            provenance=_str_map(d.get("provenance", {}), "record.provenance"),
            graph=None if graph is None else _graph(graph, "record.graph"),
            source=_str(d["source"], "record.source"),
        )
    except IngestionError:
        raise
    except ValueError as exc:
        raise IngestionError(f"record: {exc}") from exc


def issue_to_dict(issue: IngestionIssue) -> dict[str, object]:
    out = canonical(issue)
    assert isinstance(out, dict)
    return out


def issue_from_dict(data: Mapping[str, object]) -> IngestionIssue:
    where = "issue"
    d = _obj(data, where)
    _check_fields(d, where, ("source", "message"), ("key", "dimensions", "node"))
    key = d.get("key")
    dimensions = _str_list(d.get("dimensions", []), "issue.dimensions")
    for dim in dimensions:
        if not is_dimension(dim):
            _fail("issue.dimensions", "not a dimension name")
    try:
        return IngestionIssue(
            source=_str(d["source"], "issue.source"),
            message=_str(d["message"], "issue.message"),
            key=None if key is None else _key(key, "issue.key"),
            dimensions=frozenset(dimensions),
            node=_opt_str(d.get("node"), "issue.node"),
        )
    except IngestionError:
        raise
    except ValueError as exc:
        raise IngestionError(f"issue: {exc}") from exc


# ---------------------------------------------------------------- file I/O


def _dumps(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, allow_nan=False)


def write_records(
    path: str | os.PathLike[str],
    records: Iterable[RunRecord],
    *,
    adapter: str,
    adapter_version: str,
    issues: Iterable[IngestionIssue] = (),
    recommended_time_tolerance_s: float = 0.0,
    notes: Sequence[str] = (),
) -> None:
    """Write ``records`` and ``issues`` as a header plus one JSON object per line.

    Raises ``ValueError`` (naming the field, never the value) when
    ``recommended_time_tolerance_s`` is not a finite, non-negative, exactly
    binary64-representable number: it is never silently rounded.
    """
    recommended_time_tolerance_s = float(
        _binary64_value(recommended_time_tolerance_s, "recommended_time_tolerance_s")  # type: ignore[arg-type]
    )
    lines = [
        _dumps(
            {
                "kind": "header",
                "format": RECORD_FORMAT,
                "version": RECORD_FORMAT_VERSION,
                "adapter": adapter,
                "adapter_version": adapter_version,
                "recommended_time_tolerance_s": canonical(float(recommended_time_tolerance_s)),
                "notes": list(notes),
            }
        )
    ]
    for record in records:
        if record.grant.derivation.adapter != adapter:
            raise IngestionError(
                f"record {record.run_id!r}: grant.derivation.adapter "
                f"{record.grant.derivation.adapter!r} differs from the header adapter {adapter!r}"
            )
        lines.append(_dumps({"kind": "record", "record": record_to_dict(record)}))
    for issue in issues:
        lines.append(_dumps({"kind": "issue", "issue": issue_to_dict(issue)}))
    target = Path(path)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in pairs:
        if k in out:
            raise IngestionError(f"duplicate key {k!r}")
        out[k] = v
    return out


def _reject_constant(name: str) -> NoReturn:
    raise IngestionError(f"non-finite literal {name}")


def _header(obj: Mapping[str, object], where: str) -> tuple[str, str, float, tuple[str, ...]]:
    if obj.get("kind") != "header":
        _fail(where, "the first line must be the header")
    _check_fields(obj, where, _HEADER_FIELDS, _HEADER_OPTIONAL)
    if obj["format"] != RECORD_FORMAT:
        _fail(where, "unrecognised format")
    if obj["version"] != RECORD_FORMAT_VERSION:
        _fail(where, f"unsupported format version (expected {RECORD_FORMAT_VERSION!r})")
    tolerance = _num(obj.get("recommended_time_tolerance_s", 0.0), f"{where}.tolerance")
    if isinstance(tolerance, int) and abs(tolerance) > BINARY64_EXACT_INT_BOUND:
        # float() would round it silently: refuse, naming the bound, never the value.
        _fail(f"{where}.tolerance", "must be exactly representable as a binary64 float")
    if tolerance < 0:
        _fail(f"{where}.tolerance", "must be non-negative")
    return (
        _str(obj["adapter"], f"{where}.adapter"),
        _str(obj["adapter_version"], f"{where}.adapter_version"),
        float(tolerance),
        tuple(_str_list(obj.get("notes", []), f"{where}.notes")),
    )


def load_records(path: str | os.PathLike[str]) -> IngestionResult:
    """Load a file written by :func:`write_records` (or by hand, in the same form).

    ``source_counts`` is ``lines`` (non-blank lines after the header),
    ``records``, ``issues`` (issue lines) and ``unparsed`` (lines that were not
    valid JSON; each becomes an unattributable issue).
    """
    name = str(path)
    raw_lines = Path(path).read_bytes().split(b"\n")
    header: tuple[str, str, float, tuple[str, ...]] | None = None
    records: list[RunRecord] = []
    issues: list[IngestionIssue] = []
    issue_lines: list[tuple[int, IngestionIssue]] = []
    n_lines = n_records = n_issues = n_unparsed = 0
    for number, raw in enumerate(raw_lines, start=1):
        if not raw.strip():
            continue
        where = f"{name}:{number}"
        try:
            obj = json.loads(
                raw.decode("utf-8"),
                parse_constant=_reject_constant,
                object_pairs_hook=_no_duplicates,
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            if header is None:
                raise IngestionError(f"{where}: the first line is not a valid header") from None
            n_lines += 1
            n_unparsed += 1
            issues.append(
                IngestionIssue(
                    source=where, message="line is not valid JSON (truncated or corrupt)"
                )
            )
            continue
        except IngestionError as exc:
            raise IngestionError(f"{where}: {exc}") from None
        try:
            if not isinstance(obj, dict):
                _fail("line", "expected a JSON object")
            if header is None:
                header = _header(obj, "header")
                continue
            n_lines += 1
            kind = obj.get("kind")
            if kind == "record":
                _check_fields(obj, "line", ("kind", "record"))
                record = record_from_dict(_obj(obj["record"], "record"))
                if record.grant.derivation.adapter != header[0]:
                    _fail("record.grant.derivation.adapter", "differs from the header adapter")
                records.append(record)
                n_records += 1
            elif kind == "issue":
                _check_fields(obj, "line", ("kind", "issue"))
                issue = issue_from_dict(_obj(obj["issue"], "issue"))
                issues.append(issue)
                issue_lines.append((number, issue))
                n_issues += 1
            else:
                _fail("line", "unknown kind")
        except IngestionError as exc:
            raise IngestionError(f"{where}: {exc}") from None
    if header is None:
        raise IngestionError(f"{name}: no header line")
    known = {r.key for r in records}
    for number, issue in issue_lines:
        if issue.key is not None and issue.key not in known:
            raise IngestionError(f"{name}:{number}: issue names no loaded record")
    adapter, adapter_version, tolerance, notes = header
    return IngestionResult(
        records=tuple(records),
        issues=tuple(issues),
        source_counts={
            "lines": n_lines,
            "records": n_records,
            "issues": n_issues,
            "unparsed": n_unparsed,
        },
        adapters={adapter: adapter_version},
        recommended_time_tolerance_s=tolerance,
        notes=notes,
    )

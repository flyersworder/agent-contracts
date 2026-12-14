"""Immutable, validated record types for spend certification.

Imports only the standard library. Every mapping field is frozen recursively on
construction, every count is a non-negative ``int`` (booleans and ``5.0`` are
rejected), and every float is finite.
"""

from __future__ import annotations

import math
import numbers
import operator
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import NamedTuple

from agent_contracts.core.contract import _require_binary64

SCALAR_DIMENSIONS: tuple[str, ...] = (
    "tokens",
    "cost_usd",
    "tool_invocations",
    "iterations",
    "time_s",
)
COUNT_DIMENSIONS: frozenset[str] = frozenset({"tokens", "tool_invocations", "iterations"})
NOTHING_TO_CERTIFY = "nothing to certify"  # reason a run (or a standard grant) bounds nothing
NOTHING_DIMENSION = "*"  # pseudo-dimension keying that reason in ``unverifiable``
PHASES: frozenset[str] = frozenset({"agent", "setup", "verifier"})
_TOOL_PREFIX = "tool:"


class IngestionError(ValueError):
    """A fatal problem reading a source."""


def is_dimension(name: str) -> bool:
    """True for a scalar dimension or a named tool ``tool:<name>``."""
    return name in SCALAR_DIMENSIONS or (
        name.startswith(_TOOL_PREFIX) and len(name) > len(_TOOL_PREFIX)
    )


def is_count(dimension: str) -> bool:
    """True when the dimension is integer-valued."""
    return dimension in COUNT_DIMENSIONS or dimension.startswith(_TOOL_PREFIX)


def _freeze(value: object) -> object:
    """Recursively freeze: Mapping -> MappingProxyType, list/tuple -> tuple."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(v) for v in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(v) for v in value)
    return value


def _set(obj: object, name: str, value: object) -> None:
    object.__setattr__(obj, name, value)


# Cost and time are exactly representable as binary64 (core ``_require_binary64``):
# a float, or an int with abs(value) <= 2**53. Counts stay unbounded ints.
_BINARY64_DIMENSIONS = frozenset({"cost_usd", "time_s"})


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_str(value: object, name: str, *, optional: bool = False) -> None:
    """The loader reads these fields as strings; reject anything it would reject."""
    if optional and value is None:
        return
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a str, got {type(value).__name__}")


def _check_count(value: object, name: str) -> None:
    if not _is_int(value) or value < 0:  # type: ignore[operator]
        raise ValueError(f"{name} must be a non-negative int, got {value!r}")


def _plain_number(value: object) -> object:
    """A numpy (or other) scalar as the plain int or float it equals; else unchanged.

    A plain int or float passes through. A float subclass (``np.float64``)
    becomes its ``float``, so it digests and serialises as the float does. A
    numpy int becomes its ``int`` (``operator.index``), and a non-rational real
    whose ``float()`` round trip loses nothing (``np.float32``) becomes that
    float. Anything else (bool, ``Decimal``, ``Fraction``, ``str``) is returned
    unchanged for the checks to refuse.
    """
    if isinstance(value, bool) or type(value) in (int, float):
        return value
    if isinstance(value, float):
        return float(value)
    if isinstance(value, numbers.Integral):
        return int(operator.index(value))
    if isinstance(value, numbers.Real) and not isinstance(value, numbers.Rational):
        as_float = float(value)
        if as_float == value or math.isnan(as_float):
            return as_float
    return value


def _check_float(value: object, name: str) -> None:
    """Finite and non-negative; the message names the field, never the value."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number, got {type(value).__name__}")
    try:
        ok = math.isfinite(value) and value >= 0
    except OverflowError:  # an int beyond float range
        ok = False
    if not ok:
        raise ValueError(f"{name} must be a finite non-negative number")


def _binary64_value(value: object, name: str) -> object:
    """A cost or time value: plain, exactly binary64 (bound first), then the sign."""
    value = _plain_number(value)
    _require_binary64(value, name)
    _check_float(value, name)
    return value


def as_count(value: object, *, field: str) -> int | None:
    """Coerce a source value to a count: None passes, integral floats become int."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise IngestionError(f"{field}: boolean is not a count ({value!r})")
    if isinstance(value, int):
        if value < 0:
            raise IngestionError(f"{field}: negative count ({value!r})")
        return value
    if isinstance(value, float):
        if not math.isfinite(value) or value != int(value):
            raise IngestionError(f"{field}: not an integral count ({value!r})")
        if value < 0:
            raise IngestionError(f"{field}: negative count ({value!r})")
        return int(value)
    raise IngestionError(f"{field}: not a number ({value!r})")


class Bound(StrEnum):
    FINITE = "finite"
    UNBOUNDED = "unbounded"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "n/a"


class Coverage(StrEnum):
    EXHAUSTIVE = "exhaustive"  # per_tool lists every tool used; sums to the aggregate
    PARTIAL = "partial"  # counts for present keys are exact; other tools unknown
    ABSENT = "absent"  # no per-tool information


class StopStatus(StrEnum):
    OBSERVED = "observed"  # the source reports stops; `stops` is complete
    NOT_REPORTED = "not_reported"  # the source cannot say


@dataclass(frozen=True, kw_only=True)
class Limit:
    bound: Bound
    value: int | float | None = None  # set iff FINITE; finite and >= 0

    def __post_init__(self) -> None:
        _set(self, "bound", Bound(self.bound))
        if self.bound is Bound.FINITE:
            if self.value is None:
                raise ValueError("a FINITE limit needs a value")
            _set(self, "value", _plain_number(self.value))
            _check_float(self.value, "limit value")
        elif self.value is not None:
            raise ValueError(f"a {self.bound.value} limit must not carry a value")


@dataclass(frozen=True, kw_only=True)
class Derivation:
    adapter: str  # "harbor@1"
    formula: str
    inputs: Mapping[str, object] = field(default_factory=dict)
    harness_version: str | None = None
    benchmark_revision: str | None = None

    def __post_init__(self) -> None:
        _check_str(self.adapter, "derivation adapter")
        _check_str(self.formula, "derivation formula")
        _check_str(self.harness_version, "derivation harness_version", optional=True)
        _check_str(self.benchmark_revision, "derivation benchmark_revision", optional=True)
        _set(self, "inputs", _freeze(self.inputs))


@dataclass(frozen=True, kw_only=True)
class Grant:
    limits: Mapping[str, Limit]
    derivation: Derivation
    phase: Mapping[str, str] = field(default_factory=dict)  # missing = "agent"

    def __post_init__(self) -> None:
        missing = [k for k in SCALAR_DIMENSIONS if k not in self.limits]
        if missing:
            raise ValueError(f"grant is missing scalar limits: {missing}")
        for key, lim in self.limits.items():
            if not is_dimension(key):
                raise ValueError(f"unknown grant dimension {key!r}")
            if not isinstance(lim, Limit):
                raise ValueError(f"limit for {key!r} must be a Limit")
            if is_count(key) and lim.bound is Bound.FINITE and not _is_int(lim.value):
                raise ValueError(f"count limit {key!r} must be an int, got {lim.value!r}")
            if key in _BINARY64_DIMENSIONS and lim.bound is Bound.FINITE:
                _require_binary64(lim.value, f"{key} limit")
        for dim, ph in self.phase.items():
            if not is_dimension(dim):
                raise ValueError(f"unknown phase dimension {dim!r}")
            if ph not in PHASES:
                raise ValueError(f"unknown phase {ph!r} for {dim!r}")
        _set(self, "limits", _freeze(self.limits))
        _set(self, "phase", _freeze(self.phase))


@dataclass(frozen=True, kw_only=True)
class DerivedEvidence:
    method: str
    calibration: str
    population: str
    evidence: str
    checked: bool

    def __post_init__(self) -> None:
        for name in ("method", "calibration", "population", "evidence"):
            _check_str(getattr(self, name), f"derived evidence {name}")
        if not isinstance(self.checked, bool):
            raise ValueError("derived evidence checked must be a bool")

    def complete(self) -> bool:
        return (
            all(s for s in (self.method, self.calibration, self.population, self.evidence))
            and self.checked is True
        )


@dataclass(frozen=True, kw_only=True)
class Consumption:
    """EXECUTED work. None = not recorded (never zero, never unbounded)."""

    tokens: int | None = None
    cost_usd: float | None = None
    tool_invocations: int | None = None
    iterations: int | None = None
    per_tool: Mapping[str, int] = field(default_factory=dict)
    per_tool_coverage: Coverage = Coverage.ABSENT
    elapsed_s: float | None = None
    lower_bound: frozenset[str] = frozenset()  # dims whose value is only a floor
    requested_tool_calls: int | None = None
    derived: Mapping[str, DerivedEvidence] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("tokens", "tool_invocations", "iterations", "requested_tool_calls"):
            v = getattr(self, name)
            if v is not None:
                _check_count(v, name)
        # Cost and time: exactly representable as binary64 (checked first, so a
        # huge int is named by its bound, never echoed).
        if self.cost_usd is not None:
            _set(self, "cost_usd", _binary64_value(self.cost_usd, "cost_usd"))
        if self.elapsed_s is not None:
            _set(self, "elapsed_s", _binary64_value(self.elapsed_s, "elapsed_s"))
        coverage = Coverage(self.per_tool_coverage)
        for tool, n in self.per_tool.items():
            if not tool or tool.startswith(_TOOL_PREFIX):
                raise ValueError(f"per_tool keys are bare tool names, got {tool!r}")
            _check_count(n, f"per_tool[{tool!r}]")
        if coverage is Coverage.ABSENT and self.per_tool:
            raise ValueError("ABSENT coverage cannot carry per_tool counts")
        lower = frozenset(self.lower_bound)
        for dim in lower:
            if not is_dimension(dim):
                raise ValueError(f"lower_bound names unknown dimension {dim!r}")
            if dim.startswith(_TOOL_PREFIX):
                if dim[len(_TOOL_PREFIX) :] not in self.per_tool:
                    raise ValueError(f"floor {dim!r} has no per_tool value behind it")
            elif getattr(self, "elapsed_s" if dim == "time_s" else dim) is None:
                raise ValueError(f"floor {dim!r} has no recorded value behind it")
        for dim in self.derived:
            if not is_dimension(dim):
                raise ValueError(f"derived names unknown dimension {dim!r}")
        total = sum(self.per_tool.values())
        aggregate_exact = self.tool_invocations is not None and "tool_invocations" not in lower
        if aggregate_exact and total > self.tool_invocations:  # type: ignore[operator]
            raise ValueError(
                f"per_tool sums to {total}, above the exact aggregate {self.tool_invocations}"
            )
        if coverage is Coverage.EXHAUSTIVE:
            if lower:
                raise ValueError("with any floor present, coverage is at most PARTIAL")
            if aggregate_exact and total != self.tool_invocations:
                raise ValueError(
                    f"EXHAUSTIVE per_tool sums to {total}, not {self.tool_invocations}"
                )
        _set(self, "per_tool_coverage", coverage)
        _set(self, "lower_bound", lower)
        _set(self, "per_tool", _freeze(self.per_tool))
        _set(self, "derived", _freeze(self.derived))


@dataclass(frozen=True, kw_only=True)
class Stop:
    dimension: str  # as in Grant.limits, or "unknown"
    phase: str  # "agent" | "setup" | "verifier"
    node: str = "root"
    source_event: str

    def __post_init__(self) -> None:
        _check_str(self.dimension, "stop dimension")
        _check_str(self.phase, "stop phase")
        _check_str(self.node, "stop node")
        _check_str(self.source_event, "stop source_event")
        if self.dimension != "unknown" and not is_dimension(self.dimension):
            raise ValueError(f"unknown stop dimension {self.dimension!r}")
        if self.phase not in PHASES:
            raise ValueError(f"unknown stop phase {self.phase!r}")


GRAPH_ROOT = "root"
CONSERVED_SCALARS: tuple[str, ...] = ("tokens", "cost_usd", "tool_invocations", "iterations")


def _check_allocation(values: object, where: str) -> dict[str, int | float]:
    """Validate one edge allocation or node-limit mapping and return a copy."""
    if not isinstance(values, Mapping):
        raise ValueError(f"{where} must be a mapping, got {values!r}")
    out: dict[str, int | float] = {}
    for key, value in values.items():
        if not isinstance(key, str) or not (
            key in CONSERVED_SCALARS or (key.startswith(_TOOL_PREFIX) and is_dimension(key))
        ):
            raise ValueError(
                f"{where}: allocation key {key!r} is not a conserved dimension or a tool:<name>"
            )
        if is_count(key):
            _check_count(value, f"{where}[{key!r}]")
        else:
            value = _binary64_value(value, f"{where}[{key!r}]")
        out[key] = value
    return out


def _edge_sort_key(edge: tuple[str, str, Mapping[str, int | float]]) -> tuple[object, ...]:
    source, target, allocation = edge
    return (source, target, sorted((k, repr(v)) for k, v in allocation.items()))


@dataclass(frozen=True, kw_only=True)
class GraphSpec:
    """A static, sealed delegation DAG: nodes, edge allocations, per-node spend.

    ``nodes`` excludes ``"root"``. Each edge is ``(source, target, allocation)``
    with keys ``tokens``, ``cost_usd``, ``tool_invocations``, ``iterations`` or
    ``tool:<name>`` (count values are ``int``). ``consumption["root"]`` is the
    root's own LOCAL spend; the run total stays on ``RunRecord.consumption``.
    ``node_limits`` are optional node-level limits an adapter could also read:
    they are only validated against the in-flow the edges derive. ``history``
    names dynamic events seen in the source (release, abandon, refund), which v1
    cannot replay.

    Nodes and edges are stored sorted: a static sealed graph's flows do not
    depend on declaration order (replay allocates in topological order), so two
    records describing the same graph are equal and share a digest.
    Cycles and anything else ``DelegationGraph.allocate()``/``seal()`` rejects
    are per-run ingestion issues (see ``graph_issues``), not construction errors.
    """

    nodes: tuple[str, ...]
    edges: tuple[tuple[str, str, Mapping[str, int | float]], ...]
    consumption: Mapping[str, Consumption]
    node_limits: Mapping[str, Mapping[str, int | float]] = field(default_factory=dict)
    history: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        nodes = tuple(self.nodes)
        for name in nodes:
            if not isinstance(name, str) or not name:
                raise ValueError(f"graph node names must be non-empty strings, got {name!r}")
            if name == GRAPH_ROOT:
                raise ValueError('"root" is implicit and must not be listed in nodes')
        if len(set(nodes)) != len(nodes):
            dup = sorted({n for n in nodes if nodes.count(n) > 1})
            raise ValueError(f"duplicate graph nodes: {dup}")
        known = {GRAPH_ROOT, *nodes}

        edges: list[tuple[str, str, Mapping[str, int | float]]] = []
        for i, edge in enumerate(self.edges):
            if not isinstance(edge, (tuple, list)) or len(edge) != 3:
                raise ValueError(f"edge {i} must be (source, target, allocation), got {edge!r}")
            source, target, allocation = edge
            for end in (source, target):
                if end not in known:
                    raise ValueError(f"edge {i}: endpoint {end!r} is not root or a declared node")
            copied = _check_allocation(allocation, f"edge {source}->{target}")
            edges.append((source, target, MappingProxyType(copied)))
        edges.sort(key=_edge_sort_key)

        if not isinstance(self.consumption, Mapping):
            raise ValueError("graph consumption must be a mapping of node -> Consumption")
        for name, cons in self.consumption.items():
            if name not in known:
                raise ValueError(f"graph consumption names unknown node {name!r}")
            if not isinstance(cons, Consumption):
                raise ValueError(f"graph consumption for {name!r} must be a Consumption")

        if not isinstance(self.node_limits, Mapping):
            raise ValueError("node_limits must be a mapping of node -> limits")
        limits: dict[str, Mapping[str, int | float]] = {}
        for name, values in self.node_limits.items():
            if name not in known:
                raise ValueError(f"node_limits names unknown node {name!r}")
            limits[name] = MappingProxyType(_check_allocation(values, f"node_limits[{name!r}]"))

        history = tuple(self.history)
        for event in history:
            if not isinstance(event, str) or not event:
                raise ValueError(f"history events must be non-empty strings, got {event!r}")

        _set(self, "nodes", tuple(sorted(nodes)))
        _set(self, "edges", tuple(edges))
        _set(self, "consumption", MappingProxyType(dict(self.consumption)))
        _set(self, "node_limits", MappingProxyType(limits))
        _set(self, "history", history)

    @property
    def all_nodes(self) -> tuple[str, ...]:
        """``"root"`` followed by the declared nodes."""
        return (GRAPH_ROOT, *self.nodes)


class RecordKey(NamedTuple):
    comparison: str
    arm: str
    task_id: str
    repeat: str
    attempt: int


@dataclass(frozen=True, kw_only=True)
class RunRecord:
    run_id: str
    comparison: str
    arm: str
    task_id: str
    repeat: str
    attempt: int = 1
    grant: Grant  # APPLIED
    standard_grant: Grant | None = None
    consumption: Consumption
    score: float | None
    stops: tuple[Stop, ...] = ()
    stop_status: StopStatus
    provenance: Mapping[str, str] = field(default_factory=dict)
    graph: GraphSpec | None = None  # None = single node (consumption is the root's)
    source: str

    def __post_init__(self) -> None:
        if self.graph is not None and not isinstance(self.graph, GraphSpec):
            raise ValueError(f"graph must be a GraphSpec or None, got {type(self.graph).__name__}")
        if not isinstance(self.repeat, str):
            raise ValueError(f"repeat must be a str, got {self.repeat!r}")
        for name in ("run_id", "comparison", "arm", "task_id", "source"):
            _check_str(getattr(self, name), name)
        if not isinstance(self.provenance, Mapping):
            raise ValueError("provenance must be a mapping of str to str")
        for key, value in self.provenance.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValueError(
                    "provenance must map str to str, got a "
                    f"{type(key).__name__} -> {type(value).__name__} entry"
                )
        if not _is_int(self.attempt) or self.attempt < 1:
            raise ValueError(f"attempt must be an int >= 1, got {self.attempt!r}")
        if self.score is not None:
            _check_float(self.score, "score")
        _set(self, "stop_status", StopStatus(self.stop_status))
        stops = tuple(self.stops)
        if self.stop_status is StopStatus.NOT_REPORTED and stops:
            raise ValueError("stops must be empty when stop_status is NOT_REPORTED")
        _set(self, "stops", stops)
        _set(self, "provenance", _freeze(self.provenance))

    @property
    def key(self) -> RecordKey:
        return RecordKey(self.comparison, self.arm, self.task_id, self.repeat, self.attempt)


@dataclass(frozen=True, kw_only=True)
class IngestionIssue:
    source: str
    message: str
    key: RecordKey | None = None  # None = unattributable
    dimensions: frozenset[str] = frozenset()  # empty with a key = every dimension
    node: str | None = None  # None = every node; else only that node's checks

    def __post_init__(self) -> None:
        _check_str(self.source, "issue source")
        _check_str(self.message, "issue message")
        _check_str(self.node, "issue node", optional=True)
        dims: Iterable[str] = self.dimensions
        frozen = frozenset(dims)
        for dim in frozen:
            if not isinstance(dim, str) or not is_dimension(dim):
                raise ValueError(f"issue dimension {dim!r} is not a dimension name")
        _set(self, "dimensions", frozen)


@dataclass(frozen=True, kw_only=True)
class IngestionResult:
    records: tuple[RunRecord, ...]
    issues: tuple[IngestionIssue, ...]
    source_counts: Mapping[str, int]
    adapters: Mapping[str, str]  # adapter name -> version
    recommended_time_tolerance_s: float = 0.0
    notes: tuple[str, ...] = ()  # informational; never affects verdicts or coverage

    def __post_init__(self) -> None:
        _set(
            self,
            "recommended_time_tolerance_s",
            _binary64_value(self.recommended_time_tolerance_s, "recommended_time_tolerance_s"),
        )
        for name, n in self.source_counts.items():
            _check_count(n, f"source_counts[{name!r}]")
        _set(self, "records", tuple(self.records))
        _set(self, "issues", tuple(self.issues))
        _set(self, "notes", tuple(self.notes))
        _set(self, "source_counts", _freeze(self.source_counts))
        _set(self, "adapters", _freeze(self.adapters))

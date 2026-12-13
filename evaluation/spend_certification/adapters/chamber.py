"""Causal-chamber adapter for spend certification: fan-in sweep cells as multi-node records.

Turns a frame of fan-in sweep cells (one row per cell: ``agent_name``, ``budget_k``,
``seed``, ``model_id``, ``scout_a_tokens``, ``scout_b_tokens``, ``aggregator_tokens``)
into ``RunRecord``s that carry a ``GraphSpec``, the delegation DAG the cell ran on
(``scout_a`` and ``scout_b`` fund ``aggregator``). The graph is rebuilt by
``recertify._graph``, so the grants are the harness's own ``build_fan_in_graph``
output, not a restatement of it.

Three entry points:

* ``load`` certifies a cell against the grant it ACTUALLY ran on. ``c95_negotiate`` is
  required: it is the negotiate constant the cells ran under. WT ``team`` ran on 4138
  (LT's figure) although ``_C95_NEGOTIATE_BY_CHAMBER["wt"]`` is 6102 today, and
  defaulting would certify against a grant that never existed. It and
  ``calibration_source`` go into ``Derivation.inputs``.
* ``corrected`` replays the same recorded spend against a corrected constant. It first
  runs ``recertify._no_clipping`` against the ORIGINAL constant (clipping is judged
  against the grant that generated the observations), and marks the derivation
  ``corrected``. Its records are never merged with ``load``'s.
* ``legacy`` reproduces the historical ``recertify.replay_conservation`` verdict per
  row, labelled legacy: it reconstructs per-scout tool use as the ``ceil(k/2)`` /
  ``floor(k/2)`` split, which the archive does not record. The revised methodology
  does not charge that reconstruction, so per-tool checks are UNVERIFIABLE.

Root-local consumption: every LLM call of a fan-in cell is booked to a scout or to the
aggregator (``agents.fan_in_agents`` wraps each in ``as_node(scout)`` and
``as_node("aggregator")``; ``agents.team_agents`` does the same for its negotiate, revise,
select and reconcile calls), and ``orchestrator._ladder_nodes`` registers monitors for
the scouts and the aggregator only. The root therefore makes no LLM call: root-local ``tokens`` is
recorded as 0 and the run total is the sum of the three nodes.

Tested range: chambers ``lt`` and ``wt``; the two-scout fan-in arms ``get_spec`` knows
(``recertify._graph`` rebuilds exactly two scouts, and the archive records exactly
``scout_a``/``scout_b`` tokens). A chamber outside ``TESTED_CHAMBERS`` is an
``IngestionError`` unless ``allow_untested=True``, which adds a note; but it cannot yield
records for a chamber ``recertify`` has no calibration for (that is an ``IngestionError``
too). An arm that is unknown, not a fan-in arm, or not two-scout is always an error.

Network: ``load``, ``corrected`` and ``legacy`` import ``recertify`` inside the function.
That import chain (``recertify`` -> ``orchestrator`` -> ``integrations.causalchamber`` ->
the ``causalchamber`` SDK) contacts the network. This is pre-existing chamber-pipeline
behaviour, accepted in v1 (isolating the calibration constants from ``orchestrator`` is
a follow-up). Importing THIS module is offline; calling these functions is not.

Security: this module reads only the named numeric and identity columns. It never copies
any other column (chosen experiments, hashed keys, provider names) into a record.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd

from agent_contracts.certification import (
    Bound,
    Consumption,
    Coverage,
    Derivation,
    Grant,
    GraphSpec,
    IngestionError,
    IngestionResult,
    Limit,
    RecordKey,
    RunRecord,
    StopStatus,
    as_count,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

CHAMBER_ADAPTER = ("chamber", "1")
TESTED_CHAMBERS: frozenset[str] = frozenset({"lt", "wt"})
REQUIRED_COLUMNS = (
    "agent_name",
    "budget_k",
    "seed",
    "model_id",
    "scout_a_tokens",
    "scout_b_tokens",
    "aggregator_tokens",
)
_NODE_COLUMNS = (
    ("scout_a", "scout_a_tokens"),
    ("scout_b", "scout_b_tokens"),
    ("aggregator", "aggregator_tokens"),
)
_ROOT = "root"
_ROOT_LOCAL = (
    "no root LLM call: every fan-in LLM call runs under as_node(scout|aggregator) "
    "(agents.fan_in_agents; agents.team_agents negotiate/revise/select/reconcile) and "
    "orchestrator._ladder_nodes registers monitors for scouts and aggregator only; "
    "root-local tokens = 0"
)
_FORMULA = (
    "recertify._graph -> build_fan_in_graph: root tokens = in_flow(root).tokens "
    "(n * max scout allocation); root tool_invocations unbounded; root per-tool "
    "intervene = k, observe = 0; edges as allocated; per-node tokens recorded exactly, "
    "per-node tool use not recorded"
)
_CORRECTED_FORMULA = "corrected: " + _FORMULA
_SCALAR_EDGE_DIMS = ("tokens", "tool_invocations")


def _recertify() -> Any:
    """The legacy module, imported lazily: its import chain contacts the network."""
    from evaluation.chamber_pipeline import recertify

    return recertify


def _check_arm(arm: str) -> None:
    from evaluation.chamber_pipeline.orchestrator import get_spec

    try:
        roles = get_spec(arm).scout_roles
    except KeyError as exc:
        raise IngestionError(f"unknown arm {arm!r}: not in the orchestrator registry") from exc
    if roles is None:
        raise IngestionError(f"arm {arm!r} is not a fan-in arm (no scouts): nothing to rebuild")
    if len(roles) != 2:
        raise IngestionError(
            f"arm {arm!r} has {len(roles)} scout roles; allow_untested does not apply: "
            "recertify rebuilds exactly two scouts and the archive records only the "
            "scout_a and scout_b token columns"
        )


def _cell(value: object, *, field: str) -> int | None:
    """A frame cell as a count: NaN/None -> None, numpy scalars unwrapped."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    if hasattr(value, "item"):
        value = value.item()
    return as_count(value, field=field)


def _required_cell(value: object, *, field: str, where: str) -> int:
    n = _cell(value, field=field)
    if n is None:
        raise IngestionError(f"{where}: no {field}")
    return n


def _check_frame(frame: pd.DataFrame, chamber: str, *, allow_untested: bool) -> list[str]:
    """Fatal checks on columns, chamber and arms; returns notes for what was allowed."""
    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        raise IngestionError(
            f"frame is missing columns {missing}; required columns are {list(REQUIRED_COLUMNS)}"
        )
    notes: list[str] = []
    if chamber not in TESTED_CHAMBERS:
        if not allow_untested:
            raise IngestionError(
                f"chamber {chamber!r} is outside the tested population "
                f"{sorted(TESTED_CHAMBERS)}; pass allow_untested=True"
            )
        notes.append(f"chamber {chamber} is outside the tested population (allowed)")
    for arm in sorted({str(a) for a in frame["agent_name"]}):
        _check_arm(arm)
    return notes


def _require_recorded_tokens(frame: pd.DataFrame) -> None:
    """Fatal where a token cell is NaN: replay needs the value, load() alone tolerates it."""
    for idx, row in frame.iterrows():
        for _node, column in _NODE_COLUMNS:
            if _cell(row[column], field=column) is None:
                raise IngestionError(
                    f"row {idx}: {column} is not recorded; this entry point needs every "
                    "node's tokens (only load() treats a missing component as not recorded)"
                )


def _grant(graph: Any, budget_k: int, inputs: Mapping[str, object], formula: str) -> Grant:
    root_tokens = as_count(graph.in_flow(graph.ROOT).tokens, field="root tokens")
    if root_tokens is None:
        raise IngestionError("the rebuilt graph has no root token grant")
    return Grant(
        limits={
            "tokens": Limit(bound=Bound.FINITE, value=root_tokens),
            "cost_usd": Limit(bound=Bound.NOT_APPLICABLE),
            "tool_invocations": Limit(bound=Bound.UNBOUNDED),
            "iterations": Limit(bound=Bound.NOT_APPLICABLE),
            "time_s": Limit(bound=Bound.NOT_APPLICABLE),
            "tool:intervene": Limit(bound=Bound.FINITE, value=budget_k),
            "tool:observe": Limit(bound=Bound.FINITE, value=0),
        },
        derivation=Derivation(adapter=CHAMBER_ADAPTER[0], formula=formula, inputs=dict(inputs)),
    )


def _edges(graph: Any) -> tuple[tuple[str, str, dict[str, int]], ...]:
    out: list[tuple[str, str, dict[str, int]]] = []
    for edge in graph.edges():
        alloc: dict[str, int] = {}
        for dim in _SCALAR_EDGE_DIMS:
            value = as_count(getattr(edge.amount, dim), field=f"edge {dim}")
            if value is not None:
                alloc[dim] = value
        for name, value in edge.amount.per_tool.items():
            count = as_count(value, field=f"edge tool:{name}")
            if count is not None:
                alloc[f"tool:{name}"] = count
        out.append((edge.source, edge.target, alloc))
    return tuple(out)


def _build(
    frame: pd.DataFrame,
    *,
    chamber: str,
    c95_negotiate: int,
    inputs_extra: Mapping[str, object],
    formula: str,
    notes: list[str],
) -> IngestionResult:
    rec = _recertify()
    seen: dict[RecordKey, str] = {}
    records: list[RunRecord] = []
    for idx, row in frame.iterrows():
        where = f"chamber:{chamber}:row {idx}"
        arm = str(row["agent_name"])
        budget_k = _required_cell(row["budget_k"], field="budget_k", where=where)
        seed = _required_cell(row["seed"], field="seed", where=where)
        model_id = row["model_id"]
        if not isinstance(model_id, str) or not model_id:
            raise IngestionError(f"{where}: model_id is not a non-empty string")
        try:
            graph = rec._graph(chamber, budget_k, arm, c95_negotiate)
        except (KeyError, ValueError) as exc:
            raise IngestionError(
                f"{where}: cannot rebuild the fan-in graph for chamber {chamber!r}, "
                f"arm {arm!r}, k={budget_k} ({type(exc).__name__})"
            ) from exc

        tokens = {node: _cell(row[column], field=column) for node, column in _NODE_COLUMNS}
        total = None if any(v is None for v in tokens.values()) else sum(tokens.values())  # type: ignore[arg-type]
        spec = GraphSpec(
            nodes=tuple(node for node, _ in _NODE_COLUMNS),
            edges=_edges(graph),
            consumption={
                _ROOT: Consumption(tokens=0),
                **{
                    node: Consumption(tokens=tokens[node], per_tool_coverage=Coverage.ABSENT)
                    for node, _ in _NODE_COLUMNS
                },
            },
        )
        inputs: dict[str, object] = {
            "chamber": chamber,
            "arm": arm,
            "budget_k": budget_k,
            "c95_negotiate": c95_negotiate,
            "root_local": _ROOT_LOCAL,
            **inputs_extra,
        }
        record = RunRecord(
            run_id=f"chamber/{chamber}/{model_id}/{arm}/k{budget_k}/{seed}/1",
            comparison=f"chamber/{chamber}/{model_id}",
            arm=arm,
            task_id=f"k{budget_k}",
            repeat=str(seed),
            attempt=1,
            grant=_grant(graph, budget_k, inputs, formula),
            consumption=Consumption(tokens=total),
            score=None,
            stop_status=StopStatus.NOT_REPORTED,
            graph=spec,
            source=where,
        )
        if record.key in seen:
            raise IngestionError(
                f"{where}: duplicate record key {tuple(record.key)} (first seen at {seen[record.key]})"
            )
        seen[record.key] = where
        records.append(record)

    notes.append(
        "per-node tool use is not recorded in the archive: per-tool checks are unverifiable; "
        "token checks are exact per node"
    )
    return IngestionResult(
        records=tuple(records),
        issues=(),
        source_counts={"rows": len(frame), "records": len(records)},
        adapters={CHAMBER_ADAPTER[0]: CHAMBER_ADAPTER[1]},
        notes=tuple(notes),
    )


def load(
    frame: pd.DataFrame,
    *,
    chamber: str,
    c95_negotiate: int,
    calibration_source: str,
    allow_untested: bool = False,
) -> IngestionResult:
    """Certify cells against the grant they ran on (``c95_negotiate`` is required)."""
    notes = _check_frame(frame, chamber, allow_untested=allow_untested)
    return _build(
        frame,
        chamber=chamber,
        c95_negotiate=c95_negotiate,
        inputs_extra={"calibration_source": calibration_source},
        formula=_FORMULA,
        notes=notes,
    )


def corrected(
    frame: pd.DataFrame,
    *,
    chamber: str,
    original_c95_negotiate: int,
    corrected_c95_negotiate: int,
) -> IngestionResult:
    """Replay recorded spend against a corrected constant (never merged with ``load``)."""
    notes = _check_frame(frame, chamber, allow_untested=False)
    _require_recorded_tokens(frame)
    _recertify()._no_clipping(frame, chamber=chamber, c95_negotiate=original_c95_negotiate)
    notes.append(
        f"corrected grant: negotiate constant {original_c95_negotiate} -> "
        f"{corrected_c95_negotiate}; clipping was checked against the original grant"
    )
    return _build(
        frame,
        chamber=chamber,
        c95_negotiate=corrected_c95_negotiate,
        inputs_extra={
            "mode": "corrected",
            "original_c95_negotiate": original_c95_negotiate,
            "corrected_c95_negotiate": corrected_c95_negotiate,
        },
        formula=_CORRECTED_FORMULA,
        notes=notes,
    )


def legacy(frame: pd.DataFrame, *, chamber: str, c95_negotiate: int) -> pd.Series:
    """LEGACY: ``recertify.replay_conservation`` per row (ceil/floor tool reconstruction).

    True where the historical replay certified the cell. Indexed like ``frame``.
    """
    _check_frame(frame, chamber, allow_untested=False)
    _require_recorded_tokens(frame)
    rec = _recertify()
    verdicts = [
        bool(
            rec.replay_conservation(
                chamber=chamber,
                budget_k=_required_cell(row["budget_k"], field="budget_k", where=f"row {idx}"),
                arm=str(row["agent_name"]),
                scout_a_tokens=row["scout_a_tokens"],
                scout_b_tokens=row["scout_b_tokens"],
                aggregator_tokens=row["aggregator_tokens"],
                c95_negotiate=c95_negotiate,
            )
        )
        for idx, row in frame.iterrows()
    ]
    return pd.Series(verdicts, index=frame.index, name="conservation_legacy", dtype=bool)

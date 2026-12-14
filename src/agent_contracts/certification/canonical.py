"""Canonical, order-independent form of records and their SHA-256 digest.

Floats are rendered with ``repr`` (a string, so ``1`` and ``1.0`` differ),
mappings are key-sorted, sets are sorted, tuples become lists, enums become
their value and dataclasses (and named tuples such as ``RecordKey``) become a
key-sorted mapping of their fields (a field whose metadata sets
``OMIT_IF_DEFAULT`` is left out while it holds its default, so adding such a
field changes no existing form). A mapping with any non-string key (a
``(node, dimension)`` check, an arm pair) becomes a list of
``{"key": [...], "value": ...}`` entries sorted by the key's canonical JSON,
which :func:`decode_keyed` turns back into a dict with tuple keys. A
``Fraction`` becomes ``"n/d"``. An unknown type raises ``TypeError`` rather
than being dropped from the digest.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Iterable, Mapping
from enum import Enum
from fractions import Fraction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agent_contracts.certification.model import IngestionIssue, RunRecord


OMIT_IF_DEFAULT = "omit_if_default"


def _dumps(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def canonical(value: object) -> object:
    """A JSON-ready, order-independent form of ``value``."""
    if isinstance(value, Enum):
        return canonical(value.value)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: canonical(getattr(value, f.name))
            for f in dataclasses.fields(value)
            if not (f.metadata.get(OMIT_IF_DEFAULT) and getattr(value, f.name) == f.default)
        }
    if isinstance(value, tuple) and hasattr(value, "_fields"):
        return {name: canonical(getattr(value, name)) for name in value._fields}
    if isinstance(value, Mapping):
        if not all(isinstance(k, str) for k in value):
            entries = [{"key": canonical(k), "value": canonical(v)} for k, v in value.items()]
            forms = [_dumps(e["key"]) for e in entries]
            if len(set(forms)) != len(forms):
                raise TypeError("two mapping keys have the same canonical form")
            return sorted(entries, key=lambda e: _dumps(e["key"]))
        return dict(sorted((k, canonical(v)) for k, v in value.items()))
    if isinstance(value, (set, frozenset)):
        return sorted((canonical(v) for v in value), key=_dumps)
    if isinstance(value, (list, tuple)):
        return [canonical(v) for v in value]
    raise TypeError(f"cannot canonicalise a value of type {type(value).__name__}")


def _records_payload(records: Iterable[RunRecord]) -> str:
    forms = sorted((r.key, _dumps(canonical(r))) for r in records)
    return "[" + ",".join(f for _, f in forms) + "]"


def records_digest(records: Iterable[RunRecord]) -> str:
    """SHA-256 hex digest of the canonicalised records, sorted by key (records only)."""
    return hashlib.sha256(_records_payload(records).encode("utf-8")).hexdigest()


def inputs_digest(records: Iterable[RunRecord], issues: Iterable[IngestionIssue]) -> str:
    """SHA-256 hex digest of the whole certification input: records AND issues.

    The canonical records sorted by key, plus every issue (attributed and
    unattributable) in canonical form, sorted. An issue changes verdicts, so an
    input identity that ignored issues would let two different inputs share it.
    ``certify_runs`` computes ``CertificationReport.digest`` with it, over every
    issue it used: the inputs plus the graph issues derived from the records,
    exactly as the JSON report carries them, so a rebuilt report agrees.
    :func:`records_digest` keeps its records-only meaning.
    """
    issue_forms = sorted(_dumps(canonical(i)) for i in issues)
    payload = (
        '{"issues":[' + ",".join(issue_forms) + '],"records":' + _records_payload(records) + "}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _hashable(value: object) -> object:
    if isinstance(value, list):
        return tuple(_hashable(v) for v in value)
    return value


def decode_keyed(value: object) -> object:
    """Invert the keyed-entry form of :func:`canonical`, recursively.

    A list whose every item is exactly ``{"key": k, "value": v}`` becomes a dict
    with ``k`` (a list becomes a tuple) as its key. Everything else is returned
    with its children decoded.
    """
    if isinstance(value, list):
        if value and all(isinstance(e, dict) and set(e) == {"key", "value"} for e in value):
            return {_hashable(decode_keyed(e["key"])): decode_keyed(e["value"]) for e in value}
        return [decode_keyed(v) for v in value]
    if isinstance(value, dict):
        return {k: decode_keyed(v) for k, v in value.items()}
    return value

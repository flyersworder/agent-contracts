"""Canonical, order-independent form of records and their SHA-256 digest.

Floats are rendered with ``repr`` (a string, so ``1`` and ``1.0`` differ),
mappings are key-sorted, sets are sorted, tuples become lists, enums become
their value and dataclasses (and named tuples such as ``RecordKey``) become a
key-sorted mapping of their fields. A mapping with any non-string key (a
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
    from agent_contracts.certification.model import RunRecord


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
        return {f.name: canonical(getattr(value, f.name)) for f in dataclasses.fields(value)}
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


def records_digest(records: Iterable[RunRecord]) -> str:
    """SHA-256 hex digest of the canonicalised records, sorted by key."""
    forms = sorted((r.key, _dumps(canonical(r))) for r in records)
    payload = "[" + ",".join(f for _, f in forms) + "]"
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

"""Controlled vocabularies for the free-text metadata the adapters copy.

A source field the adapter copies (an exception type, a version, a provider
tag) can carry anything, including a pasted credential, and would reach record
reprs, JSONL, JSON and Markdown. A format check cannot tell a credential from a
value of the right shape, so each such field is checked against a controlled
vocabulary instead: an allowlist, or a format tight enough to admit no free
text (a version number, a git SHA). A value outside it is recorded as
``unlisted:`` plus the first 12 hex digits of its SHA-256 and counted for one
note per field. The hash keeps distinct values distinct, so provenance
grouping (C6) still separates them, without reproducing the value anywhere.

Identity fields (task ids, arms, run ids, models) are not checked here: they
are copied verbatim because identity must round-trip.
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import re
    from collections.abc import Collection

UNLISTED = "unlisted:"


def unlisted(value: str) -> str:
    """The recorded stand-in for a value outside its vocabulary."""
    return UNLISTED + hashlib.sha256(value.encode()).hexdigest()[:12]


class FieldCheck:
    """Map values onto their vocabularies; count the unlisted ones per field name."""

    def __init__(self) -> None:
        self.unlisted: Counter[str] = Counter()
        self._distinct: defaultdict[str, set[str]] = defaultdict(set)

    def listed(self, value: str, allowed: Collection[str], name: str) -> str:
        """``value`` if it is in ``allowed``, else its unlisted stand-in."""
        return value if value in allowed else self._unlisted(value, name)

    def matching(self, value: str, pattern: re.Pattern[str], name: str) -> str:
        """``value`` if ``pattern`` matches all of it, else its unlisted stand-in."""
        return value if pattern.fullmatch(value) else self._unlisted(value, name)

    def _unlisted(self, value: str, name: str) -> str:
        stand_in = unlisted(value)
        self.unlisted[name] += 1
        self._distinct[name].add(stand_in)
        return stand_in

    def notes(self, what: str) -> list[str]:
        return [
            f"{n} {what}(s) carry an unlisted {name} ({len(self._distinct[name])} distinct "
            f"value(s)): recorded as {UNLISTED}<first 12 hex digits of its SHA-256>; "
            "the value is not reproduced"
            for name, n in sorted(self.unlisted.items())
        ]

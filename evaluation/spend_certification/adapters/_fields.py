"""Validation of free-text metadata the adapters copy from a source.

A source field the adapter copies verbatim (an exception type, a version, a
provider tag) can carry anything, including a pasted credential, and would
reach record reprs, JSONL, JSON and Markdown. Each such field is matched
against a pattern for what it is; a mismatch is replaced by ``UNRECOGNISED``
and counted for one note. The rejected value is never echoed anywhere.
"""

from __future__ import annotations

import re
from collections import Counter

UNRECOGNISED = "<unrecognised>"

EXCEPTION_TYPE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]{0,127}")
VERSION = re.compile(r"[0-9A-Za-z.+_-]{1,64}")
PROVIDER_TAG = re.compile(r"[A-Za-z0-9._/-]{1,64}")


class FieldCheck:
    """Validate fields and count the replacements, per field name, for one note each."""

    def __init__(self) -> None:
        self.rejected: Counter[str] = Counter()

    def __call__(self, value: str, pattern: re.Pattern[str], name: str) -> str:
        if pattern.fullmatch(value):
            return value
        self.rejected[name] += 1
        return UNRECOGNISED

    def notes(self, what: str) -> list[str]:
        return [
            f"{n} {what}(s) carry a {name} that does not match its expected format; "
            f"recorded as {UNRECOGNISED} (the value is not reproduced)"
            for name, n in sorted(self.rejected.items())
        ]

"""Group test failures by a normalized "signature".

Flaky tests often fail with messages that differ only in volatile details
such as memory addresses, timestamps, temporary paths or random IDs.
Normalizing those details lets us cluster failures that share a root cause
and report e.g. "3 tests failed with the same connection timeout".
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Iterable, List, Pattern, Sequence, Tuple

__all__ = [
    "FailureGroup",
    "normalize_failure_message",
    "compute_signature",
    "group_failures",
]

SIGNATURE_LENGTH = 12

# Order matters: specific patterns must run before the generic number rule,
# otherwise digits inside UUIDs/timestamps would be rewritten first.
_NORMALIZERS: Tuple[Tuple[Pattern[str], str], ...] = (
    (
        re.compile(
            r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
            re.IGNORECASE,
        ),
        "<UUID>",
    ),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<ADDR>"),
    (
        re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"),
        "<TIMESTAMP>",
    ),
    # Strip directory prefixes but keep the file name, which is meaningful.
    (re.compile(r"(?:[A-Za-z]:)?[\\/](?:[\w.-]+[\\/])+"), ""),
    (re.compile(r"\bline \d+\b"), "line <N>"),
    (re.compile(r"(?<![\w<])\d+(?:\.\d+)?(?![\w>])"), "<NUM>"),
    (re.compile(r"\s+"), " "),
)


@dataclass
class FailureGroup:
    """A cluster of failures sharing the same normalized message."""

    signature: str
    normalized_message: str
    test_ids: List[str] = field(default_factory=list)
    occurrences: int = 0

    @property
    def distinct_tests(self) -> int:
        return len(self.test_ids)

    def add(self, test_id: str) -> None:
        self.occurrences += 1
        if test_id not in self.test_ids:
            self.test_ids.append(test_id)


def _first_meaningful_line(message: str) -> str:
    for line in message.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def normalize_failure_message(message: str | None, *, first_line_only: bool = True) -> str:
    """Return ``message`` with volatile details replaced by placeholders."""
    if not message:
        return ""
    text = _first_meaningful_line(message) if first_line_only else message
    for pattern, replacement in _NORMALIZERS:
        text = pattern.sub(replacement, text)
    return text.strip()


def compute_signature(message: str | None, *, first_line_only: bool = True) -> str:
    """Return a short, stable hash identifying the normalized message."""
    normalized = normalize_failure_message(message, first_line_only=first_line_only)
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
    return digest[:SIGNATURE_LENGTH]


def group_failures(
    failures: Iterable[Tuple[str, str | None]],
    *,
    first_line_only: bool = True,
) -> List[FailureGroup]:
    """Cluster ``(test_id, message)`` pairs by failure signature.

    Groups are ordered by occurrence count (descending), then by number of
    distinct tests, then by signature so the output is deterministic.
    """
    groups: dict[str, FailureGroup] = {}
    for test_id, message in failures:
        normalized = normalize_failure_message(message, first_line_only=first_line_only)
        signature = hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:SIGNATURE_LENGTH]
        group = groups.get(signature)
        if group is None:
            group = groups[signature] = FailureGroup(signature, normalized)
        group.add(test_id)

    return sorted(
        groups.values(),
        key=lambda g: (-g.occurrences, -g.distinct_tests, g.signature),
    )


def format_groups(groups: Sequence[FailureGroup], limit: int = 10) -> str:
    """Render groups as a compact plain-text block for reports."""
    if not groups:
        return "No failure signatures recorded."
    lines = []
    for group in groups[:limit]:
        lines.append(
            f"[{group.signature}] x{group.occurrences} "
            f"({group.distinct_tests} test(s)): {group.normalized_message or '<empty>'}"
        )
    remaining = len(groups) - limit
    if remaining > 0:
        lines.append(f"... and {remaining} more signature(s)")
    return "\n".join(lines)

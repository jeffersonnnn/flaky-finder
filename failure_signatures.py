"""Group test failures by a normalized "signature".

Flaky tests often fail with messages that differ only in volatile details
such as memory addresses, temporary paths, UUIDs or timings. Normalizing
those details lets us cluster failures that most likely share a root cause,
which makes the report far easier to act on.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Pattern, Tuple

__all__ = [
    "DEFAULT_SIGNATURE_LENGTH",
    "EMPTY_MESSAGE_PLACEHOLDER",
    "FailureGroup",
    "group_failures",
    "normalize_message",
    "signature_for",
]

DEFAULT_SIGNATURE_LENGTH = 12
EMPTY_MESSAGE_PLACEHOLDER = "<no message>"
_MAX_SIGNATURE_LENGTH = 40  # length of a SHA-1 hex digest

# Order matters: specific patterns must run before the generic number rule,
# otherwise digits inside addresses or UUIDs would be replaced first.
_NORMALIZERS: Tuple[Tuple[Pattern[str], str], ...] = (
    (re.compile(r"0x[0-9a-fA-F]+"), "<addr>"),
    (
        re.compile(
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
        ),
        "<uuid>",
    ),
    (re.compile(r"(?:/private)?(?:/tmp|/var/folders)/[^\s'\"]*"), "<tmp>"),
    (re.compile(r"\d+(?:\.\d+)?"), "<n>"),
    (re.compile(r"\s+"), " "),
)


def normalize_message(message: Optional[str]) -> str:
    """Return ``message`` with volatile details replaced by placeholders.

    Empty or missing messages map to :data:`EMPTY_MESSAGE_PLACEHOLDER` so
    that they still form a stable, recognisable group.
    """
    if message is None or not message.strip():
        return EMPTY_MESSAGE_PLACEHOLDER

    normalized = message
    for pattern, replacement in _NORMALIZERS:
        normalized = pattern.sub(replacement, normalized)
    return normalized.strip()


def signature_for(
    message: Optional[str], length: int = DEFAULT_SIGNATURE_LENGTH
) -> str:
    """Return a short, stable hex signature for a failure message."""
    if not 1 <= length <= _MAX_SIGNATURE_LENGTH:
        raise ValueError(
            f"signature length must be between 1 and {_MAX_SIGNATURE_LENGTH}, "
            f"got {length}"
        )
    digest = hashlib.sha1(normalize_message(message).encode("utf-8"))
    return digest.hexdigest()[:length]


@dataclass
class FailureGroup:
    """A cluster of failures sharing the same normalized signature."""

    signature: str
    sample_message: str
    test_ids: List[str] = field(default_factory=list)
    occurrences: int = 0

    @property
    def unique_tests(self) -> int:
        """Number of distinct tests that produced this failure."""
        return len(self.test_ids)


def group_failures(
    failures: Iterable[Tuple[str, Optional[str]]],
    length: int = DEFAULT_SIGNATURE_LENGTH,
) -> List[FailureGroup]:
    """Cluster ``(test_id, message)`` pairs by failure signature.

    Groups are returned most frequent first; ties are broken by signature so
    the output is deterministic across runs. Test ids within each group are
    de-duplicated and sorted.
    """
    groups: dict[str, FailureGroup] = {}
    for test_id, message in failures:
        signature = signature_for(message, length)
        group = groups.get(signature)
        if group is None:
            group = FailureGroup(
                signature=signature,
                sample_message=normalize_message(message),
            )
            groups[signature] = group
        group.occurrences += 1
        if test_id not in group.test_ids:
            group.test_ids.append(test_id)

    for group in groups.values():
        group.test_ids.sort()

    return sorted(groups.values(), key=lambda g: (-g.occurrences, g.signature))

"""Group test failures by a normalized message signature.

Flaky tests often fail with messages that differ only in incidental
details: memory addresses, temporary directory names, timestamps or
counters. Normalizing those details lets us cluster failures from
different runs into distinct *failure modes*. A test with several
modes usually has more than one source of nondeterminism.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

NO_MESSAGE = "<no message>"
MAX_NORMALIZED_LENGTH = 500
SIGNATURE_LENGTH = 10

# Order matters: specific patterns must run before the generic number mask.
_SUBSTITUTIONS: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"(?:/tmp|/private/var/folders|/var/folders)/\S+"), "<tmp>"),
    (
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}"
            r"-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
        "<uuid>",
    ),
    (
        re.compile(
            r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?"
            r"(?:Z|[+-]\d{2}:?\d{2})?"
        ),
        "<ts>",
    ),
    (re.compile(r"0x[0-9a-fA-F]+"), "0x<addr>"),
    (re.compile(r"\b\d+(?:\.\d+)?\b"), "<n>"),
    (re.compile(r"\s+"), " "),
)


def normalize_message(message: Optional[str]) -> str:
    """Return ``message`` with volatile details masked out."""
    if message is None or not message.strip():
        return NO_MESSAGE
    normalized = message
    for pattern, replacement in _SUBSTITUTIONS:
        normalized = pattern.sub(replacement, normalized)
    normalized = normalized.strip()
    if len(normalized) > MAX_NORMALIZED_LENGTH:
        normalized = normalized[:MAX_NORMALIZED_LENGTH]
    return normalized


def signature_for(message: Optional[str]) -> str:
    """Return a short, stable hash identifying the failure mode."""
    normalized = normalize_message(message)
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
    return digest[:SIGNATURE_LENGTH]


@dataclass
class FailureSignature:
    """A cluster of failures that share the same normalized message."""

    signature: str
    normalized: str
    example: str
    runs: List[int] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.runs)

    def to_dict(self) -> Dict[str, object]:
        return {
            "signature": self.signature,
            "normalized": self.normalized,
            "example": self.example,
            "count": self.count,
            "runs": list(self.runs),
        }


def group_failures(
    failures: Iterable[Tuple[int, Optional[str]]],
) -> List[FailureSignature]:
    """Cluster ``(run_index, message)`` pairs by failure signature.

    Groups are ordered by descending frequency, ties broken by the run
    in which the failure mode was first observed.
    """
    groups: Dict[str, FailureSignature] = {}
    for run_index, message in failures:
        normalized = normalize_message(message)
        sig = signature_for(message)
        group = groups.get(sig)
        if group is None:
            example = message if message and message.strip() else NO_MESSAGE
            group = FailureSignature(
                signature=sig, normalized=normalized, example=example
            )
            groups[sig] = group
        group.runs.append(run_index)

    for group in groups.values():
        group.runs.sort()

    return sorted(groups.values(), key=lambda g: (-g.count, g.runs[0]))


def group_by_test(
    failures_by_test: Mapping[str, Iterable[Tuple[int, Optional[str]]]],
) -> Dict[str, List[FailureSignature]]:
    """Apply :func:`group_failures` to each test, skipping tests without failures."""
    result: Dict[str, List[FailureSignature]] = {}
    for test_id, failures in failures_by_test.items():
        groups = group_failures(failures)
        if groups:
            result[test_id] = groups
    return result


def is_multimodal(groups: List[FailureSignature]) -> bool:
    """True when a test failed in more than one distinct way."""
    return len(groups) > 1


def format_signatures(test_id: str, groups: List[FailureSignature]) -> str:
    """Render a plain-text block describing a test's failure modes."""
    total = sum(g.count for g in groups)
    header = f"{test_id}: {total} failure(s), {len(groups)} distinct mode(s)"
    if is_multimodal(groups):
        header += " [multimodal]"
    lines = [header]
    for group in groups:
        runs = ", ".join(str(r) for r in group.runs)
        lines.append(f"  [{group.signature}] x{group.count} (runs: {runs})")
        lines.append(f"      {group.normalized}")
    return "\n".join(lines)

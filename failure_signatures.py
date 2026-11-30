"""Group failure messages into stable signatures.

Flaky tests often fail with messages that differ only in incidental details
such as memory addresses, temporary paths, UUIDs or timings. Normalizing
those details lets flaky-finder cluster failures that likely share a root
cause, which makes the report far easier to scan.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from typing import Iterable, Optional, Tuple

__all__ = [
    "DEFAULT_MAX_LENGTH",
    "EMPTY_SIGNATURE",
    "normalize_message",
    "signature_for",
    "group_failures",
]

DEFAULT_MAX_LENGTH = 200
EMPTY_SIGNATURE = "no-message"

_ELLIPSIS = "..."
_SIGNATURE_LENGTH = 12

# Order matters: more specific patterns must run before generic ones.
_SUBSTITUTIONS: Tuple[Tuple["re.Pattern[str]", str], ...] = (
    (re.compile(r"0x[0-9a-fA-F]+"), "0x<addr>"),
    (
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
        "<uuid>",
    ),
    (re.compile(r"(?:/private)?(?:/tmp|/var/folders)/\S+"), "<tmp>"),
    (re.compile(r"[A-Za-z]:\\\S*?\\Temp\\\S+", re.IGNORECASE), "<tmp>"),
    (
        re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|s|sec|secs|seconds)\b"),
        "<duration>",
    ),
    (re.compile(r"\bline \d+\b"), "line <n>"),
)
_WHITESPACE = re.compile(r"\s+")


def normalize_message(
    message: Optional[str], max_length: int = DEFAULT_MAX_LENGTH
) -> str:
    """Return ``message`` with volatile details replaced by placeholders.

    Whitespace (including newlines) is collapsed to single spaces and the
    result is truncated to ``max_length`` characters, ending with an
    ellipsis when truncation occurs.
    """
    if max_length < len(_ELLIPSIS):
        raise ValueError(
            f"max_length must be at least {len(_ELLIPSIS)}, got {max_length}"
        )
    if not message:
        return ""

    text = message
    for pattern, replacement in _SUBSTITUTIONS:
        text = pattern.sub(replacement, text)
    text = _WHITESPACE.sub(" ", text).strip()

    if len(text) > max_length:
        cut = max_length - len(_ELLIPSIS)
        text = text[:cut].rstrip() + _ELLIPSIS
    return text


def signature_for(message: Optional[str]) -> str:
    """Return a short, stable identifier for a failure message.

    Messages that normalize to the same text share a signature. Empty or
    missing messages map to :data:`EMPTY_SIGNATURE`.
    """
    normalized = normalize_message(message)
    if not normalized:
        return EMPTY_SIGNATURE
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
    return digest[:_SIGNATURE_LENGTH]


def group_failures(
    failures: Iterable[Tuple[str, Optional[str]]],
) -> "dict[str, list[str]]":
    """Group ``(test_id, message)`` pairs by failure signature.

    Each group lists unique test ids in sorted order. Groups are ordered by
    size (largest first) and then by signature, so the output is
    deterministic regardless of input order.
    """
    buckets: "defaultdict[str, set[str]]" = defaultdict(set)
    for test_id, message in failures:
        buckets[signature_for(message)].add(test_id)

    ordered = sorted(buckets.items(), key=lambda item: (-len(item[1]), item[0]))
    return {signature: sorted(test_ids) for signature, test_ids in ordered}

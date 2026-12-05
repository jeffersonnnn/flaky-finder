"""Group test failures by a normalized signature of their failure message.

Flaky tests often fail with messages that differ only in volatile details
(memory addresses, temp paths, timestamps, UUIDs, durations). Normalizing
those details lets us cluster failures that share a root cause.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Tuple

SIGNATURE_LENGTH = 12
MAX_NORMALIZED_LENGTH = 500
EMPTY_SIGNATURE = "no-message"

# Order matters: structured tokens that contain digits must be replaced
# *before* the generic number pattern, otherwise the number pattern eats
# pieces of them and the structured pattern can no longer match.
_NORMALIZERS: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"(?:/private)?/tmp/pytest-of-[^/\s]+/pytest-\d+/[^\s'\"]*"), "<TMPDIR>"),
    (re.compile(r"[A-Za-z]:\\[^\s'\"]*\\pytest-of-[^\s'\"]*"), "<TMPDIR>"),
    (
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
        "<UUID>",
    ),
    (
        re.compile(
            r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
        ),
        "<TIMESTAMP>",
    ),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "0x<ADDR>"),
    (re.compile(r"\b\d+(?:\.\d+)?\b"), "<N>"),
    (re.compile(r"\s+"), " "),
)


def normalize_message(message: Optional[str]) -> str:
    """Return ``message`` with volatile details replaced by placeholders."""
    if not message:
        return ""
    text = message.strip()
    for pattern, replacement in _NORMALIZERS:
        text = pattern.sub(replacement, text)
    text = text.strip()
    if len(text) > MAX_NORMALIZED_LENGTH:
        text = text[:MAX_NORMALIZED_LENGTH]
    return text


def compute_signature(message: Optional[str]) -> str:
    """Return a short, stable hash identifying the failure's shape."""
    normalized = normalize_message(message)
    if not normalized:
        return EMPTY_SIGNATURE
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
    return digest[:SIGNATURE_LENGTH]


def group_failures(
    failures: Iterable[Tuple[str, Optional[str]]],
) -> Dict[str, List[str]]:
    """Group ``(test_id, message)`` pairs by failure signature.

    Each test id appears at most once per signature, in first-seen order.
    """
    groups: Dict[str, List[str]] = defaultdict(list)
    for test_id, message in failures:
        signature = compute_signature(message)
        if test_id not in groups[signature]:
            groups[signature].append(test_id)
    return dict(groups)

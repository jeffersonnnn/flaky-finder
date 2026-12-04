"""Group failure messages into stable signatures across runs.

A flaky test often fails with messages that differ only in run-specific
details: object addresses, temporary directories, UUIDs, or timings.
Normalizing those details lets us tell whether a test fails the *same way*
every time or in several distinct ways.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

EMPTY_SIGNATURE_TEXT = "<no message>"
MAX_NORMALIZED_LENGTH = 500

# pytest's tmp_path / tmpdir fixtures create directories such as
#   /tmp/pytest-of-alice/pytest-12/test_write0/
# where the session counter and the per-test suffix change every run.
# Windows paths use backslashes, so accept either separator.
_PYTEST_TMP_RE = re.compile(
    r"pytest-of-[^\\/\s'\"]+[\\/]pytest-\d+"
    r"(?:[\\/](?P<name>[\w.-]*?)\d+(?=[\\/\s'\":,)]|$))?"
)
_UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
# Previously only lowercase hex digits were matched, so reprs such as
# "<Foo at 0x7F3A2B>" produced a new signature on every run.
_HEX_ADDR_RE = re.compile(r"0[xX][0-9a-fA-F]+")
_DURATION_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ms|msec|s|sec|secs|seconds)\b"
)
_WHITESPACE_RE = re.compile(r"\s+")


def _replace_pytest_tmp(match: "re.Match[str]") -> str:
    base = "pytest-of-<user>/pytest-<N>"
    name = match.group("name")
    if name is None:
        return base
    return f"{base}/{name}<N>"


def normalize_message(message: Optional[str]) -> str:
    """Strip run-specific noise from a failure message.

    ``None`` and whitespace-only messages (JUnit ``<failure/>`` elements with
    no ``message`` attribute) normalize to a fixed placeholder instead of
    raising, so they still group together.
    """
    if message is None:
        return EMPTY_SIGNATURE_TEXT
    text = message.strip()
    if not text:
        return EMPTY_SIGNATURE_TEXT

    # Order matters: paths may contain digits and hex-looking segments, so
    # collapse them before the more generic substitutions run.
    text = _PYTEST_TMP_RE.sub(_replace_pytest_tmp, text)
    text = _UUID_RE.sub("<UUID>", text)
    text = _HEX_ADDR_RE.sub("0x<ADDR>", text)
    text = _DURATION_RE.sub("<DURATION>", text)
    text = _WHITESPACE_RE.sub(" ", text)

    if len(text) > MAX_NORMALIZED_LENGTH:
        text = text[:MAX_NORMALIZED_LENGTH]
    return text


def signature_for(message: Optional[str]) -> str:
    """Return a short, stable hash identifying the normalized message."""
    normalized = normalize_message(message)
    digest = hashlib.sha1(normalized.encode("utf-8")).hexdigest()
    return digest[:12]


@dataclass
class FailureSignature:
    signature: str
    normalized: str
    example: str
    count: int = 0


def group_failures(messages: Iterable[Optional[str]]) -> List[FailureSignature]:
    """Group raw failure messages by signature, most frequent first.

    Ties are broken by first appearance so output is deterministic.
    """
    groups: Dict[str, FailureSignature] = {}
    order: Dict[str, int] = {}
    for message in messages:
        normalized = normalize_message(message)
        sig = signature_for(message)
        entry = groups.get(sig)
        if entry is None:
            example = message.strip() if message and message.strip() else EMPTY_SIGNATURE_TEXT
            entry = FailureSignature(signature=sig, normalized=normalized, example=example)
            groups[sig] = entry
            order[sig] = len(order)
        entry.count += 1

    return sorted(groups.values(), key=lambda g: (-g.count, order[g.signature]))


def is_consistent_failure(messages: Iterable[Optional[str]]) -> bool:
    """True when every failure shares a single signature."""
    return len(group_failures(messages)) <= 1

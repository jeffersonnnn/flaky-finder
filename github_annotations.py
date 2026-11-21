"""GitHub Actions workflow-command annotations for flaky tests.

When flaky-finder runs inside GitHub Actions, emitting ``::warning`` or
``::error`` workflow commands makes unstable tests show up inline in the
pull request diff and on the run summary page.

This module is self-contained. Results may be mappings or objects, as long
as they expose a test identifier and a flakiness score.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Iterable, List, Mapping, Optional, TextIO

VALID_LEVELS = ("notice", "warning", "error")

_ID_KEYS = ("test_id", "nodeid", "name")


def is_github_actions(env: Optional[Mapping[str, str]] = None) -> bool:
    """Return True when running inside a GitHub Actions job."""
    environ = os.environ if env is None else env
    return environ.get("GITHUB_ACTIONS", "").lower() == "true"


def escape_data(value: str) -> str:
    """Escape the message part of a workflow command."""
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def escape_property(value: str) -> str:
    """Escape a property value (file, title, ...) of a workflow command."""
    return escape_data(value).replace(":", "%3A").replace(",", "%2C")


def file_from_test_id(test_id: str) -> Optional[str]:
    """Best-effort extraction of a source file path from a pytest node id.

    ``tests/test_x.py::TestA::test_b`` -> ``tests/test_x.py``. Identifiers
    without a ``.py`` path component (e.g. dotted JUnit classnames) yield
    ``None`` because the path cannot be reconstructed reliably.
    """
    head = test_id.split("::", 1)[0]
    if head.endswith(".py"):
        return head
    return None


def format_annotation(
    test_id: str,
    score: float,
    runs: Optional[int] = None,
    failures: Optional[int] = None,
    level: str = "warning",
) -> str:
    """Render a single workflow-command line for a flaky test."""
    if level not in VALID_LEVELS:
        raise ValueError(
            f"invalid annotation level {level!r}; expected one of {VALID_LEVELS}"
        )

    props = []
    path = file_from_test_id(test_id)
    if path:
        props.append(f"file={escape_property(path)}")
    props.append(f"title={escape_property('Flaky test: ' + test_id)}")

    message = f"{test_id} has flakiness score {score:.2f}"
    if runs is not None and failures is not None:
        message += f" ({failures}/{runs} runs failed)"

    return f"::{level} {','.join(props)}::{escape_data(message)}"


def _get(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, Mapping):
        return item.get(key, default)
    return getattr(item, key, default)


def _test_id(item: Any) -> str:
    for key in _ID_KEYS:
        value = _get(item, key)
        if value:
            return str(value)
    raise ValueError(f"result has no test identifier (tried {_ID_KEYS}): {item!r}")


def build_annotations(
    results: Iterable[Any],
    threshold: float = 0.0,
    level: str = "warning",
) -> List[str]:
    """Build annotation lines for results whose score exceeds ``threshold``.

    Results are sorted by descending score so the most unstable tests are
    reported first (GitHub caps the number of annotations shown per step).
    """
    selected = []
    for item in results:
        score = float(_get(item, "score", 0.0) or 0.0)
        if score > threshold:
            selected.append((score, item))

    selected.sort(key=lambda pair: (-pair[0], _test_id(pair[1])))

    return [
        format_annotation(
            _test_id(item),
            score,
            runs=_get(item, "runs"),
            failures=_get(item, "failures"),
            level=level,
        )
        for score, item in selected
    ]


def emit_annotations(lines: Iterable[str], stream: Optional[TextIO] = None) -> int:
    """Write annotation lines to ``stream`` (stdout by default).

    Returns the number of lines written.
    """
    out = sys.stdout if stream is None else stream
    count = 0
    for line in lines:
        out.write(line + "\n")
        count += 1
    out.flush()
    return count

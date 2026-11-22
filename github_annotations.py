"""Emit GitHub Actions workflow command annotations for flaky tests.

GitHub parses workflow commands of the form::

    ::warning file=path,line=1,title=Some title::message body

Property values must not contain raw ``%``, ``\\r``, ``\\n``, ``:`` or ``,``.
Message bodies must not contain raw ``%``, ``\\r`` or ``\\n``. Pytest node IDs
routinely contain ``::`` and parametrized IDs often contain ``,``. Before this
fix those characters were written verbatim. GitHub then truncated the title or
dropped the annotation entirely.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Iterable, Mapping, Optional, TextIO, Tuple

VALID_LEVELS = ("notice", "warning", "error")


def escape_data(value: str) -> str:
    """Escape a string for use as a workflow command message body."""
    return (
        str(value)
        .replace("%", "%25")
        .replace("\r", "%0D")
        .replace("\n", "%0A")
    )


def escape_property(value: str) -> str:
    """Escape a string for use as a workflow command property value."""
    return escape_data(value).replace(":", "%3A").replace(",", "%2C")


def format_annotation(
    level: str,
    message: str,
    *,
    file: Optional[str] = None,
    line: Optional[int] = None,
    title: Optional[str] = None,
) -> str:
    """Build a single workflow command line with proper escaping."""
    if level not in VALID_LEVELS:
        raise ValueError(
            f"invalid annotation level {level!r}; expected one of {VALID_LEVELS}"
        )

    props = []
    if file:
        props.append(f"file={escape_property(file)}")
    if line is not None:
        props.append(f"line={int(line)}")
    if title:
        props.append(f"title={escape_property(title)}")

    prop_str = (" " + ",".join(props)) if props else ""
    return f"::{level}{prop_str}::{escape_data(message)}"


def is_github_actions(env: Optional[Mapping[str, str]] = None) -> bool:
    """Return True when running inside a GitHub Actions job."""
    env = os.environ if env is None else env
    return str(env.get("GITHUB_ACTIONS", "")).lower() == "true"


def nodeid_to_file(test_id: str) -> Optional[str]:
    """Extract the file path from a pytest node ID, if it has one.

    ``tests/test_a.py::TestX::test_y[1,2]`` -> ``tests/test_a.py``
    """
    if not test_id:
        return None
    path = test_id.split("::", 1)[0]
    if path.endswith(".py"):
        return path.replace("\\", "/")
    return None


def _get(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(obj, Mapping) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def _describe(result: Any) -> Tuple[str, float, int, int]:
    test_id = str(_get(result, "test_id", "nodeid", "name", default="<unknown>"))
    score = float(_get(result, "score", "flakiness", default=0.0) or 0.0)
    passed = int(_get(result, "passed", "passes", default=0) or 0)
    failed = int(_get(result, "failed", "failures", default=0) or 0)
    return test_id, score, passed, failed


def emit_annotations(
    results: Iterable[Any],
    threshold: float = 0.0,
    stream: Optional[TextIO] = None,
    level: str = "warning",
) -> int:
    """Write one annotation per flaky test whose score exceeds ``threshold``.

    Returns the number of annotations written.
    """
    out = stream if stream is not None else sys.stdout
    count = 0
    for result in results:
        test_id, score, passed, failed = _describe(result)
        if score <= threshold:
            continue
        total = passed + failed
        message = (
            f"Flaky test detected: {test_id}\n"
            f"Flakiness score: {score:.2f} ({failed}/{total} runs failed)"
        )
        out.write(
            format_annotation(
                level,
                message,
                file=nodeid_to_file(test_id),
                title=f"Flaky: {test_id}",
            )
            + "\n"
        )
        count += 1
    return count

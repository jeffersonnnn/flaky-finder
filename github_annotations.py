"""Emit GitHub Actions workflow annotations for flaky tests.

GitHub Actions parses specially formatted lines written to stdout, for
example::

    ::warning file=tests/test_x.py,title=Flaky test::message

This module converts flakiness results into such lines. Rendering is kept
separate from emission, so the output can be tested without capturing
stdout or depending on the environment.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any, Iterable, Iterator, Optional, Sequence, TextIO, Tuple

VALID_LEVELS = ("notice", "warning", "error")

# '%' must be escaped first so that later escapes are not double-encoded.
_DATA_ESCAPES: Tuple[Tuple[str, str], ...] = (
    ("%", "%25"),
    ("\r", "%0D"),
    ("\n", "%0A"),
)
_PROPERTY_ESCAPES: Tuple[Tuple[str, str], ...] = _DATA_ESCAPES + (
    (":", "%3A"),
    (",", "%2C"),
)


def _apply_escapes(value: Any, table: Sequence[Tuple[str, str]]) -> str:
    text = str(value)
    for raw, encoded in table:
        text = text.replace(raw, encoded)
    return text


def escape_data(value: Any) -> str:
    """Escape the message part of a workflow command."""
    return _apply_escapes(value, _DATA_ESCAPES)


def escape_property(value: Any) -> str:
    """Escape a property value (file, title, ...) of a workflow command."""
    return _apply_escapes(value, _PROPERTY_ESCAPES)


@dataclass(frozen=True)
class Annotation:
    """A single GitHub Actions annotation."""

    message: str
    level: str = "warning"
    file: Optional[str] = None
    line: Optional[int] = None
    title: Optional[str] = None

    def __post_init__(self) -> None:
        if self.level not in VALID_LEVELS:
            raise ValueError(
                f"invalid annotation level {self.level!r}; "
                f"expected one of {', '.join(VALID_LEVELS)}"
            )

    def render(self) -> str:
        properties = []
        if self.file:
            properties.append(f"file={escape_property(self.file)}")
        if self.line is not None:
            properties.append(f"line={int(self.line)}")
        if self.title:
            properties.append(f"title={escape_property(self.title)}")
        prop_text = " " + ",".join(properties) if properties else ""
        return f"::{self.level}{prop_text}::{escape_data(self.message)}"


def _first_attr(obj: Any, names: Iterable[str], default: Any = None) -> Any:
    for name in names:
        value = getattr(obj, name, None)
        if value is not None:
            return value
    return default


def file_from_nodeid(nodeid: str) -> Optional[str]:
    """Extract the file path from a pytest node id, if it has one."""
    path = nodeid.split("::", 1)[0]
    return path if path.endswith(".py") else None


def _describe(result: Any) -> Tuple[str, float, int, int]:
    name = str(_first_attr(result, ("nodeid", "test_id", "name"), "<unknown>"))
    score = float(_first_attr(result, ("score", "flakiness"), 0.0))
    passed = int(_first_attr(result, ("passed", "passes"), 0))
    failed = int(_first_attr(result, ("failed", "failures"), 0))
    return name, score, passed, failed


def annotations_for(
    results: Iterable[Any],
    threshold: float = 0.0,
    level: str = "warning",
) -> Iterator[Annotation]:
    """Yield an annotation for every result whose score exceeds ``threshold``.

    Results are duck-typed: any object exposing a node id (``nodeid`` or
    ``name``), a ``score`` and ``passed``/``failed`` counts is accepted.
    """
    for result in results:
        name, score, passed, failed = _describe(result)
        if score <= 0 or score < threshold:
            continue
        total = passed + failed
        message = (
            f"{name} is flaky: passed {passed}/{total} runs "
            f"(flakiness score {score:.2f})"
        )
        yield Annotation(
            message=message,
            level=level,
            file=file_from_nodeid(name),
            title="Flaky test",
        )


def is_github_actions(environ: Optional[dict] = None) -> bool:
    env = os.environ if environ is None else environ
    return env.get("GITHUB_ACTIONS", "").lower() == "true"


def emit_annotations(
    results: Iterable[Any],
    threshold: float = 0.0,
    level: str = "warning",
    stream: Optional[TextIO] = None,
) -> int:
    """Write annotations to ``stream`` (stdout by default).

    Returns the number of annotations written.
    """
    out = stream if stream is not None else sys.stdout
    count = 0
    for annotation in annotations_for(results, threshold=threshold, level=level):
        out.write(annotation.render() + "\n")
        count += 1
    return count

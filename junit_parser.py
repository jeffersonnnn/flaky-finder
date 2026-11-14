"""Parse JUnit XML reports produced by pytest into per-test outcomes."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterable, Union

PASSED = "passed"
FAILED = "failed"
ERROR = "error"
SKIPPED = "skipped"

# Higher value wins when the same test id appears more than once in a report
# (e.g. pytest emitting a separate entry for a teardown error).
_SEVERITY = {PASSED: 0, SKIPPED: 1, ERROR: 2, FAILED: 3}


class JUnitParseError(Exception):
    """Raised when a JUnit XML report cannot be parsed."""


def _test_id(case: ET.Element) -> str:
    classname = (case.get("classname") or "").strip()
    name = (case.get("name") or "").strip()
    if not name:
        raise JUnitParseError("testcase element is missing a 'name' attribute")
    return f"{classname}::{name}" if classname else name


def _outcome(case: ET.Element) -> str:
    """Determine the outcome of a single testcase element.

    Previously any testcase without a <failure> child was reported as
    passed, which silently hid <error> and <skipped> results.
    """
    tags = {child.tag for child in case}
    if "failure" in tags:
        return FAILED
    if "error" in tags:
        return ERROR
    if "skipped" in tags:
        return SKIPPED
    return PASSED


def _iter_testcases(root: ET.Element) -> Iterable[ET.Element]:
    # pytest >= 5.1 wraps suites in a <testsuites> root element, while older
    # versions emit a bare <testsuite>. iter() covers both layouts.
    if root.tag not in ("testsuites", "testsuite"):
        raise JUnitParseError(f"unexpected root element <{root.tag}>")
    return root.iter("testcase")


def _parse_root(root: ET.Element) -> Dict[str, str]:
    results: Dict[str, str] = {}
    for case in _iter_testcases(root):
        test_id = _test_id(case)
        outcome = _outcome(case)
        previous = results.get(test_id)
        if previous is None or _SEVERITY[outcome] > _SEVERITY[previous]:
            results[test_id] = outcome
    return results


def parse_junit_string(xml_text: str) -> Dict[str, str]:
    """Parse JUnit XML text and return a mapping of test id to outcome."""
    if not xml_text.strip():
        raise JUnitParseError("JUnit report is empty")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise JUnitParseError(f"invalid JUnit XML: {exc}") from exc
    return _parse_root(root)


def parse_junit_xml(path: Union[str, Path]) -> Dict[str, str]:
    """Parse a JUnit XML file and return a mapping of test id to outcome."""
    report = Path(path)
    if not report.is_file():
        raise JUnitParseError(f"JUnit report not found: {report}")
    return parse_junit_string(report.read_text(encoding="utf-8"))

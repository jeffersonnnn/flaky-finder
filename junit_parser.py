"""Parse JUnit XML reports produced by pytest into per-test outcomes.

Pytest may emit either a bare ``<testsuite>`` root or a ``<testsuites>``
wrapper (the default since pytest 5.1), and suites can be nested. Earlier
versions of this module only looked at direct children of the root. That
silently dropped every test case under a ``<testsuites>`` wrapper. They also
treated ``<error>`` elements as passes.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterator, Union

PASSED = "passed"
FAILED = "failed"
ERROR = "error"
SKIPPED = "skipped"

# Higher rank wins when the same test id appears more than once in a report.
_SEVERITY = {SKIPPED: 0, PASSED: 1, FAILED: 2, ERROR: 3}


class JUnitParseError(Exception):
    """Raised when a JUnit report is missing, empty or malformed."""


def _iter_testcases(root: ET.Element) -> Iterator[ET.Element]:
    # ``iter`` walks the whole tree, so nested <testsuites>/<testsuite>
    # structures are handled as well as a bare <testsuite> root.
    return root.iter("testcase")


def _test_id(case: ET.Element) -> str:
    classname = case.get("classname", "").strip()
    name = case.get("name", "").strip()
    return f"{classname}::{name}" if classname else name


def _outcome(case: ET.Element) -> str:
    # Check <error> before <failure>: a setup/teardown error is distinct
    # from an assertion failure and must not be reported as a pass.
    if case.find("error") is not None:
        return ERROR
    if case.find("failure") is not None:
        return FAILED
    if case.find("skipped") is not None:
        return SKIPPED
    return PASSED


def _parse_root(root: ET.Element) -> Dict[str, str]:
    if root.tag not in ("testsuites", "testsuite"):
        raise JUnitParseError(f"unexpected root element <{root.tag}>")

    results: Dict[str, str] = {}
    for case in _iter_testcases(root):
        test_id = _test_id(case)
        if not test_id:
            continue
        outcome = _outcome(case)
        previous = results.get(test_id)
        if previous is None or _SEVERITY[outcome] > _SEVERITY[previous]:
            results[test_id] = outcome
    return results


def parse_junit_string(text: str) -> Dict[str, str]:
    """Parse JUnit XML text into a mapping of test id -> outcome."""
    if not text or not text.strip():
        raise JUnitParseError("JUnit report is empty")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise JUnitParseError(f"malformed JUnit XML: {exc}") from exc
    return _parse_root(root)


def parse_junit_xml(path: Union[str, Path]) -> Dict[str, str]:
    """Parse a JUnit XML file into a mapping of test id -> outcome."""
    report = Path(path)
    if not report.is_file():
        raise JUnitParseError(f"JUnit report not found: {report}")
    return parse_junit_string(report.read_text(encoding="utf-8"))

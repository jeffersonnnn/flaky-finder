"""Parsing of JUnit XML reports produced by `pytest --junitxml`."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Iterable, List, Optional, Union

from models import Outcome, TestCaseResult


class JUnitParseError(Exception):
    """Raised when a JUnit XML report cannot be read or understood."""


def _build_nodeid(classname: str, name: str) -> str:
    """Build a stable identifier for a test case.

    pytest writes classname as a dotted path (e.g. ``tests.test_api.TestUser``)
    and name as the test function name, including any parametrization.
    """
    if not classname:
        return name
    return f"{classname}::{name}"


def _extract_message(element: ET.Element) -> Optional[str]:
    message = element.get("message")
    if message:
        return message.strip()
    if element.text:
        first_line = element.text.strip().splitlines()
        return first_line[0] if first_line else None
    return None


def _parse_testcase(case: ET.Element) -> TestCaseResult:
    name = case.get("name")
    if not name:
        raise JUnitParseError("testcase element is missing a 'name' attribute")

    nodeid = _build_nodeid(case.get("classname", ""), name)

    try:
        duration = float(case.get("time", "0") or 0)
    except ValueError:
        duration = 0.0

    outcome = Outcome.PASSED
    message: Optional[str] = None

    for child in case:
        if child.tag == "failure":
            outcome = Outcome.FAILED
            message = _extract_message(child)
            break
        if child.tag == "error":
            outcome = Outcome.ERROR
            message = _extract_message(child)
            break
        if child.tag == "skipped":
            outcome = Outcome.SKIPPED
            message = _extract_message(child)

    return TestCaseResult(
        nodeid=nodeid, outcome=outcome, duration=duration, message=message
    )


def _iter_testcases(root: ET.Element) -> Iterable[ET.Element]:
    if root.tag == "testsuites":
        for suite in root.findall("testsuite"):
            yield from suite.iter("testcase")
    elif root.tag == "testsuite":
        yield from root.iter("testcase")
    else:
        raise JUnitParseError(f"unexpected root element <{root.tag}>")


def parse_junit_xml(path: Union[str, Path]) -> List[TestCaseResult]:
    """Parse a JUnit XML file and return the results for each test case."""
    path = Path(path)
    if not path.is_file():
        raise JUnitParseError(f"JUnit report not found: {path}")

    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        raise JUnitParseError(f"malformed JUnit XML in {path}: {exc}") from exc

    return [_parse_testcase(case) for case in _iter_testcases(tree.getroot())]

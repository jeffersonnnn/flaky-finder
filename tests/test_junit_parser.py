import pytest

from junit_parser import (
    ERROR,
    FAILED,
    PASSED,
    SKIPPED,
    JUnitParseError,
    parse_junit_string,
    parse_junit_xml,
)

WRAPPED = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="4">
    <testcase classname="tests.test_a" name="test_ok" />
    <testcase classname="tests.test_a" name="test_bad"><failure message="boom" /></testcase>
    <testcase classname="tests.test_a" name="test_err"><error message="setup" /></testcase>
    <testcase classname="tests.test_a" name="test_skip"><skipped message="nope" /></testcase>
  </testsuite>
</testsuites>
"""

BARE = """<testsuite name="pytest" tests="1">
  <testcase classname="tests.test_b" name="test_ok[1]" />
</testsuite>
"""


def test_parses_wrapped_testsuites_root():
    results = parse_junit_string(WRAPPED)
    assert results == {
        "tests.test_a::test_ok": PASSED,
        "tests.test_a::test_bad": FAILED,
        "tests.test_a::test_err": ERROR,
        "tests.test_a::test_skip": SKIPPED,
    }


def test_parses_bare_testsuite_root():
    assert parse_junit_string(BARE) == {"tests.test_b::test_ok[1]": PASSED}


def test_duplicate_entries_keep_worst_outcome():
    xml = """<testsuite>
      <testcase classname="t" name="x" />
      <testcase classname="t" name="x"><error message="teardown" /></testcase>
    </testsuite>"""
    assert parse_junit_string(xml) == {"t::x": ERROR}


def test_empty_report_raises():
    with pytest.raises(JUnitParseError):
        parse_junit_string("   ")


def test_malformed_report_raises():
    with pytest.raises(JUnitParseError):
        parse_junit_string("<testsuite><testcase")


def test_missing_file_raises(tmp_path):
    with pytest.raises(JUnitParseError):
        parse_junit_xml(tmp_path / "missing.xml")


def test_reads_file_from_disk(tmp_path):
    report = tmp_path / "run.xml"
    report.write_text(WRAPPED, encoding="utf-8")
    assert parse_junit_xml(report)["tests.test_a::test_bad"] == FAILED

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
    <testcase classname="tests.test_a" name="test_ok"/>
    <testcase classname="tests.test_a" name="test_bad">
      <failure message="assert 1 == 2"/>
    </testcase>
    <testcase classname="tests.test_a" name="test_setup">
      <error message="fixture blew up"/>
    </testcase>
    <testcase classname="tests.test_a" name="test_skip">
      <skipped message="nope"/>
    </testcase>
  </testsuite>
</testsuites>
"""


def test_parses_testsuites_wrapper():
    results = parse_junit_string(WRAPPED)
    assert results == {
        "tests.test_a::test_ok": PASSED,
        "tests.test_a::test_bad": FAILED,
        "tests.test_a::test_setup": ERROR,
        "tests.test_a::test_skip": SKIPPED,
    }


def test_parses_bare_testsuite_root():
    xml = '<testsuite><testcase classname="m" name="t"/></testsuite>'
    assert parse_junit_string(xml) == {"m::t": PASSED}


def test_duplicate_ids_keep_worst_outcome():
    xml = (
        "<testsuite>"
        '<testcase classname="m" name="t"/>'
        '<testcase classname="m" name="t"><error/></testcase>'
        "</testsuite>"
    )
    assert parse_junit_string(xml) == {"m::t": ERROR}


@pytest.mark.parametrize("text", ["", "   ", "<testsuite>", "<html/>"])
def test_bad_input_raises(text):
    with pytest.raises(JUnitParseError):
        parse_junit_string(text)


def test_missing_file_raises(tmp_path):
    with pytest.raises(JUnitParseError):
        parse_junit_xml(tmp_path / "missing.xml")


def test_reads_file(tmp_path):
    report = tmp_path / "run.xml"
    report.write_text(WRAPPED, encoding="utf-8")
    assert len(parse_junit_xml(report)) == 4

import io

import pytest

from github_annotations import (
    emit_annotations,
    escape_data,
    escape_property,
    format_annotation,
    nodeid_to_file,
)


def test_escape_data_handles_percent_and_newlines():
    assert escape_data("50%\r\ndone") == "50%25%0D%0Adone"


def test_escape_data_leaves_colons_and_commas():
    assert escape_data("a::b,c") == "a::b,c"


def test_escape_property_escapes_colons_and_commas():
    assert escape_property("t.py::test[1,2]") == "t.py%3A%3Atest[1%2C2]"


def test_percent_is_escaped_before_other_sequences():
    # A literal '%0A' in input must not be mistaken for an encoded newline.
    assert escape_data("%0A") == "%250A"


def test_format_annotation_escapes_title_with_nodeid():
    line = format_annotation(
        "warning",
        "boom",
        file="tests/test_a.py",
        title="Flaky: tests/test_a.py::test_x[a,b]",
    )
    assert line == (
        "::warning file=tests/test_a.py,"
        "title=Flaky%3A tests/test_a.py%3A%3Atest_x[a%2Cb]::boom"
    )


def test_format_annotation_rejects_unknown_level():
    with pytest.raises(ValueError):
        format_annotation("fatal", "msg")


def test_nodeid_to_file():
    assert nodeid_to_file("tests/test_a.py::TestX::test_y[1,2]") == "tests/test_a.py"
    assert nodeid_to_file("some.module.test_name") is None
    assert nodeid_to_file("") is None


def test_emit_annotations_produces_single_line_per_test():
    buf = io.StringIO()
    results = [
        {"test_id": "tests/test_a.py::test_p[x,y]", "score": 0.5, "passed": 2, "failed": 2},
        {"test_id": "tests/test_b.py::test_stable", "score": 0.0, "passed": 4, "failed": 0},
    ]
    written = emit_annotations(results, threshold=0.0, stream=buf)

    lines = buf.getvalue().splitlines()
    assert written == 1
    assert len(lines) == 1
    assert lines[0].startswith("::warning file=tests/test_a.py,title=")
    assert "%0A" in lines[0]
    assert "2/4 runs failed" in lines[0]

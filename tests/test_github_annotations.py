import io
from types import SimpleNamespace

import pytest

from github_annotations import (
    build_annotations,
    emit_annotations,
    escape_data,
    escape_property,
    file_from_test_id,
    format_annotation,
    is_github_actions,
)


def test_is_github_actions_detects_env():
    assert is_github_actions({"GITHUB_ACTIONS": "true"})
    assert not is_github_actions({"GITHUB_ACTIONS": "false"})
    assert not is_github_actions({})


def test_escape_data_and_property():
    assert escape_data("50%\nnext") == "50%25%0Anext"
    assert escape_property("a:b,c") == "a%3Ab%2Cc"


@pytest.mark.parametrize(
    "test_id, expected",
    [
        ("tests/test_x.py::TestA::test_b", "tests/test_x.py"),
        ("tests/test_x.py::test_c[param]", "tests/test_x.py"),
        ("tests.test_x.TestA.test_b", None),
    ],
)
def test_file_from_test_id(test_id, expected):
    assert file_from_test_id(test_id) == expected


def test_format_annotation_includes_file_and_counts():
    line = format_annotation("tests/test_x.py::test_a", 0.4, runs=10, failures=4)
    assert line.startswith("::warning file=tests/test_x.py,title=")
    assert "test_x.py%3A%3Atest_a" in line
    assert line.endswith("::tests/test_x.py::test_a has flakiness score 0.40 (4/10 runs failed)")


def test_format_annotation_without_file():
    line = format_annotation("pkg.mod.test_a", 0.5, level="error")
    assert line.startswith("::error title=")
    assert "file=" not in line


def test_format_annotation_rejects_bad_level():
    with pytest.raises(ValueError):
        format_annotation("t", 0.1, level="fatal")


def test_build_annotations_filters_and_sorts():
    results = [
        {"test_id": "tests/a.py::low", "score": 0.1},
        SimpleNamespace(nodeid="tests/a.py::high", score=0.9, runs=10, failures=5),
        {"name": "tests/a.py::stable", "score": 0.0},
    ]
    lines = build_annotations(results, threshold=0.05)
    assert len(lines) == 2
    assert "high" in lines[0]
    assert "(5/10 runs failed)" in lines[0]
    assert "low" in lines[1]


def test_build_annotations_requires_identifier():
    with pytest.raises(ValueError):
        build_annotations([{"score": 0.5}])


def test_emit_annotations_writes_lines():
    stream = io.StringIO()
    count = emit_annotations(["::warning ::one", "::warning ::two"], stream=stream)
    assert count == 2
    assert stream.getvalue() == "::warning ::one\n::warning ::two\n"

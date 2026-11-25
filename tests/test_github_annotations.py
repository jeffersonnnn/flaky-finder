import io
from types import SimpleNamespace

import pytest

from github_annotations import (
    Annotation,
    annotations_for,
    emit_annotations,
    file_from_nodeid,
    is_github_actions,
)


def _result(nodeid, score, passed, failed):
    return SimpleNamespace(nodeid=nodeid, score=score, passed=passed, failed=failed)


def test_render_minimal_annotation():
    assert Annotation(message="hello").render() == "::warning::hello"


def test_render_with_properties():
    ann = Annotation(
        message="boom", level="error", file="tests/test_a.py", line=3, title="T"
    )
    assert ann.render() == "::error file=tests/test_a.py,line=3,title=T::boom"


def test_invalid_level_rejected():
    with pytest.raises(ValueError):
        Annotation(message="x", level="debug")


def test_file_from_nodeid():
    assert file_from_nodeid("tests/test_a.py::test_one") == "tests/test_a.py"
    assert file_from_nodeid("tests.test_a.TestCase") is None


def test_annotations_skip_stable_and_below_threshold():
    results = [
        _result("tests/test_a.py::test_stable", 0.0, 5, 0),
        _result("tests/test_a.py::test_low", 0.1, 9, 1),
        _result("tests/test_a.py::test_high", 0.8, 3, 2),
    ]
    anns = list(annotations_for(results, threshold=0.5))
    assert len(anns) == 1
    assert "test_high" in anns[0].message
    assert "passed 3/5 runs" in anns[0].message
    assert anns[0].file == "tests/test_a.py"


def test_emit_annotations_writes_lines_and_counts():
    stream = io.StringIO()
    count = emit_annotations(
        [_result("tests/test_b.py::test_x", 0.5, 1, 1)], stream=stream
    )
    assert count == 1
    line = stream.getvalue().strip()
    assert line.startswith("::warning file=tests/test_b.py,title=Flaky test::")


def test_is_github_actions():
    assert is_github_actions({"GITHUB_ACTIONS": "true"})
    assert not is_github_actions({})

import pytest

from text_table import ELLIPSIS, render_table


def test_header_and_separator_lines():
    output = render_table(["test", "status"], [["test_a", "flaky"]])
    lines = output.splitlines()
    assert lines[0] == "test    status"
    assert lines[1] == "------  ------"


def test_numeric_columns_are_right_aligned():
    output = render_table(["test", "score"], [["a", 0.5], ["long_name", 1]])
    lines = output.splitlines()
    assert lines[0] == "test".ljust(9) + "  " + "score"
    assert lines[2] == "a".ljust(9) + "  " + "0.50".rjust(5)
    assert lines[3] == "long_name" + "  " + "1".rjust(5)


def test_booleans_are_not_treated_as_numeric():
    output = render_table(["flag", "name"], [[True, "x"], [False, "y"]])
    lines = output.splitlines()
    assert lines[2].startswith("True ")
    assert lines[3].startswith("False")


def test_no_trailing_whitespace():
    output = render_table(["name", "note"], [["a", "short"], ["b", "much longer note"]])
    for line in output.splitlines():
        assert line == line.rstrip()


def test_long_cells_are_truncated_with_ellipsis():
    output = render_table(["name"], [["abcdefgh"]], max_width=5)
    lines = output.splitlines()
    assert lines[2] == "abcd" + ELLIPSIS
    assert lines[1] == "-----"


def test_invalid_max_width_raises():
    with pytest.raises(ValueError):
        render_table(["name"], [["a"]], max_width=0)


def test_mismatched_row_length_raises():
    with pytest.raises(ValueError, match="row 0"):
        render_table(["a", "b"], [["only-one"]])


def test_explicit_alignment_overrides_inference():
    output = render_table(["n"], [[1], [100]], align=["left"])
    lines = output.splitlines()
    assert lines[2] == "1"
    assert lines[3] == "100"


def test_invalid_alignment_raises():
    with pytest.raises(ValueError, match="invalid alignment"):
        render_table(["n"], [[1]], align=["center"])


def test_alignment_length_mismatch_raises():
    with pytest.raises(ValueError, match="align has"):
        render_table(["a", "b"], [[1, 2]], align=["left"])


def test_empty_rows_render_header_only():
    output = render_table(["test", "score"], [])
    assert output.splitlines() == ["test  score", "----  -----"]


def test_none_cells_render_blank():
    output = render_table(["test", "score"], [["a", None], ["b", 0.25]])
    lines = output.splitlines()
    assert lines[2] == "a"
    assert lines[3] == "b" + "   " + "  " + "0.25".rjust(5)

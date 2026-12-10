import pytest

from text_table import ELLIPSIS, format_percent, format_table, truncate


def test_format_percent_rounds_and_clamps():
    assert format_percent(0.4251) == "42.5%"
    assert format_percent(1.7) == "100.0%"
    assert format_percent(-0.2) == "0.0%"
    assert format_percent(0.5, digits=0) == "50%"


def test_format_percent_rejects_negative_digits():
    with pytest.raises(ValueError):
        format_percent(0.5, digits=-1)


def test_truncate_leaves_short_text_alone():
    assert truncate("abc", 3) == "abc"


def test_truncate_adds_ellipsis():
    assert truncate("abcdef", 4) == "abc" + ELLIPSIS
    assert truncate("abcdef", 1) == ELLIPSIS


def test_truncate_rejects_zero_width():
    with pytest.raises(ValueError):
        truncate("abc", 0)


def test_format_table_aligns_columns():
    table = format_table(
        ["test", "score"],
        [["test_a", "5.0%"], ["test_long_name", "50.0%"]],
        align="<>",
    )
    assert table.splitlines() == [
        "test            score",
        "--------------  -----",
        "test_a           5.0%",
        "test_long_name  50.0%",
    ]


def test_format_table_strips_trailing_whitespace():
    table = format_table(["name", "x"], [["a", ""]])
    assert all(line == line.rstrip() for line in table.splitlines())


def test_format_table_truncates_with_max_width():
    table = format_table(["test"], [["tests/test_mod.py::test_x"]], max_width=8)
    assert table.splitlines()[-1] == "tests/t" + ELLIPSIS


def test_format_table_validates_row_length():
    with pytest.raises(ValueError, match="row 0"):
        format_table(["a", "b"], [["only-one"]])


def test_format_table_validates_alignment():
    with pytest.raises(ValueError):
        format_table(["a", "b"], [], align="<")
    with pytest.raises(ValueError):
        format_table(["a"], [], align="?")


def test_format_table_requires_columns():
    with pytest.raises(ValueError):
        format_table([], [])

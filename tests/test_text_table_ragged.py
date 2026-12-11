import pytest

from text_table import render_table


def test_short_rows_are_padded():
    out = render_table(["test", "score", "signature"], [["t1", 0.5]])
    lines = out.splitlines()
    assert len(lines) == 3
    assert lines[2].startswith("t1")
    assert "0.50" in lines[2]


def test_none_renders_as_empty():
    out = render_table(["a", "b"], [["x", None]])
    assert "None" not in out


def test_multiline_cell_is_collapsed():
    out = render_table(["name", "error"], [["t", "line one\nline two"]])
    assert len(out.splitlines()) == 3
    assert "line one line two" in out


def test_too_many_cells_raises():
    with pytest.raises(ValueError):
        render_table(["a"], [["1", "2"]])


def test_empty_rows_uses_header_widths():
    out = render_table(["name", "score"], [])
    header, sep = out.splitlines()
    assert header == "name  score"
    assert sep == "----  -----"


def test_invalid_alignment_raises():
    with pytest.raises(ValueError):
        render_table(["a"], [["1"]], align=["^"])

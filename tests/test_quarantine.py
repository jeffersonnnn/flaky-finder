import pytest

from quarantine import (
    QUARANTINE_HEADER,
    load_quarantine,
    select_quarantined,
    to_deselect_args,
    write_quarantine,
)


def test_select_quarantined_orders_by_score_then_name():
    scores = {
        "tests/test_a.py::test_one": 0.4,
        "tests/test_b.py::test_two": 0.9,
        "tests/test_a.py::test_three": 0.4,
        "tests/test_c.py::test_stable": 0.0,
        "tests/test_c.py::test_low": 0.1,
    }

    result = select_quarantined(scores, threshold=0.3)

    assert result == [
        "tests/test_b.py::test_two",
        "tests/test_a.py::test_one",
        "tests/test_a.py::test_three",
    ]


def test_select_quarantined_zero_threshold_excludes_stable_tests():
    scores = {"t::stable": 0.0, "t::flaky": 0.2}

    assert select_quarantined(scores, threshold=0.0) == ["t::flaky"]


@pytest.mark.parametrize("threshold", [-0.1, 1.5])
def test_select_quarantined_rejects_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        select_quarantined({}, threshold=threshold)


def test_load_quarantine_missing_file_returns_empty(tmp_path):
    assert load_quarantine(tmp_path / "missing.txt") == set()


def test_load_quarantine_ignores_comments_and_blank_lines(tmp_path):
    path = tmp_path / "quarantine.txt"
    path.write_text(
        "# header\n\n  tests/test_a.py::test_one  \n# note\ntests/test_b.py::test_two\n",
        encoding="utf-8",
    )

    assert load_quarantine(path) == {
        "tests/test_a.py::test_one",
        "tests/test_b.py::test_two",
    }


def test_write_quarantine_merges_with_existing(tmp_path):
    path = tmp_path / "quarantine.txt"
    write_quarantine(path, ["t::b"])

    written = write_quarantine(path, ["t::a", "t::b"])

    assert written == ["t::a", "t::b"]
    content = path.read_text(encoding="utf-8")
    assert content.startswith(QUARANTINE_HEADER)
    assert load_quarantine(path) == {"t::a", "t::b"}


def test_write_quarantine_without_merge_replaces_contents(tmp_path):
    path = tmp_path / "nested" / "quarantine.txt"
    write_quarantine(path, ["t::old"])

    written = write_quarantine(path, ["t::new"], merge=False)

    assert written == ["t::new"]
    assert load_quarantine(path) == {"t::new"}


def test_to_deselect_args_builds_sorted_unique_flags():
    args = to_deselect_args(["t::b", "t::a", "t::b"])

    assert args == ["--deselect", "t::a", "--deselect", "t::b"]

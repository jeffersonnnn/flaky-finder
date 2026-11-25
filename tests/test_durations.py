import pytest

from durations import (
    DurationStats,
    compute_duration_stats,
    find_timing_unstable,
    format_duration_table,
)


def test_constant_durations_have_zero_variation():
    (stats,) = compute_duration_stats({"t::a": [1.0, 1.0, 1.0]})
    assert stats.runs == 3
    assert stats.mean == pytest.approx(1.0)
    assert stats.stdev == pytest.approx(0.0)
    assert stats.cv == pytest.approx(0.0)
    assert stats.spread == pytest.approx(0.0)


def test_coefficient_of_variation_is_computed():
    (stats,) = compute_duration_stats({"t::a": [1.0, 3.0]})
    assert stats.mean == pytest.approx(2.0)
    assert stats.stdev == pytest.approx(1.0)
    assert stats.cv == pytest.approx(0.5)
    assert stats.minimum == pytest.approx(1.0)
    assert stats.maximum == pytest.approx(3.0)


def test_zero_mean_yields_zero_cv():
    stats = DurationStats("t::a", runs=2, mean=0.0, stdev=0.0, minimum=0.0, maximum=0.0)
    assert stats.cv == 0.0


def test_results_sorted_by_instability_then_id():
    stats = compute_duration_stats(
        {
            "t::steady": [1.0, 1.0],
            "t::jittery": [1.0, 3.0],
            "t::also_steady": [2.0, 2.0],
        }
    )
    assert [s.test_id for s in stats] == [
        "t::jittery",
        "t::also_steady",
        "t::steady",
    ]


def test_tests_without_durations_are_skipped():
    stats = compute_duration_stats({"t::empty": [], "t::a": [0.5]})
    assert [s.test_id for s in stats] == ["t::a"]


def test_negative_duration_is_rejected():
    with pytest.raises(ValueError, match="t::bad"):
        compute_duration_stats({"t::bad": [1.0, -0.1]})


def test_find_timing_unstable_applies_threshold():
    stats = compute_duration_stats(
        {"t::steady": [1.0, 1.1], "t::jittery": [1.0, 3.0]}
    )
    flagged = find_timing_unstable(stats, cv_threshold=0.4)
    assert [s.test_id for s in flagged] == ["t::jittery"]


def test_find_timing_unstable_respects_min_runs():
    stats = compute_duration_stats({"t::jittery": [1.0, 3.0]})
    assert find_timing_unstable(stats, cv_threshold=0.1, min_runs=3) == []


@pytest.mark.parametrize(
    "kwargs", [{"cv_threshold": -0.1}, {"min_runs": 0}]
)
def test_find_timing_unstable_validates_arguments(kwargs):
    with pytest.raises(ValueError):
        find_timing_unstable([], **kwargs)


def test_format_table_lists_tests():
    stats = compute_duration_stats(
        {"t::steady": [1.0, 1.0], "t::jittery": [1.0, 3.0]}
    )
    table = format_duration_table(stats)
    lines = table.splitlines()
    assert lines[0].startswith("Test")
    assert "t::jittery" in lines[2]
    assert "t::steady" in lines[3]
    assert "0.50" in lines[2]


def test_format_table_honours_limit():
    stats = compute_duration_stats(
        {"t::a": [1.0, 2.0], "t::b": [1.0, 1.0], "t::c": [3.0]}
    )
    table = format_duration_table(stats, limit=1)
    assert len(table.splitlines()) == 3


def test_format_table_handles_empty_input():
    assert format_duration_table([]) == "No duration data collected."

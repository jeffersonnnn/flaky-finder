from types import SimpleNamespace

import pytest

from durations import _median, collect_durations, summarize_durations


def _result(nodeid, duration, outcome="passed"):
    return SimpleNamespace(nodeid=nodeid, duration=duration, outcome=outcome)


def test_median_even_count_averages_middle_values():
    assert _median([1.0, 2.0, 3.0, 4.0]) == pytest.approx(2.5)


def test_median_odd_count_returns_middle_value():
    assert _median([5.0, 1.0, 3.0]) == pytest.approx(3.0)


def test_median_empty_raises():
    with pytest.raises(ValueError):
        _median([])


def test_skipped_results_are_excluded():
    runs = [
        [_result("t::a", 1.0)],
        [_result("t::a", 0.0, outcome="skipped")],
        [_result("t::a", 3.0)],
    ]
    samples = collect_durations(runs)
    assert samples == {"t::a": [1.0, 3.0]}


@pytest.mark.parametrize("bad", [None, "abc", float("nan"), -1.0])
def test_malformed_durations_are_ignored(bad):
    runs = [[_result("t::a", bad), _result("t::a", 2.0)]]
    assert collect_durations(runs) == {"t::a": [2.0]}


def test_summarize_skips_tests_without_samples():
    stats = summarize_durations({"t::empty": [], "t::b": [1.0, 3.0]})
    assert [s.test_id for s in stats] == ["t::b"]
    assert stats[0].median == pytest.approx(2.0)
    assert stats[0].spread == pytest.approx(2.0)

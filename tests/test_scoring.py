import pytest

from scoring import TestStats, aggregate, flakiness_score, rank


def test_score_is_zero_for_stable_tests():
    assert flakiness_score(5, 0) == 0.0
    assert flakiness_score(0, 5) == 0.0
    assert flakiness_score(0, 0) == 0.0


def test_score_peaks_at_even_split():
    assert flakiness_score(5, 5) == pytest.approx(1.0)
    assert flakiness_score(9, 1) == pytest.approx(0.2)


def test_score_rejects_negative_counts():
    with pytest.raises(ValueError):
        flakiness_score(-1, 2)


def test_aggregate_counts_outcomes_and_ignores_skips():
    runs = [
        {"a::test_one": "passed", "a::test_two": "skipped"},
        {"a::test_one": "failed", "a::test_two": "passed"},
        {"a::test_one": "error", "a::test_two": "passed"},
    ]
    stats = aggregate(runs)

    one = stats["a::test_one"]
    assert (one.passes, one.failures, one.skips) == (1, 2, 0)
    assert one.is_flaky

    two = stats["a::test_two"]
    assert (two.passes, two.failures, two.skips) == (2, 0, 1)
    assert not two.is_flaky
    assert two.pass_rate == 1.0


def test_record_rejects_unknown_outcome():
    stats = TestStats(test_id="x")
    with pytest.raises(ValueError):
        stats.record("exploded")


def test_rank_orders_by_score_then_failures_then_id():
    runs = [
        {"b": "passed", "a": "passed", "c": "passed", "d": "passed"},
        {"b": "failed", "a": "failed", "c": "passed", "d": "passed"},
        {"b": "passed", "a": "passed", "c": "passed", "d": "passed"},
        {"b": "failed", "a": "failed", "c": "failed", "d": "passed"},
    ]
    ranked = rank(aggregate(runs))
    assert [s.test_id for s in ranked] == ["a", "b", "c"]


def test_rank_can_include_stable_tests():
    runs = [{"a": "passed"}, {"a": "passed"}]
    assert rank(aggregate(runs)) == []
    assert [s.test_id for s in rank(aggregate(runs), only_flaky=False)] == ["a"]

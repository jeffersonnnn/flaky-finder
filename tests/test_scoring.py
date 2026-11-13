import pytest

from scoring import (
    TestStats,
    aggregate,
    compute_scores,
    flakiness_score,
    rank,
)


@pytest.mark.parametrize(
    "passes, failures, expected",
    [
        (0, 0, 0.0),
        (10, 0, 0.0),
        (0, 10, 0.0),
        (5, 5, 1.0),
        (3, 1, 0.5),
    ],
)
def test_flakiness_score(passes, failures, expected):
    assert flakiness_score(passes, failures) == pytest.approx(expected)


def test_flakiness_score_rejects_negative():
    with pytest.raises(ValueError):
        flakiness_score(-1, 2)


def test_aggregate_counts_outcomes():
    runs = [
        {"a": "passed", "b": "failed", "c": "skipped"},
        {"a": "passed", "b": "passed", "c": "skipped"},
        {"a": "error", "b": "passed"},
    ]
    stats = aggregate(runs)

    assert (stats["a"].passes, stats["a"].failures) == (2, 1)
    assert (stats["b"].passes, stats["b"].failures) == (2, 1)
    assert stats["c"].skips == 2
    assert stats["c"].executed == 0
    assert not stats["c"].is_flaky


def test_record_rejects_unknown_outcome():
    stats = TestStats("t")
    with pytest.raises(ValueError):
        stats.record("xpassed-ish")


def test_pass_rate():
    stats = TestStats("t", passes=3, failures=1)
    assert stats.pass_rate == pytest.approx(0.75)
    assert TestStats("empty").pass_rate == 0.0


def test_rank_orders_by_score_then_failures_then_id():
    stats = [
        TestStats("stable", passes=10),
        TestStats("z_half", passes=2, failures=2),
        TestStats("a_half", passes=2, failures=2),
        TestStats("big_half", passes=5, failures=5),
        TestStats("mild", passes=9, failures=1),
    ]
    ordered = [s.test_id for s in rank(stats)]
    assert ordered == ["big_half", "a_half", "z_half", "mild", "stable"]


def test_rank_only_flaky_filters_stable_tests():
    stats = [
        TestStats("stable", passes=4),
        TestStats("broken", failures=4),
        TestStats("flaky", passes=1, failures=3),
    ]
    assert [s.test_id for s in rank(stats, only_flaky=True)] == ["flaky"]


def test_compute_scores_wrapper():
    runs = [{"a": "passed", "b": "passed"}, {"a": "failed", "b": "passed"}]
    assert compute_scores(runs) == {"a": pytest.approx(1.0), "b": 0.0}

import pytest

from scoring import (
    ERROR,
    FAILED,
    PASSED,
    SKIPPED,
    TestScore,
    aggregate_outcomes,
    flaky_only,
    flakiness_score,
    rank_tests,
    score_tests,
)


@pytest.mark.parametrize(
    "passed, failed, expected",
    [
        (0, 0, 0.0),
        (5, 0, 0.0),
        (0, 5, 0.0),
        (5, 5, 1.0),
        (9, 1, 0.2),
        (1, 3, 0.5),
    ],
)
def test_flakiness_score(passed, failed, expected):
    assert flakiness_score(passed, failed) == expected


def test_flakiness_score_rejects_negative_counts():
    with pytest.raises(ValueError):
        flakiness_score(-1, 2)


def test_aggregate_outcomes_merges_runs():
    runs = [
        {"a": PASSED, "b": FAILED},
        {"a": PASSED, "b": PASSED},
        {"a": FAILED},
    ]
    assert aggregate_outcomes(runs) == {
        "a": [PASSED, PASSED, FAILED],
        "b": [FAILED, PASSED],
    }


def test_score_tests_counts_errors_as_failures_and_tracks_skips():
    history = {"t": [PASSED, ERROR, SKIPPED, FAILED]}
    (score,) = score_tests(history)
    assert score == TestScore("t", passed=1, failed=2, skipped=1)
    assert score.runs == 4
    assert score.executed == 3
    assert score.pass_rate == pytest.approx(0.3333)
    assert score.is_flaky


def test_score_tests_rejects_unknown_outcome():
    with pytest.raises(ValueError, match="unknown outcome"):
        score_tests({"t": ["exploded"]})


def test_rank_tests_orders_by_score_then_failures_then_id():
    scores = [
        TestScore("stable", passed=4),
        TestScore("b", passed=2, failed=2),
        TestScore("a", passed=2, failed=2),
        TestScore("mostly", passed=3, failed=1),
    ]
    ranked = [s.test_id for s in rank_tests(scores)]
    assert ranked == ["a", "b", "mostly", "stable"]


def test_flaky_only_filters_deterministic_tests():
    scores = [
        TestScore("always_pass", passed=3),
        TestScore("always_fail", failed=3),
        TestScore("flaky", passed=1, failed=2),
    ]
    assert [s.test_id for s in flaky_only(scores)] == ["flaky"]


def test_to_dict_is_json_friendly():
    data = TestScore("t", passed=1, failed=1).to_dict()
    assert data == {
        "test_id": "t",
        "passed": 1,
        "failed": 1,
        "skipped": 0,
        "runs": 2,
        "pass_rate": 0.5,
        "score": 1.0,
        "flaky": True,
    }

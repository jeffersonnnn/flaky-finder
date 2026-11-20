import pytest

from scoring import (
    ScoredTest,
    flakiness_score,
    rank_tests,
    score_test,
)


@pytest.mark.parametrize(
    "passes, failures, expected",
    [
        (0, 0, 0.0),
        (10, 0, 0.0),
        (0, 10, 0.0),
        (5, 5, 1.0),
        (9, 1, 0.2),
        (1, 3, 0.5),
    ],
)
def test_flakiness_score(passes, failures, expected):
    assert flakiness_score(passes, failures) == pytest.approx(expected)


def test_flakiness_score_rejects_negative_counts():
    with pytest.raises(ValueError):
        flakiness_score(-1, 2)


def test_score_test_counts_errors_as_failures_and_ignores_skips():
    result = score_test("t::a", ["passed", "error", "FAILED", "skipped"])

    assert result == ScoredTest("t::a", passes=1, failures=2, skips=1)
    assert result.runs == 3
    assert result.is_flaky


def test_score_test_rejects_unknown_outcome():
    with pytest.raises(ValueError):
        score_test("t::a", ["passed", "exploded"])


def test_all_skipped_is_not_flaky():
    result = score_test("t::skip", ["skipped", "skipped"])

    assert result.score == 0.0
    assert result.pass_rate == 0.0
    assert not result.is_flaky


def test_rank_tests_orders_by_score_then_failures_then_name():
    outcomes = {
        "t::stable": ["passed"] * 4,
        "t::b": ["passed", "failed", "passed", "failed"],
        "t::a": ["failed", "passed", "failed", "passed"],
        "t::mostly_fails": ["failed", "failed", "failed", "passed"],
        "t::mostly_passes": ["passed", "passed", "passed", "failed"],
    }

    ranked = [s.test_id for s in rank_tests(outcomes)]

    assert ranked == [
        "t::a",
        "t::b",
        "t::mostly_fails",
        "t::mostly_passes",
        "t::stable",
    ]


def test_rank_tests_filters_by_min_score():
    outcomes = {
        "t::stable": ["passed"] * 3,
        "t::flaky": ["passed", "failed"],
    }

    ranked = rank_tests(outcomes, min_score=0.1)

    assert [s.test_id for s in ranked] == ["t::flaky"]


def test_rank_tests_validates_min_score():
    with pytest.raises(ValueError):
        rank_tests({}, min_score=1.5)


def test_to_dict_includes_derived_fields():
    data = ScoredTest("t::x", passes=3, failures=1).to_dict()

    assert data == {
        "test_id": "t::x",
        "passes": 3,
        "failures": 1,
        "skips": 0,
        "runs": 4,
        "pass_rate": 0.75,
        "score": 0.5,
    }

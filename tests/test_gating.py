import argparse
from dataclasses import dataclass

import pytest

from gating import (
    EXIT_FLAKY,
    EXIT_OK,
    ThresholdPolicy,
    Violation,
    evaluate_gate,
    parse_threshold,
)


@dataclass
class FakeScore:
    test_id: str
    score: float


def test_all_stable_tests_pass_gate():
    result = evaluate_gate({"a": 0.0, "b": 0.0})

    assert result.passed
    assert result.violations == []
    assert result.exit_code == EXIT_OK


def test_default_policy_fails_on_any_flaky_test():
    result = evaluate_gate({"a": 0.0, "b": 0.1})

    assert not result.passed
    assert result.violations == [Violation("b", 0.1)]
    assert result.exit_code == EXIT_FLAKY


def test_score_equal_to_threshold_is_not_a_violation():
    policy = ThresholdPolicy(max_score=0.25)

    result = evaluate_gate({"a": 0.25}, policy)

    assert result.passed
    assert result.violations == []


def test_max_flaky_tests_allows_some_violations():
    policy = ThresholdPolicy(max_score=0.1, max_flaky_tests=2)

    result = evaluate_gate({"a": 0.5, "b": 0.3, "c": 0.05}, policy)

    assert result.passed
    assert len(result.violations) == 2


def test_exceeding_max_flaky_tests_fails():
    policy = ThresholdPolicy(max_score=0.1, max_flaky_tests=1)

    result = evaluate_gate({"a": 0.5, "b": 0.3}, policy)

    assert not result.passed
    assert result.exit_code == EXIT_FLAKY


def test_violations_sorted_by_score_then_id():
    result = evaluate_gate({"z": 0.4, "a": 0.4, "m": 0.9})

    assert [v.test_id for v in result.violations] == ["m", "a", "z"]


def test_accepts_iterable_of_score_objects():
    scores = [FakeScore("x", 0.0), FakeScore("y", 0.6)]

    result = evaluate_gate(scores, ThresholdPolicy(max_score=0.5))

    assert result.violations == [Violation("y", 0.6)]


def test_rejects_objects_without_required_attributes():
    with pytest.raises(TypeError):
        evaluate_gate([object()])


def test_summary_mentions_status_and_count():
    result = evaluate_gate({"a": 0.5}, ThresholdPolicy(max_score=0.2))

    text = result.summary()

    assert "FAILED" in text
    assert "1 test " in text
    assert "0.20" in text


@pytest.mark.parametrize("max_score", [-0.1, 1.5])
def test_policy_rejects_out_of_range_score(max_score):
    with pytest.raises(ValueError):
        ThresholdPolicy(max_score=max_score)


def test_policy_rejects_negative_max_flaky_tests():
    with pytest.raises(ValueError):
        ThresholdPolicy(max_flaky_tests=-1)


@pytest.mark.parametrize(
    "raw, expected",
    [("0.2", 0.2), ("20%", 0.2), (" 0 ", 0.0), ("100%", 1.0), ("1", 1.0)],
)
def test_parse_threshold_valid_values(raw, expected):
    assert parse_threshold(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["abc", "150%", "-0.1", "1.01", "%"])
def test_parse_threshold_invalid_values(raw):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_threshold(raw)

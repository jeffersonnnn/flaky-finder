"""Threshold gating for CI pipelines.

This module turns a set of per-test flakiness scores into a pass/fail
decision and a process exit code. It is intentionally independent of how
scores are computed so it can be reused with any scoring strategy.

A score is expected to be a float in the inclusive range ``[0.0, 1.0]``
where ``0.0`` means fully stable and higher values mean more flaky.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Any, Iterable, List, Mapping, Optional, Tuple, Union

EXIT_OK = 0
EXIT_FLAKY = 3

ScoreSource = Union[Mapping[str, float], Iterable[Any]]


@dataclass(frozen=True)
class ThresholdPolicy:
    """Configurable limits that decide whether a run should fail CI.

    Attributes:
        max_score: Highest flakiness score a single test may have before
            it counts as a violation. A test whose score is strictly
            greater than this value violates the policy.
        max_flaky_tests: Number of violating tests tolerated before the
            gate fails. Defaults to ``0``, meaning any violation fails.
    """

    max_score: float = 0.0
    max_flaky_tests: int = 0

    def __post_init__(self) -> None:
        if not 0.0 <= self.max_score <= 1.0:
            raise ValueError(
                f"max_score must be between 0.0 and 1.0, got {self.max_score!r}"
            )
        if self.max_flaky_tests < 0:
            raise ValueError(
                "max_flaky_tests must be non-negative, "
                f"got {self.max_flaky_tests!r}"
            )


@dataclass(frozen=True)
class Violation:
    """A single test that exceeded the allowed flakiness score."""

    test_id: str
    score: float


@dataclass(frozen=True)
class GateResult:
    """Outcome of evaluating scores against a :class:`ThresholdPolicy`."""

    passed: bool
    policy: ThresholdPolicy
    violations: List[Violation] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return EXIT_OK if self.passed else EXIT_FLAKY

    def summary(self) -> str:
        """Return a one-line, human-readable description of the result."""
        count = len(self.violations)
        noun = "test" if count == 1 else "tests"
        status = "PASSED" if self.passed else "FAILED"
        return (
            f"Flakiness gate {status}: {count} {noun} above score "
            f"{self.policy.max_score:.2f} "
            f"(allowed: {self.policy.max_flaky_tests})"
        )


def _iter_scores(source: ScoreSource) -> Iterable[Tuple[str, float]]:
    """Normalise supported score containers into ``(test_id, score)`` pairs.

    Accepts either a mapping of test id to score, or an iterable of objects
    exposing ``test_id`` and ``score`` attributes.
    """
    if isinstance(source, Mapping):
        for test_id, score in source.items():
            yield str(test_id), float(score)
        return

    for item in source:
        try:
            test_id = getattr(item, "test_id")
            score = getattr(item, "score")
        except AttributeError as exc:
            raise TypeError(
                "score entries must expose 'test_id' and 'score' attributes"
            ) from exc
        yield str(test_id), float(score)


def evaluate_gate(
    scores: ScoreSource, policy: Optional[ThresholdPolicy] = None
) -> GateResult:
    """Evaluate flakiness scores against a threshold policy.

    Violations are returned sorted by descending score, then by test id,
    so output is deterministic and the worst offenders come first.
    """
    policy = policy or ThresholdPolicy()

    violations = [
        Violation(test_id=test_id, score=score)
        for test_id, score in _iter_scores(scores)
        if score > policy.max_score
    ]
    violations.sort(key=lambda v: (-v.score, v.test_id))

    passed = len(violations) <= policy.max_flaky_tests
    return GateResult(passed=passed, policy=policy, violations=violations)


def parse_threshold(value: str) -> float:
    """Parse a threshold given as a fraction (``0.2``) or percentage (``20%``).

    Designed to be used as an ``argparse`` ``type=`` callable.
    """
    text = value.strip()
    try:
        if text.endswith("%"):
            number = float(text[:-1]) / 100.0
        else:
            number = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid threshold {value!r}: expected a number or percentage"
        ) from exc

    if not 0.0 <= number <= 1.0:
        raise argparse.ArgumentTypeError(
            f"threshold {value!r} must be between 0 and 1 (or 0% and 100%)"
        )
    return number

"""Flakiness scoring for tests observed across multiple pytest runs.

The scoring model is deliberately simple: a test that always passes or
always fails is *stable* (score 0.0), while a test whose outcomes are split
evenly between passing and failing is *maximally flaky* (score 1.0).

Skipped runs carry no signal about stability and are excluded from the
calculation, though they are still tracked for reporting purposes.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable, List, Mapping

PASSED = "passed"
FAILED = "failed"
ERROR = "error"
SKIPPED = "skipped"

FAILING_OUTCOMES = frozenset({FAILED, ERROR})
KNOWN_OUTCOMES = frozenset({PASSED, SKIPPED}) | FAILING_OUTCOMES

_SCORE_PRECISION = 4


def flakiness_score(passes: int, failures: int) -> float:
    """Return a flakiness score in the range ``[0.0, 1.0]``.

    The score is twice the share of the minority outcome, so a 50/50 split
    yields 1.0 and a test that never changes outcome yields 0.0.
    """
    if passes < 0 or failures < 0:
        raise ValueError("pass and failure counts must be non-negative")

    total = passes + failures
    if total == 0:
        return 0.0

    minority = min(passes, failures)
    return round(2 * minority / total, _SCORE_PRECISION)


@dataclass(frozen=True)
class ScoredTest:
    """Aggregated outcome counts and derived score for a single test."""

    test_id: str
    passes: int = 0
    failures: int = 0
    skips: int = 0

    @property
    def runs(self) -> int:
        """Number of runs that produced a pass/fail signal."""
        return self.passes + self.failures

    @property
    def score(self) -> float:
        return flakiness_score(self.passes, self.failures)

    @property
    def pass_rate(self) -> float:
        if self.runs == 0:
            return 0.0
        return round(self.passes / self.runs, _SCORE_PRECISION)

    @property
    def is_flaky(self) -> bool:
        return self.passes > 0 and self.failures > 0

    def to_dict(self) -> dict:
        return {
            "test_id": self.test_id,
            "passes": self.passes,
            "failures": self.failures,
            "skips": self.skips,
            "runs": self.runs,
            "pass_rate": self.pass_rate,
            "score": self.score,
        }


def _normalise(outcome: str) -> str:
    value = outcome.strip().lower()
    if value not in KNOWN_OUTCOMES:
        raise ValueError(f"unknown test outcome: {outcome!r}")
    return value


def score_test(test_id: str, outcomes: Iterable[str]) -> ScoredTest:
    """Build a :class:`ScoredTest` from the raw outcomes of one test."""
    counts = Counter(_normalise(o) for o in outcomes)
    return ScoredTest(
        test_id=test_id,
        passes=counts[PASSED],
        failures=sum(counts[o] for o in FAILING_OUTCOMES),
        skips=counts[SKIPPED],
    )


def _sort_key(item: ScoredTest):
    # Most flaky first, then the test that failed most often, then by name
    # so that the ordering is fully deterministic.
    return (-item.score, -item.failures, item.test_id)


def rank_tests(
    outcomes: Mapping[str, Iterable[str]], min_score: float = 0.0
) -> List[ScoredTest]:
    """Score every test and return them ordered from most to least flaky.

    Tests whose score falls below ``min_score`` are omitted.
    """
    if not 0.0 <= min_score <= 1.0:
        raise ValueError("min_score must be between 0.0 and 1.0")

    scored = (score_test(test_id, results) for test_id, results in outcomes.items())
    return sorted((s for s in scored if s.score >= min_score), key=_sort_key)

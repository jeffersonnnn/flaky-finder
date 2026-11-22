"""Flakiness scoring for aggregated pytest outcomes.

The scoring pipeline has three small, independent steps:

1. ``aggregate_outcomes`` merges per-run outcome mappings into a per-test
   history of outcomes.
2. ``score_tests`` turns that history into ``TestScore`` records.
3. ``rank_tests`` orders the records from most to least unstable.

Each step is a pure function, which keeps them easy to test and lets the
reporting and gating modules reuse them without re-running pytest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Sequence

PASSED = "passed"
FAILED = "failed"
ERROR = "error"
SKIPPED = "skipped"

# Outcomes that count as a failing execution of a test.
FAILING_OUTCOMES = frozenset({FAILED, ERROR})


def flakiness_score(passed: int, failed: int) -> float:
    """Return a score in ``[0.0, 1.0]`` describing how unstable a test is.

    A test that always passes or always fails is deterministic and scores
    ``0.0``. A test that passes exactly half of the time scores ``1.0``.
    Skipped executions are not considered and should be excluded by callers.
    """
    if passed < 0 or failed < 0:
        raise ValueError("pass and fail counts must be non-negative")
    total = passed + failed
    if total == 0 or passed == 0 or failed == 0:
        return 0.0
    return round(2.0 * min(passed, failed) / total, 4)


@dataclass(frozen=True)
class TestScore:
    """Aggregated statistics and flakiness score for a single test."""

    __test__ = False  # prevent pytest from collecting this class

    test_id: str
    passed: int = 0
    failed: int = 0
    skipped: int = 0

    @property
    def runs(self) -> int:
        return self.passed + self.failed + self.skipped

    @property
    def executed(self) -> int:
        return self.passed + self.failed

    @property
    def pass_rate(self) -> float:
        if self.executed == 0:
            return 0.0
        return round(self.passed / self.executed, 4)

    @property
    def score(self) -> float:
        return flakiness_score(self.passed, self.failed)

    @property
    def is_flaky(self) -> bool:
        return self.passed > 0 and self.failed > 0

    def to_dict(self) -> Dict[str, object]:
        return {
            "test_id": self.test_id,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "runs": self.runs,
            "pass_rate": self.pass_rate,
            "score": self.score,
            "flaky": self.is_flaky,
        }


def aggregate_outcomes(
    runs: Iterable[Mapping[str, str]],
) -> Dict[str, List[str]]:
    """Merge per-run ``{test_id: outcome}`` mappings into outcome histories."""
    history: Dict[str, List[str]] = {}
    for run in runs:
        for test_id, outcome in run.items():
            history.setdefault(test_id, []).append(outcome)
    return history


def _score_one(test_id: str, outcomes: Sequence[str]) -> TestScore:
    passed = failed = skipped = 0
    for outcome in outcomes:
        if outcome == PASSED:
            passed += 1
        elif outcome in FAILING_OUTCOMES:
            failed += 1
        elif outcome == SKIPPED:
            skipped += 1
        else:
            raise ValueError(f"unknown outcome {outcome!r} for {test_id}")
    return TestScore(test_id, passed=passed, failed=failed, skipped=skipped)


def score_tests(history: Mapping[str, Sequence[str]]) -> List[TestScore]:
    """Build a ``TestScore`` for every test in ``history``."""
    return [_score_one(test_id, outcomes) for test_id, outcomes in history.items()]


def rank_tests(scores: Iterable[TestScore]) -> List[TestScore]:
    """Sort scores from most to least unstable, with deterministic ties."""
    return sorted(scores, key=lambda s: (-s.score, -s.failed, s.test_id))


def flaky_only(scores: Iterable[TestScore]) -> List[TestScore]:
    """Return only the scores that represent genuinely flaky tests."""
    return [s for s in scores if s.is_flaky]

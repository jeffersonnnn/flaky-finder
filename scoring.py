"""Flakiness scoring for tests observed across multiple pytest runs.

Scoring happens in two clearly separated steps:

1. **Tallying**: every run's per-test outcomes are folded into an
   :class:`OutcomeTally` per test node id.
2. **Scoring**: each tally is converted into a :class:`TestScore` whose
   ``score`` reflects how unstable the test is.

The score is ``2 * min(passed, failed) / (passed + failed)``. It is ``0.0``
for tests that always pass or always fail and ``1.0`` for a test that passes
exactly half of the time. Skipped runs are tracked but never affect the score.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict, Iterable, List, Mapping

PASS_OUTCOMES = frozenset({"passed"})
FAIL_OUTCOMES = frozenset({"failed", "error"})
SKIP_OUTCOMES = frozenset({"skipped"})


def _normalize_outcome(outcome: Any) -> str:
    """Return a lowercase outcome string from a string or result-like object."""
    value = getattr(outcome, "outcome", outcome)
    if value is None:
        return ""
    return str(value).strip().lower()


@dataclass(frozen=True)
class OutcomeTally:
    """Immutable count of outcomes observed for a single test."""

    passed: int = 0
    failed: int = 0
    skipped: int = 0

    @property
    def executed(self) -> int:
        """Number of runs in which the test actually executed."""
        return self.passed + self.failed

    @property
    def total(self) -> int:
        """Number of runs in which the test was seen at all."""
        return self.executed + self.skipped

    def add(self, outcome: Any) -> "OutcomeTally":
        """Return a new tally including ``outcome``.

        Unknown outcomes are ignored so that new JUnit states do not
        silently skew the score.
        """
        name = _normalize_outcome(outcome)
        if name in PASS_OUTCOMES:
            return replace(self, passed=self.passed + 1)
        if name in FAIL_OUTCOMES:
            return replace(self, failed=self.failed + 1)
        if name in SKIP_OUTCOMES:
            return replace(self, skipped=self.skipped + 1)
        return self


@dataclass(frozen=True)
class TestScore:
    """Flakiness score for a single test node id."""

    __test__ = False  # prevent pytest from collecting this class

    nodeid: str
    passed: int
    failed: int
    skipped: int
    score: float

    @property
    def runs(self) -> int:
        return self.passed + self.failed + self.skipped

    @property
    def is_flaky(self) -> bool:
        return self.score > 0.0

    @property
    def pass_rate(self) -> float:
        executed = self.passed + self.failed
        return self.passed / executed if executed else 0.0


def flakiness_score(passed: int, failed: int) -> float:
    """Compute the flakiness score from pass and fail counts."""
    if passed < 0 or failed < 0:
        raise ValueError("passed and failed counts must be non-negative")
    executed = passed + failed
    if executed == 0 or passed == 0 or failed == 0:
        return 0.0
    return round(2 * min(passed, failed) / executed, 4)


def tally_outcomes(runs: Iterable[Mapping[str, Any]]) -> Dict[str, OutcomeTally]:
    """Fold per-run ``{nodeid: outcome}`` mappings into tallies per test."""
    tallies: Dict[str, OutcomeTally] = {}
    for run in runs:
        for nodeid, outcome in run.items():
            tallies[nodeid] = tallies.get(nodeid, OutcomeTally()).add(outcome)
    return tallies


def score_tally(nodeid: str, tally: OutcomeTally) -> TestScore:
    """Convert a single tally into a :class:`TestScore`."""
    return TestScore(
        nodeid=nodeid,
        passed=tally.passed,
        failed=tally.failed,
        skipped=tally.skipped,
        score=flakiness_score(tally.passed, tally.failed),
    )


def rank_scores(scores: Iterable[TestScore]) -> List[TestScore]:
    """Order scores from most to least unstable, deterministically."""
    return sorted(scores, key=lambda s: (-s.score, -s.failed, s.nodeid))


def score_tests(runs: Iterable[Mapping[str, Any]]) -> List[TestScore]:
    """Tally outcomes across ``runs`` and return ranked :class:`TestScore` objects."""
    tallies = tally_outcomes(runs)
    return rank_scores(score_tally(nodeid, tally) for nodeid, tally in tallies.items())


__all__ = [
    "FAIL_OUTCOMES",
    "PASS_OUTCOMES",
    "SKIP_OUTCOMES",
    "OutcomeTally",
    "TestScore",
    "flakiness_score",
    "rank_scores",
    "score_tally",
    "score_tests",
    "tally_outcomes",
]

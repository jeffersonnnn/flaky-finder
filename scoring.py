"""Flakiness scoring for tests collected across multiple pytest runs.

Each run is represented as a mapping of test id to an outcome string
(``"passed"``, ``"failed"``, ``"error"`` or ``"skipped"``). Outcomes are
aggregated per test in a single pass into :class:`TestStats`, which exposes
the pass/fail counts and the derived flakiness score.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping

PASSED = "passed"
FAILED = "failed"
ERROR = "error"
SKIPPED = "skipped"

_FAILING_OUTCOMES = frozenset({FAILED, ERROR})
_KNOWN_OUTCOMES = frozenset({PASSED, FAILED, ERROR, SKIPPED})


def flakiness_score(passes: int, failures: int) -> float:
    """Return a score in ``[0.0, 1.0]`` describing how unstable a test is.

    A test that always passes or always fails is perfectly stable and scores
    ``0.0``. A test that passes exactly half of the time scores ``1.0``.
    """
    if passes < 0 or failures < 0:
        raise ValueError("passes and failures must be non-negative")
    total = passes + failures
    if total == 0:
        return 0.0
    return 2.0 * min(passes, failures) / total


@dataclass
class TestStats:
    """Aggregated outcomes for a single test across all runs."""

    __test__ = False  # prevent pytest from collecting this class

    test_id: str
    passes: int = 0
    failures: int = 0
    skips: int = 0

    def record(self, outcome: str) -> None:
        """Record a single run outcome for this test."""
        if outcome not in _KNOWN_OUTCOMES:
            raise ValueError(f"unknown outcome {outcome!r} for {self.test_id}")
        if outcome == PASSED:
            self.passes += 1
        elif outcome in _FAILING_OUTCOMES:
            self.failures += 1
        else:
            self.skips += 1

    @property
    def executed(self) -> int:
        """Number of runs where the test actually executed (not skipped)."""
        return self.passes + self.failures

    @property
    def pass_rate(self) -> float:
        if self.executed == 0:
            return 0.0
        return self.passes / self.executed

    @property
    def score(self) -> float:
        return flakiness_score(self.passes, self.failures)

    @property
    def is_flaky(self) -> bool:
        return self.passes > 0 and self.failures > 0


def aggregate(runs: Iterable[Mapping[str, str]]) -> Dict[str, TestStats]:
    """Fold per-run outcome mappings into per-test statistics."""
    stats: Dict[str, TestStats] = {}
    for run in runs:
        for test_id, outcome in run.items():
            entry = stats.get(test_id)
            if entry is None:
                entry = stats[test_id] = TestStats(test_id)
            entry.record(outcome)
    return stats


def rank(stats: Iterable[TestStats], only_flaky: bool = False) -> List[TestStats]:
    """Sort tests from most to least unstable.

    Ties are broken by the number of failures (descending) and then by test
    id, so output is deterministic across invocations.
    """
    items = [s for s in stats if s.is_flaky] if only_flaky else list(stats)
    return sorted(items, key=lambda s: (-s.score, -s.failures, s.test_id))


def compute_scores(runs: Iterable[Mapping[str, str]]) -> Dict[str, float]:
    """Return a mapping of test id to flakiness score.

    Kept as a thin convenience wrapper around :func:`aggregate`.
    """
    return {test_id: s.score for test_id, s in aggregate(runs).items()}

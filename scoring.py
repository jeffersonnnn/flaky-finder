"""Flakiness scoring for aggregated pytest results.

A test is considered *flaky* when it both passes and fails across
multiple runs of the same suite. Tests that always pass or always
fail are stable (even if broken) and receive a score of 0.0.

The score is normalised to the range [0.0, 1.0]:

    score = 2 * min(passes, failures) / (passes + failures)

A test failing in exactly half of its runs scores 1.0, the most
unstable possible outcome. Skipped runs are ignored because they
carry no signal about stability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping

PASSED = "passed"
FAILED = "failed"
ERROR = "error"
SKIPPED = "skipped"

_FAILURE_OUTCOMES = frozenset({FAILED, ERROR})
_KNOWN_OUTCOMES = frozenset({PASSED, FAILED, ERROR, SKIPPED})


@dataclass
class TestStats:
    """Aggregated outcome counts for a single test across all runs."""

    __test__ = False  # prevent pytest from collecting this class

    test_id: str
    passes: int = 0
    failures: int = 0
    skips: int = 0
    outcomes: List[str] = field(default_factory=list)

    @property
    def executed(self) -> int:
        """Number of runs in which the test actually executed."""
        return self.passes + self.failures

    @property
    def total(self) -> int:
        return self.executed + self.skips

    @property
    def pass_rate(self) -> float:
        if self.executed == 0:
            return 0.0
        return self.passes / self.executed

    @property
    def is_flaky(self) -> bool:
        return self.passes > 0 and self.failures > 0

    @property
    def score(self) -> float:
        return flakiness_score(self.passes, self.failures)

    def record(self, outcome: str) -> None:
        """Record a single run outcome for this test."""
        normalized = outcome.lower()
        if normalized not in _KNOWN_OUTCOMES:
            raise ValueError(
                f"Unknown outcome {outcome!r} for test {self.test_id!r}"
            )
        self.outcomes.append(normalized)
        if normalized == PASSED:
            self.passes += 1
        elif normalized in _FAILURE_OUTCOMES:
            self.failures += 1
        else:
            self.skips += 1


def flakiness_score(passes: int, failures: int) -> float:
    """Return a normalised flakiness score in the range [0.0, 1.0]."""
    if passes < 0 or failures < 0:
        raise ValueError("passes and failures must be non-negative")
    executed = passes + failures
    if executed == 0:
        return 0.0
    return 2.0 * min(passes, failures) / executed


def aggregate(runs: Iterable[Mapping[str, str]]) -> Dict[str, TestStats]:
    """Aggregate per-run outcome mappings into per-test statistics.

    Each element of ``runs`` maps a test id (e.g. ``module::Class::test``)
    to its outcome string for that run.
    """
    stats: Dict[str, TestStats] = {}
    for run in runs:
        for test_id, outcome in run.items():
            entry = stats.get(test_id)
            if entry is None:
                entry = TestStats(test_id=test_id)
                stats[test_id] = entry
            entry.record(outcome)
    return stats


def rank(stats: Mapping[str, TestStats], only_flaky: bool = True) -> List[TestStats]:
    """Return tests ordered from most to least unstable.

    Ties are broken by failure count (descending) and then test id so the
    ordering is deterministic across invocations.
    """
    candidates = [s for s in stats.values() if s.is_flaky or not only_flaky]
    return sorted(candidates, key=lambda s: (-s.score, -s.failures, s.test_id))

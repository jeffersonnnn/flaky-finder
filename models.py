"""Core data models for flaky-finder.

These structures describe the outcome of a single test in a single run,
and the aggregated statistics for a test across many runs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List


class Outcome(str, Enum):
    """Possible outcomes of a single test execution."""

    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"

    @property
    def is_failure(self) -> bool:
        return self in (Outcome.FAILED, Outcome.ERROR)


@dataclass(frozen=True)
class TestResult:
    """Result of one test case in one pytest run."""

    node_id: str
    outcome: Outcome
    duration: float = 0.0
    run_index: int = 0


@dataclass
class TestStats:
    """Aggregated outcomes for a single test across all runs."""

    node_id: str
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    durations: List[float] = field(default_factory=list)

    def record(self, result: TestResult) -> None:
        if result.outcome is Outcome.SKIPPED:
            self.skipped += 1
        elif result.outcome.is_failure:
            self.failed += 1
        else:
            self.passed += 1
        self.durations.append(result.duration)

    @property
    def executed(self) -> int:
        """Number of runs in which the test actually executed (not skipped)."""
        return self.passed + self.failed

    @property
    def is_flaky(self) -> bool:
        """A test is flaky if it both passed and failed at least once."""
        return self.passed > 0 and self.failed > 0

    @property
    def flakiness(self) -> float:
        """Flakiness score in [0.0, 1.0].

        Peaks at 1.0 when a test passes and fails equally often, and is 0.0
        for tests that are consistently passing or consistently failing.
        """
        if self.executed == 0:
            return 0.0
        minority = min(self.passed, self.failed)
        return (2.0 * minority) / self.executed


def aggregate(results: Iterable[TestResult]) -> Dict[str, TestStats]:
    """Group individual results into per-test statistics."""
    stats: Dict[str, TestStats] = {}
    for result in results:
        entry = stats.get(result.node_id)
        if entry is None:
            entry = TestStats(node_id=result.node_id)
            stats[result.node_id] = entry
        entry.record(result)
    return stats

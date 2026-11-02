"""Core data models shared across flaky-finder modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class Outcome(str, Enum):
    """Possible outcomes for a single test case in one run."""

    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"

    @property
    def is_failure(self) -> bool:
        return self in (Outcome.FAILED, Outcome.ERROR)


@dataclass(frozen=True)
class TestCaseResult:
    """Result of a single test case within a single pytest run."""

    nodeid: str
    outcome: Outcome
    duration: float = 0.0
    message: Optional[str] = None


@dataclass
class RunResult:
    """Aggregated results of one full pytest invocation."""

    run_index: int
    exit_code: int
    results: List[TestCaseResult] = field(default_factory=list)
    seed: Optional[int] = None

    def by_nodeid(self) -> Dict[str, TestCaseResult]:
        return {result.nodeid: result for result in self.results}

    @property
    def failed_count(self) -> int:
        return sum(1 for r in self.results if r.outcome.is_failure)

    @property
    def passed_count(self) -> int:
        return sum(1 for r in self.results if r.outcome is Outcome.PASSED)

    @property
    def total(self) -> int:
        return len(self.results)

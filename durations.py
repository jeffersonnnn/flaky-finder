"""Per-test duration statistics across repeated runs.

A test that always passes can still be a problem if its runtime swings
wildly between runs: those tests often hide races, timeouts waiting to
happen, or reliance on external resources. This module summarises the
durations collected for each test over N runs and flags tests whose
timing is unusually unstable, measured by the coefficient of variation
(standard deviation divided by mean).
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Iterable, List, Mapping, Sequence

__all__ = [
    "DurationStats",
    "compute_duration_stats",
    "find_timing_unstable",
    "format_duration_table",
]


@dataclass(frozen=True)
class DurationStats:
    """Aggregated timing information for a single test."""

    test_id: str
    runs: int
    mean: float
    stdev: float
    minimum: float
    maximum: float

    @property
    def cv(self) -> float:
        """Coefficient of variation; 0.0 when the mean is zero."""
        if self.mean <= 0:
            return 0.0
        return self.stdev / self.mean

    @property
    def spread(self) -> float:
        """Difference between the slowest and fastest observed run."""
        return self.maximum - self.minimum


def _stats_for(test_id: str, durations: Sequence[float]) -> DurationStats:
    values = [float(d) for d in durations]
    for value in values:
        if value < 0:
            raise ValueError(
                f"negative duration {value!r} recorded for test {test_id!r}"
            )
    return DurationStats(
        test_id=test_id,
        runs=len(values),
        mean=statistics.fmean(values),
        stdev=statistics.pstdev(values),
        minimum=min(values),
        maximum=max(values),
    )


def compute_duration_stats(
    durations: Mapping[str, Sequence[float]],
) -> List[DurationStats]:
    """Compute timing statistics for every test with at least one duration.

    Results are sorted from most to least timing-unstable (highest
    coefficient of variation first), with ties broken by test id so the
    output is deterministic.
    """
    stats = [
        _stats_for(test_id, values)
        for test_id, values in durations.items()
        if len(values) > 0
    ]
    stats.sort(key=lambda s: (-s.cv, s.test_id))
    return stats


def find_timing_unstable(
    stats: Iterable[DurationStats],
    cv_threshold: float = 0.5,
    min_runs: int = 2,
) -> List[DurationStats]:
    """Return the tests whose coefficient of variation meets the threshold.

    Tests observed fewer than ``min_runs`` times are ignored, since a
    variance computed from a single sample is meaningless.
    """
    if cv_threshold < 0:
        raise ValueError("cv_threshold must be non-negative")
    if min_runs < 1:
        raise ValueError("min_runs must be at least 1")
    return [s for s in stats if s.runs >= min_runs and s.cv >= cv_threshold]


def format_duration_table(
    stats: Sequence[DurationStats],
    limit: int | None = None,
) -> str:
    """Render duration statistics as a plain-text table."""
    if not stats:
        return "No duration data collected."

    rows = list(stats if limit is None else stats[: max(limit, 0)])
    width = max([len("Test")] + [len(s.test_id) for s in rows])
    header = (
        f"{'Test':<{width}}  {'Runs':>4}  {'Mean(s)':>8}  "
        f"{'Stdev(s)':>8}  {'Spread(s)':>9}  {'CV':>5}"
    )
    lines = [header, "-" * len(header)]
    for s in rows:
        lines.append(
            f"{s.test_id:<{width}}  {s.runs:>4}  {s.mean:>8.3f}  "
            f"{s.stdev:>8.3f}  {s.spread:>9.3f}  {s.cv:>5.2f}"
        )
    return "\n".join(lines)

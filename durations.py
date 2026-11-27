"""Per-test duration statistics aggregated across repeated pytest runs.

Each run yields a collection of test results. We gather the wall-clock time
reported for every test and summarise it so users can spot tests whose
runtime is unstable. Timing variance often accompanies flakiness.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

# Skipped tests report a duration of 0 (or close to it) in JUnit XML. Counting
# them dragged the mean and median down and inflated the spread, so they are
# excluded from the samples entirely.
SKIPPED_OUTCOMES = frozenset({"skipped", "skip"})

_ID_ATTRIBUTES = ("test_id", "nodeid", "name")


@dataclass(frozen=True)
class DurationStats:
    """Summary statistics for a single test's durations."""

    test_id: str
    samples: int
    mean: float
    median: float
    minimum: float
    maximum: float
    stdev: float

    @property
    def spread(self) -> float:
        return self.maximum - self.minimum

    def to_dict(self) -> Dict[str, Any]:
        return {
            "test_id": self.test_id,
            "samples": self.samples,
            "mean": round(self.mean, 6),
            "median": round(self.median, 6),
            "min": round(self.minimum, 6),
            "max": round(self.maximum, 6),
            "stdev": round(self.stdev, 6),
            "spread": round(self.spread, 6),
        }


def _median(values: Sequence[float]) -> float:
    """Return the median of ``values``.

    Previously this returned ``ordered[n // 2]`` unconditionally, which picks
    the upper-middle element for even-length inputs instead of averaging the
    two middle values.
    """
    if not values:
        raise ValueError("median of empty sequence")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _stdev(values: Sequence[float], mean: float) -> float:
    """Population standard deviation; zero for fewer than two samples."""
    if len(values) < 2:
        return 0.0
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return math.sqrt(variance)


def _test_id(result: Any) -> Optional[str]:
    for attr in _ID_ATTRIBUTES:
        value = getattr(result, attr, None)
        if value:
            return str(value)
    return None


def _coerce_duration(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if math.isnan(value) or math.isinf(value) or value < 0:
        return None
    return value


def collect_durations(runs: Iterable[Iterable[Any]]) -> Dict[str, List[float]]:
    """Gather valid duration samples per test across all runs.

    Results without an identifier, skipped results, and results with a
    missing or malformed duration are ignored rather than raising.
    """
    durations: Dict[str, List[float]] = {}
    for run in runs:
        for result in run:
            outcome = str(getattr(result, "outcome", "") or "").lower()
            if outcome in SKIPPED_OUTCOMES:
                continue
            test_id = _test_id(result)
            if test_id is None:
                continue
            value = _coerce_duration(getattr(result, "duration", None))
            if value is None:
                continue
            durations.setdefault(test_id, []).append(value)
    return durations


def summarize_durations(samples: Mapping[str, Sequence[float]]) -> List[DurationStats]:
    """Compute statistics for every test with at least one sample.

    Results are ordered by mean duration (slowest first), then test id for
    deterministic output.
    """
    stats: List[DurationStats] = []
    for test_id, values in samples.items():
        if not values:
            continue
        mean = sum(values) / len(values)
        stats.append(
            DurationStats(
                test_id=test_id,
                samples=len(values),
                mean=mean,
                median=_median(values),
                minimum=min(values),
                maximum=max(values),
                stdev=_stdev(values, mean),
            )
        )
    stats.sort(key=lambda s: (-s.mean, s.test_id))
    return stats


def slowest(stats: Sequence[DurationStats], limit: int = 10) -> List[DurationStats]:
    """Return the ``limit`` slowest tests by mean duration."""
    if limit <= 0:
        return []
    return sorted(stats, key=lambda s: (-s.mean, s.test_id))[:limit]

"""Persistent flakiness history across flaky-finder sessions.

Each invocation of flaky-finder can append a snapshot of per-test flakiness
scores to a JSON Lines file. Over time this history lets us tell whether a
test is getting more or less stable, which is far more actionable than a
single point-in-time score.

The history file format is one JSON object per line::

    {"timestamp": "2024-01-01T12:00:00+00:00", "runs": 10,
     "scores": {"tests/test_a.py::test_x": 0.3}}

Malformed lines are skipped rather than aborting, so a partially written
file (e.g. from an interrupted CI job) never breaks future runs.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Mapping, Optional

DEFAULT_HISTORY_FILE = ".flaky-finder-history.jsonl"

# Score changes smaller than this are treated as noise.
DEFAULT_TREND_TOLERANCE = 0.05

DIRECTION_WORSENING = "worsening"
DIRECTION_IMPROVING = "improving"
DIRECTION_STABLE = "stable"
DIRECTION_NEW = "new"


@dataclass
class HistoryEntry:
    """A single recorded flaky-finder session."""

    timestamp: str
    runs: int
    scores: Dict[str, float] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(
            {"timestamp": self.timestamp, "runs": self.runs, "scores": self.scores},
            sort_keys=True,
        )

    @classmethod
    def from_dict(cls, data: Mapping) -> "HistoryEntry":
        timestamp = data["timestamp"]
        runs = int(data["runs"])
        raw_scores = data.get("scores", {})
        if not isinstance(raw_scores, Mapping):
            raise ValueError("scores must be a mapping")
        scores = {str(k): float(v) for k, v in raw_scores.items()}
        return cls(timestamp=str(timestamp), runs=runs, scores=scores)


@dataclass
class TestTrend:
    """Trend information for one test across recorded sessions."""

    test_id: str
    latest: float
    baseline: Optional[float]
    samples: int
    direction: str

    @property
    def delta(self) -> Optional[float]:
        if self.baseline is None:
            return None
        return self.latest - self.baseline


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def append_entry(
    path: str,
    scores: Mapping[str, float],
    runs: int,
    timestamp: Optional[str] = None,
) -> HistoryEntry:
    """Append a session snapshot to the history file and return it."""
    if runs < 1:
        raise ValueError("runs must be at least 1")
    entry = HistoryEntry(
        timestamp=timestamp or _now_iso(),
        runs=runs,
        scores={str(k): float(v) for k, v in scores.items()},
    )
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(entry.to_json() + "\n")
    return entry


def load_history(path: str) -> List[HistoryEntry]:
    """Load all valid entries from the history file, oldest first.

    A missing file yields an empty history.
    """
    if not os.path.exists(path):
        return []
    entries: List[HistoryEntry] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(HistoryEntry.from_dict(json.loads(line)))
            except (ValueError, KeyError, TypeError):
                continue
    return entries


def prune_history(path: str, keep: int) -> int:
    """Keep only the most recent ``keep`` entries. Returns entries removed."""
    if keep < 0:
        raise ValueError("keep must be non-negative")
    entries = load_history(path)
    if len(entries) <= keep:
        return 0
    retained = entries[len(entries) - keep:] if keep else []
    with open(path, "w", encoding="utf-8") as fh:
        for entry in retained:
            fh.write(entry.to_json() + "\n")
    return len(entries) - len(retained)


def _classify(latest: float, baseline: Optional[float], tolerance: float) -> str:
    if baseline is None:
        return DIRECTION_NEW
    delta = latest - baseline
    if delta > tolerance:
        return DIRECTION_WORSENING
    if delta < -tolerance:
        return DIRECTION_IMPROVING
    return DIRECTION_STABLE


def compute_trends(
    history: Iterable[HistoryEntry],
    window: int = 5,
    tolerance: float = DEFAULT_TREND_TOLERANCE,
) -> Dict[str, TestTrend]:
    """Compare each test's latest score to the mean of its previous scores.

    Only tests present in the most recent entry are reported. The baseline
    is the average over up to ``window`` earlier sessions in which the test
    appeared.
    """
    if window < 1:
        raise ValueError("window must be at least 1")
    entries = list(history)
    if not entries:
        return {}

    latest_entry = entries[-1]
    previous = entries[:-1]
    trends: Dict[str, TestTrend] = {}

    for test_id, latest_score in latest_entry.scores.items():
        past = [e.scores[test_id] for e in previous if test_id in e.scores]
        past = past[-window:]
        baseline = sum(past) / len(past) if past else None
        trends[test_id] = TestTrend(
            test_id=test_id,
            latest=latest_score,
            baseline=baseline,
            samples=len(past) + 1,
            direction=_classify(latest_score, baseline, tolerance),
        )
    return trends


def worsening_tests(trends: Mapping[str, TestTrend]) -> List[TestTrend]:
    """Return worsening tests sorted by largest score increase first."""
    worse = [t for t in trends.values() if t.direction == DIRECTION_WORSENING]
    return sorted(worse, key=lambda t: (-(t.delta or 0.0), t.test_id))

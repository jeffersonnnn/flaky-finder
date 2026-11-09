"""Report generation for flaky-finder.

This module turns per-test flakiness results into human-readable plain-text
tables or machine-readable JSON documents. It intentionally depends only on a
small structural interface (see :class:`ScoredTest`) so it can be fed by the
scoring layer without importing it directly.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Iterable, List, Optional, Protocol, Sequence

SUPPORTED_FORMATS = ("text", "json")


class ScoredTest(Protocol):
    """Structural type for anything that can be rendered in a report."""

    nodeid: str
    passed: int
    failed: int
    score: float


@dataclass(frozen=True)
class ReportEntry:
    """A single row in a flakiness report."""

    nodeid: str
    passed: int
    failed: int
    score: float

    @property
    def runs(self) -> int:
        return self.passed + self.failed

    @property
    def is_flaky(self) -> bool:
        return self.passed > 0 and self.failed > 0

    @classmethod
    def from_scored(cls, item: ScoredTest) -> "ReportEntry":
        return cls(
            nodeid=item.nodeid,
            passed=int(item.passed),
            failed=int(item.failed),
            score=float(item.score),
        )


@dataclass
class Report:
    """An ordered collection of report entries plus run metadata."""

    total_runs: int
    entries: List[ReportEntry] = field(default_factory=list)
    seed: Optional[int] = None

    @classmethod
    def build(
        cls,
        items: Iterable[ScoredTest],
        total_runs: int,
        seed: Optional[int] = None,
        include_stable: bool = False,
    ) -> "Report":
        """Create a report ranked from most to least unstable.

        Ties on score are broken by number of failures, then by node id so
        output is deterministic across invocations.
        """
        entries = [ReportEntry.from_scored(item) for item in items]
        if not include_stable:
            entries = [e for e in entries if e.is_flaky]
        entries.sort(key=lambda e: (-e.score, -e.failed, e.nodeid))
        return cls(total_runs=total_runs, entries=entries, seed=seed)

    @property
    def flaky_count(self) -> int:
        return sum(1 for e in self.entries if e.is_flaky)

    @property
    def max_score(self) -> float:
        return max((e.score for e in self.entries), default=0.0)


def render_text(report: Report) -> str:
    """Render a report as an aligned plain-text table."""
    header_lines = [
        f"flaky-finder report ({report.total_runs} runs"
        + (f", seed={report.seed})" if report.seed is not None else ")"),
        f"flaky tests: {report.flaky_count}",
    ]
    if not report.entries:
        return "\n".join(header_lines + ["", "No flaky tests detected."]) + "\n"

    columns = ("RANK", "SCORE", "PASS", "FAIL", "TEST")
    rows: List[Sequence[str]] = [
        (
            str(index),
            f"{entry.score:.2f}",
            str(entry.passed),
            str(entry.failed),
            entry.nodeid,
        )
        for index, entry in enumerate(report.entries, start=1)
    ]
    widths = [
        max(len(columns[i]), *(len(row[i]) for row in rows))
        for i in range(len(columns) - 1)
    ]

    def fmt(row: Sequence[str]) -> str:
        cells = [row[i].rjust(widths[i]) for i in range(len(widths))]
        return "  ".join(cells + [row[-1]])

    lines = header_lines + ["", fmt(columns)]
    lines.extend(fmt(row) for row in rows)
    return "\n".join(lines) + "\n"


def render_json(report: Report, indent: Optional[int] = 2) -> str:
    """Render a report as a JSON document."""
    payload = {
        "total_runs": report.total_runs,
        "seed": report.seed,
        "flaky_count": report.flaky_count,
        "tests": [
            dict(asdict(entry), runs=entry.runs, flaky=entry.is_flaky)
            for entry in report.entries
        ],
    }
    return json.dumps(payload, indent=indent, sort_keys=False) + "\n"


def render(report: Report, fmt: str = "text") -> str:
    """Render a report in the requested format."""
    if fmt == "text":
        return render_text(report)
    if fmt == "json":
        return render_json(report)
    raise ValueError(
        f"Unsupported report format {fmt!r}; expected one of {SUPPORTED_FORMATS}"
    )

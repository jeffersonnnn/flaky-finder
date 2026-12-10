"""Small helpers for rendering aligned plain-text tables.

The plain-text report is meant to be read in terminals and CI logs, so
columns should line up and very long test node IDs should not push the
rest of a row off screen. These helpers stay dependency-free so the
report can be rendered anywhere flaky-finder runs.
"""

from __future__ import annotations

from typing import Iterable, Optional, Sequence

ELLIPSIS = "\u2026"
COLUMN_GAP = "  "
_VALID_ALIGNMENTS = frozenset("<>^")


def format_percent(value: float, digits: int = 1) -> str:
    """Render a 0..1 ratio as a percentage string, clamping out-of-range input."""
    if digits < 0:
        raise ValueError("digits must be non-negative")
    clamped = min(max(float(value), 0.0), 1.0)
    return f"{clamped * 100:.{digits}f}%"


def truncate(text: str, width: int) -> str:
    """Shorten ``text`` to at most ``width`` characters, marking cuts with an ellipsis."""
    if width < 1:
        raise ValueError("width must be at least 1")
    if len(text) <= width:
        return text
    if width == 1:
        return ELLIPSIS
    return text[: width - 1] + ELLIPSIS


def _normalize_alignment(align: Optional[str], columns: int) -> str:
    if align is None:
        return "<" * columns
    if len(align) != columns:
        raise ValueError(
            f"alignment spec has {len(align)} entries but table has {columns} columns"
        )
    invalid = set(align) - _VALID_ALIGNMENTS
    if invalid:
        raise ValueError(f"invalid alignment characters: {''.join(sorted(invalid))}")
    return align


def format_table(
    headers: Sequence[object],
    rows: Iterable[Sequence[object]],
    align: Optional[str] = None,
    max_width: Optional[int] = None,
) -> str:
    """Render ``headers`` and ``rows`` as an aligned, dash-underlined table.

    ``align`` is a string with one of ``<``, ``>`` or ``^`` per column.
    ``max_width`` caps every column; longer cells are truncated with an
    ellipsis. Trailing whitespace is stripped from each output line.
    """
    header_cells = [str(h) for h in headers]
    columns = len(header_cells)
    if columns == 0:
        raise ValueError("a table needs at least one column")

    body: list[list[str]] = []
    for index, row in enumerate(rows):
        cells = [str(cell) for cell in row]
        if len(cells) != columns:
            raise ValueError(
                f"row {index} has {len(cells)} cells, expected {columns}"
            )
        body.append(cells)

    alignment = _normalize_alignment(align, columns)

    if max_width is not None:
        header_cells = [truncate(cell, max_width) for cell in header_cells]
        body = [[truncate(cell, max_width) for cell in row] for row in body]

    widths = [len(cell) for cell in header_cells]
    for row in body:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def render(cells: Sequence[str]) -> str:
        parts = [
            f"{cell:{alignment[i]}{widths[i]}}" for i, cell in enumerate(cells)
        ]
        return COLUMN_GAP.join(parts).rstrip()

    lines = [render(header_cells), COLUMN_GAP.join("-" * w for w in widths)]
    lines.extend(render(row) for row in body)
    return "\n".join(lines)

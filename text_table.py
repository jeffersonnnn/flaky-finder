"""Minimal plain-text table rendering for flaky-finder reports.

The table renderer is intentionally dependency-free so that the plain-text
report stays readable in CI logs without pulling in a formatting library.
"""

from __future__ import annotations

from typing import Any, Iterable, List, Optional, Sequence

__all__ = ["render_table", "ELLIPSIS", "COLUMN_GAP"]

ELLIPSIS = "\u2026"
COLUMN_GAP = "  "

_VALID_ALIGNMENTS = ("left", "right")


def _stringify(value: Any) -> str:
    """Convert a cell value to its display string."""
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def _is_numeric(value: Any) -> bool:
    """Return True for ints and floats, excluding booleans."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _truncate(text: str, width: Optional[int]) -> str:
    """Shorten ``text`` to ``width`` characters, marking the cut with an ellipsis."""
    if width is None or len(text) <= width:
        return text
    if width <= 1:
        return text[:width]
    return text[: width - 1] + ELLIPSIS


def _infer_alignment(rows: List[List[Any]], column: int) -> str:
    """Right-align a column when every non-empty cell holds a number."""
    values = [row[column] for row in rows if row[column] is not None]
    if values and all(_is_numeric(value) for value in values):
        return "right"
    return "left"


def render_table(
    headers: Sequence[Any],
    rows: Iterable[Sequence[Any]],
    *,
    max_width: Optional[int] = None,
    align: Optional[Sequence[str]] = None,
) -> str:
    """Render ``rows`` under ``headers`` as an aligned plain-text table.

    Args:
        headers: Column titles.
        rows: Row values; each row must have one value per header.
        max_width: Optional per-cell character limit. Longer cells are
            truncated and suffixed with an ellipsis.
        align: Optional explicit alignment per column (``"left"`` or
            ``"right"``). When omitted, numeric columns are right-aligned
            and everything else is left-aligned.

    Returns:
        The rendered table without trailing whitespace on any line.
    """
    if max_width is not None and max_width < 1:
        raise ValueError("max_width must be a positive integer")

    header_cells = [str(header) for header in headers]
    column_count = len(header_cells)
    raw_rows = [list(row) for row in rows]

    for index, row in enumerate(raw_rows):
        if len(row) != column_count:
            raise ValueError(
                f"row {index} has {len(row)} cells, expected {column_count}"
            )

    if align is None:
        alignments = [_infer_alignment(raw_rows, col) for col in range(column_count)]
    else:
        alignments = list(align)
        if len(alignments) != column_count:
            raise ValueError(
                f"align has {len(alignments)} entries, expected {column_count}"
            )
        for value in alignments:
            if value not in _VALID_ALIGNMENTS:
                raise ValueError(f"invalid alignment {value!r}")

    header_cells = [_truncate(cell, max_width) for cell in header_cells]
    body = [
        [_truncate(_stringify(value), max_width) for value in row] for row in raw_rows
    ]

    widths = [
        max([len(header_cells[col])] + [len(row[col]) for row in body])
        for col in range(column_count)
    ]

    def format_row(cells: Sequence[str]) -> str:
        parts = []
        for cell, width, alignment in zip(cells, widths, alignments):
            parts.append(cell.rjust(width) if alignment == "right" else cell.ljust(width))
        return COLUMN_GAP.join(parts).rstrip()

    separator = COLUMN_GAP.join("-" * width for width in widths)
    lines = [format_row(header_cells), separator]
    lines.extend(format_row(row) for row in body)
    return "\n".join(lines)

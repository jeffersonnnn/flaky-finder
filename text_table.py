"""Minimal fixed-width text table rendering for plain-text reports.

The plain-text reporter builds rows from per-test statistics, and some
columns (failure signature, last error) are optional. Previously a row with
fewer cells than there were headers raised ``IndexError`` while computing
column widths, ``None`` values were rendered literally as ``"None"``, and
multi-line failure messages broke the table layout. This module normalizes
every row before measuring so the output is always rectangular.
"""

from __future__ import annotations

from typing import Any, Iterable, List, Optional, Sequence

LEFT = "<"
RIGHT = ">"
_VALID_ALIGN = {LEFT, RIGHT}


def _cell_to_str(value: Any) -> str:
    """Convert a cell value to a single-line string."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:.2f}"
    text = str(value)
    # Collapse embedded newlines/tabs so a multi-line traceback snippet does
    # not split a logical row across several physical lines.
    return " ".join(text.replace("\t", " ").split())


def _normalize_rows(
    rows: Iterable[Sequence[Any]], width: int
) -> List[List[str]]:
    normalized: List[List[str]] = []
    for index, row in enumerate(rows):
        cells = [_cell_to_str(value) for value in row]
        if len(cells) > width:
            raise ValueError(
                f"row {index} has {len(cells)} cells but only {width} headers"
            )
        cells.extend([""] * (width - len(cells)))
        normalized.append(cells)
    return normalized


def _resolve_align(align: Optional[Sequence[str]], width: int) -> List[str]:
    if align is None:
        return [LEFT] * width
    resolved = list(align)
    for value in resolved:
        if value not in _VALID_ALIGN:
            raise ValueError(f"invalid alignment {value!r}; use '<' or '>'")
    if len(resolved) > width:
        raise ValueError("more alignment specifiers than columns")
    resolved.extend([LEFT] * (width - len(resolved)))
    return resolved


def render_table(
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
    align: Optional[Sequence[str]] = None,
    padding: int = 2,
) -> str:
    """Render ``headers`` and ``rows`` as a fixed-width text table.

    Rows shorter than ``headers`` are padded with empty cells. Rows longer
    than ``headers`` raise ``ValueError`` because the extra data would be
    silently dropped otherwise.
    """
    if padding < 0:
        raise ValueError("padding must be non-negative")
    header_cells = [_cell_to_str(h) for h in headers]
    width = len(header_cells)
    if width == 0:
        return ""

    body = _normalize_rows(rows, width)
    alignment = _resolve_align(align, width)

    col_widths = [len(h) for h in header_cells]
    for cells in body:
        for i, cell in enumerate(cells):
            if len(cell) > col_widths[i]:
                col_widths[i] = len(cell)

    gap = " " * padding

    def fmt(cells: Sequence[str]) -> str:
        parts = [
            f"{cell:{alignment[i]}{col_widths[i]}}" for i, cell in enumerate(cells)
        ]
        return gap.join(parts).rstrip()

    separator = gap.join("-" * w for w in col_widths)
    lines = [fmt(header_cells), separator]
    lines.extend(fmt(cells) for cells in body)
    return "\n".join(lines)

"""Quarantine list management for flaky tests.

A quarantine file is a plain-text file with one pytest node ID per line.
Blank lines and lines starting with ``#`` are ignored. The file is intended
to be checked into a repository so that known-flaky tests can be deselected
in CI until they are fixed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Mapping, Set, Union

PathLike = Union[str, Path]

QUARANTINE_HEADER = (
    "# flaky-finder quarantine list\n"
    "# One pytest node ID per line. Lines starting with '#' are ignored.\n"
)


def select_quarantined(scores: Mapping[str, float], threshold: float) -> List[str]:
    """Return node IDs whose flakiness score is at or above ``threshold``.

    Results are ordered by descending score, then alphabetically by node ID
    so the output is deterministic.
    """
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(f"threshold must be between 0 and 1, got {threshold!r}")

    selected = [
        (node_id, score)
        for node_id, score in scores.items()
        if score > 0.0 and score >= threshold
    ]
    selected.sort(key=lambda item: (-item[1], item[0]))
    return [node_id for node_id, _ in selected]


def load_quarantine(path: PathLike) -> Set[str]:
    """Load node IDs from a quarantine file.

    A missing file is treated as an empty quarantine list.
    """
    file_path = Path(path)
    if not file_path.exists():
        return set()

    node_ids: Set[str] = set()
    for raw_line in file_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        node_ids.add(line)
    return node_ids


def write_quarantine(
    path: PathLike,
    node_ids: Iterable[str],
    merge: bool = True,
) -> List[str]:
    """Write node IDs to a quarantine file.

    When ``merge`` is true, IDs already present in the file are kept.
    Returns the sorted list of node IDs that were written.
    """
    file_path = Path(path)
    combined: Set[str] = {node_id.strip() for node_id in node_ids if node_id.strip()}
    if merge:
        combined |= load_quarantine(file_path)

    ordered = sorted(combined)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(f"{node_id}\n" for node_id in ordered)
    file_path.write_text(QUARANTINE_HEADER + body, encoding="utf-8")
    return ordered


def to_deselect_args(node_ids: Iterable[str]) -> List[str]:
    """Convert node IDs into pytest ``--deselect`` command-line arguments."""
    args: List[str] = []
    for node_id in sorted(set(node_ids)):
        args.extend(["--deselect", node_id])
    return args

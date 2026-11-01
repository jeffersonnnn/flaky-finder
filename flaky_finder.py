"""flaky-finder: rerun your pytest suite to detect and rank flaky tests."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional, Sequence

from models import Outcome, TestResult, TestStats, aggregate

__version__ = "0.1.0"

__all__ = [
    "Outcome",
    "TestResult",
    "TestStats",
    "aggregate",
    "build_parser",
    "main",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flaky-finder",
        description="Rerun a pytest suite multiple times to detect flaky tests.",
    )
    parser.add_argument(
        "-n",
        "--runs",
        type=int,
        default=5,
        help="number of times to run the test suite (default: 5)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "pytest_args",
        nargs=argparse.REMAINDER,
        help="extra arguments passed through to pytest (use -- to separate)",
    )
    return parser


def _clean_pytest_args(args: List[str]) -> List[str]:
    if args and args[0] == "--":
        return args[1:]
    return args


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.runs < 1:
        parser.error("--runs must be at least 1")

    pytest_args = _clean_pytest_args(list(args.pytest_args))
    print(
        f"flaky-finder: would run pytest {args.runs} time(s) "
        f"with args {pytest_args!r} (runner not implemented yet)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

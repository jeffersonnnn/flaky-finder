#!/usr/bin/env python3
"""flaky-finder: rerun a pytest suite N times and rank flaky tests.

This module serves two roles:

1. A CLI (``main``) that runs pytest repeatedly via subprocess, parses the
   JUnit XML produced by each run and reports unstable tests.
2. A tiny pytest plugin (``pytest_collection_modifyitems``) that shuffles the
   collected test order when the FLAKY_FINDER_SEED environment variable is set.
   The CLI loads it into each pytest run with ``-p flaky_finder``.
"""

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

__version__ = "0.1.0"

SEED_ENV = "FLAKY_FINDER_SEED"

EXIT_OK = 0
EXIT_FLAKY = 1
EXIT_ERROR = 2

# pytest exit codes that mean the run itself completed (tests passed or failed).
PYTEST_COMPLETED_CODES = {0, 1}


# ---------------------------------------------------------------------------
# pytest plugin hook (only active when loaded with -p flaky_finder)
# ---------------------------------------------------------------------------

def pytest_collection_modifyitems(session, config, items):
    """Shuffle collected tests deterministically when a seed is provided."""
    seed = os.environ.get(SEED_ENV)
    if seed is None:
        return
    random.Random(int(seed)).shuffle(items)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class TestStats:
    """Aggregated outcomes for one test across all runs."""

    nodeid: str
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    failed_runs: List[int] = field(default_factory=list)

    @property
    def executed(self) -> int:
        return self.passed + self.failed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.executed if self.executed else 0.0

    @property
    def score(self) -> float:
        """Flakiness score in [0, 1]: 0 = consistent, 1 = 50/50 pass/fail."""
        if not self.executed:
            return 0.0
        return 2.0 * min(self.passed, self.failed) / self.executed

    @property
    def is_flaky(self) -> bool:
        return self.passed > 0 and self.failed > 0

    @property
    def always_fails(self) -> bool:
        return self.failed > 0 and self.passed == 0

    def to_dict(self) -> dict:
        return {
            "nodeid": self.nodeid,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "pass_rate": round(self.pass_rate, 4),
            "score": round(self.score, 4),
            "failed_runs": self.failed_runs,
        }


@dataclass
class RunInfo:
    """Metadata about a single pytest invocation."""

    index: int
    returncode: int
    duration: float
    seed: Optional[int]
    tests: int


# ---------------------------------------------------------------------------
# Running pytest and parsing results
# ---------------------------------------------------------------------------

def build_pytest_command(pytest_args: List[str], xml_path: str, shuffle: bool) -> List[str]:
    cmd = [sys.executable, "-m", "pytest", "-q", f"--junitxml={xml_path}"]
    if shuffle:
        cmd += ["-p", "flaky_finder"]
    return cmd + pytest_args


def run_pytest(
    pytest_args: List[str],
    xml_path: str,
    seed: Optional[int],
    verbose: bool,
    timeout: Optional[float],
) -> int:
    """Run pytest once and return its exit code."""
    env = os.environ.copy()
    env.pop(SEED_ENV, None)
    if seed is not None:
        env[SEED_ENV] = str(seed)
        # Make sure the plugin module is importable from the pytest subprocess.
        here = os.path.dirname(os.path.abspath(__file__))
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = here + (os.pathsep + existing if existing else "")

    cmd = build_pytest_command(pytest_args, xml_path, shuffle=seed is not None)
    output = None if verbose else subprocess.DEVNULL
    try:
        proc = subprocess.run(cmd, env=env, stdout=output, stderr=output, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"  warning: pytest run timed out after {timeout}s", file=sys.stderr)
        return -1
    return proc.returncode


def parse_junit_xml(path: str) -> List[Tuple[str, str]]:
    """Return (nodeid, outcome) pairs, where outcome is passed/failed/skipped."""
    tree = ET.parse(path)
    results = []
    for case in tree.getroot().iter("testcase"):
        classname = case.get("classname", "")
        name = case.get("name", "")
        nodeid = f"{classname}::{name}" if classname else name
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:
            outcome = "skipped"
        else:
            outcome = "passed"
        results.append((nodeid, outcome))
    return results


def collect_results(args: argparse.Namespace) -> Tuple[Dict[str, TestStats], List[RunInfo]]:
    """Run pytest args.runs times and aggregate outcomes per test."""
    stats: Dict[str, TestStats] = {}
    runs: List[RunInfo] = []

    with tempfile.TemporaryDirectory(prefix="flaky-finder-") as tmp:
        for i in range(args.runs):
            seed = args.seed + i if args.shuffle else None
            xml_path = os.path.join(tmp, f"run-{i}.xml")
            label = f"[run {i + 1}/{args.runs}]" + (f" seed={seed}" if seed is not None else "")
            print(label, file=sys.stderr, flush=True)

            start = time.monotonic()
            code = run_pytest(args.pytest_args, xml_path, seed, args.verbose, args.timeout)
            duration = time.monotonic() - start

            if code not in PYTEST_COMPLETED_CODES:
                print(f"  warning: pytest exited with code {code}", file=sys.stderr)

            results: List[Tuple[str, str]] = []
            if os.path.exists(xml_path):
                try:
                    results = parse_junit_xml(xml_path)
                except ET.ParseError as exc:
                    print(f"  warning: could not parse JUnit XML: {exc}", file=sys.stderr)
            else:
                print("  warning: no JUnit XML produced for this run", file=sys.stderr)

            for nodeid, outcome in results:
                entry = stats.setdefault(nodeid, TestStats(nodeid))
                if outcome == "passed":
                    entry.passed += 1
                elif outcome == "failed":
                    entry.failed += 1
                    entry.failed_runs.append(i + 1)
                else:
                    entry.skipped += 1

            runs.append(RunInfo(i + 1, code, round(duration, 3), seed, len(results)))

    return stats, runs


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def rank(stats: Dict[str, TestStats]) -> Tuple[List[TestStats], List[TestStats]]:
    """Return (flaky tests sorted by score, consistently failing tests)."""
    flaky = sorted(
        (s for s in stats.values() if s.is_flaky),
        key=lambda s: (-s.score, s.nodeid),
    )
    broken = sorted((s for s in stats.values() if s.always_fails), key=lambda s: s.nodeid)
    return flaky, broken


def render_text(stats, runs, flaky, broken, args, exceeded) -> str:
    lines = [
        "flaky-finder report",
        "=" * 60,
        f"Runs: {len(runs)}    Unique tests: {len(stats)}    Threshold: {args.threshold}",
    ]
    if args.shuffle:
        lines.append(f"Shuffle base seed: {args.seed}")
    lines.append("")

    if flaky:
        lines.append(f"Flaky tests ({len(flaky)}), most unstable first:")
        lines.append(f"  {'SCORE':>5}  {'PASS':>4}  {'FAIL':>4}  TEST")
        for s in flaky[: args.top]:
            marker = "!" if s.score > args.threshold else " "
            lines.append(f"{marker} {s.score:5.2f}  {s.passed:4d}  {s.failed:4d}  {s.nodeid}")
            lines.append(f"{'':22}failed in runs: {', '.join(map(str, s.failed_runs))}")
        if len(flaky) > args.top:
            lines.append(f"  ... and {len(flaky) - args.top} more")
    else:
        lines.append("No flaky tests detected.")

    if broken:
        lines.append("")
        lines.append(f"Consistently failing tests ({len(broken)}), not flaky but broken:")
        for s in broken:
            lines.append(f"  {s.nodeid}")

    lines.append("")
    lines.append("RESULT: FAIL (flakiness threshold exceeded)" if exceeded else "RESULT: OK")
    return "\n".join(lines) + "\n"


def render_json(stats, runs, flaky, broken, args, exceeded) -> str:
    report = {
        "version": __version__,
        "runs": len(runs),
        "unique_tests": len(stats),
        "threshold": args.threshold,
        "shuffle": args.shuffle,
        "seed": args.seed if args.shuffle else None,
        "threshold_exceeded": exceeded,
        "flaky": [s.to_dict() for s in flaky],
        "consistently_failing": [s.to_dict() for s in broken],
        "run_details": [r.__dict__ for r in runs],
    }
    return json.dumps(report, indent=2) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="flaky-finder",
        description="Rerun a pytest suite multiple times and rank flaky tests.",
        epilog="Arguments after '--' are forwarded to pytest, e.g. flaky-finder -n 5 -- tests/ -k api",
    )
    parser.add_argument("-n", "--runs", type=int, default=5, help="number of pytest runs (default: 5)")
    parser.add_argument("--shuffle", action="store_true", help="randomize test order on each run")
    parser.add_argument("--seed", type=int, help="base seed for --shuffle (run i uses seed+i)")
    parser.add_argument(
        "--threshold", type=float, default=0.0,
        help="exit 1 if any test's flakiness score exceeds this value (default: 0.0)",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text", help="report format")
    parser.add_argument("-o", "--output", help="write the report to this file instead of stdout")
    parser.add_argument("--top", type=int, default=20, help="max flaky tests listed in text report")
    parser.add_argument("--timeout", type=float, help="per-run timeout in seconds")
    parser.add_argument("-v", "--verbose", action="store_true", help="show pytest output")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("pytest_args", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)

    args = parser.parse_args(argv)
    if args.pytest_args and args.pytest_args[0] == "--":
        args.pytest_args = args.pytest_args[1:]
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if not 0.0 <= args.threshold <= 1.0:
        parser.error("--threshold must be between 0.0 and 1.0")
    if args.seed is not None and not args.shuffle:
        parser.error("--seed requires --shuffle")
    if args.shuffle and args.seed is None:
        args.seed = random.randrange(1, 2**31)
    return args


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.shuffle:
        print(f"Shuffling enabled, base seed = {args.seed}", file=sys.stderr)

    stats, runs = collect_results(args)
    if not stats:
        print("error: no test results were collected; check your pytest arguments", file=sys.stderr)
        return EXIT_ERROR

    flaky, broken = rank(stats)
    exceeded = any(s.score > args.threshold for s in flaky)

    renderer = render_json if args.format == "json" else render_text
    report = renderer(stats, runs, flaky, broken, args, exceeded)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"Report written to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(report)

    return EXIT_FLAKY if exceeded else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())

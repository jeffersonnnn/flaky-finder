"""Execute pytest repeatedly via subprocess and collect per-run JUnit results."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from junit_parser import parse_junit_xml

# pytest exit codes that still mean "tests ran and produced a report".
# 0 = all passed, 1 = some tests failed.
USABLE_EXIT_CODES = frozenset({0, 1})

PYTEST_EXIT_DESCRIPTIONS = {
    2: "test execution was interrupted",
    3: "internal error in pytest",
    4: "pytest command line usage error",
    5: "no tests were collected",
}


@dataclass
class RunConfig:
    """Settings controlling how the suite is executed."""

    runs: int = 5
    pytest_args: Sequence[str] = field(default_factory=list)
    python: str = sys.executable
    cwd: Optional[str] = None
    timeout: Optional[float] = None
    keep_reports: bool = False

    def __post_init__(self) -> None:
        if self.runs < 1:
            raise ValueError("runs must be at least 1")
        if self.timeout is not None and self.timeout <= 0:
            raise ValueError("timeout must be a positive number of seconds")


@dataclass
class RunOutcome:
    """Result of a single pytest invocation."""

    index: int
    returncode: Optional[int]
    duration: float
    results: list = field(default_factory=list)
    xml_path: Optional[str] = None
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        """True if the run produced usable test results."""
        return self.error is None


def build_command(xml_path: str, pytest_args: Sequence[str], python: str) -> List[str]:
    """Build the argv used to invoke pytest for one run."""
    return [
        python,
        "-m",
        "pytest",
        f"--junitxml={xml_path}",
        "-q",
        "-p",
        "no:cacheprovider",
        *pytest_args,
    ]


def run_once(index: int, config: RunConfig, report_dir: str) -> RunOutcome:
    """Run pytest a single time and parse the JUnit XML it produces."""
    xml_path = os.path.join(report_dir, f"run-{index:03d}.xml")
    cmd = build_command(xml_path, config.pytest_args, config.python)

    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=config.cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=config.timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return RunOutcome(
            index=index,
            returncode=None,
            duration=time.monotonic() - start,
            xml_path=xml_path,
            error=f"run timed out after {config.timeout}s",
        )
    except OSError as exc:
        return RunOutcome(
            index=index,
            returncode=None,
            duration=time.monotonic() - start,
            error=f"failed to launch pytest: {exc}",
        )
    duration = time.monotonic() - start

    if proc.returncode not in USABLE_EXIT_CODES:
        reason = PYTEST_EXIT_DESCRIPTIONS.get(
            proc.returncode, f"unexpected exit code {proc.returncode}"
        )
        return RunOutcome(
            index=index,
            returncode=proc.returncode,
            duration=duration,
            xml_path=xml_path,
            error=reason,
        )

    if not Path(xml_path).is_file():
        return RunOutcome(
            index=index,
            returncode=proc.returncode,
            duration=duration,
            error="pytest did not produce a JUnit XML report",
        )

    try:
        results = list(parse_junit_xml(xml_path))
    except Exception as exc:  # malformed XML should not abort the whole session
        return RunOutcome(
            index=index,
            returncode=proc.returncode,
            duration=duration,
            xml_path=xml_path,
            error=f"could not parse JUnit XML: {exc}",
        )

    return RunOutcome(
        index=index,
        returncode=proc.returncode,
        duration=duration,
        results=results,
        xml_path=xml_path,
    )


def run_suite(
    config: RunConfig,
    on_run: Optional[Callable[[RunOutcome], None]] = None,
) -> List[RunOutcome]:
    """Run pytest ``config.runs`` times and return every outcome in order.

    ``on_run`` is invoked after each run completes, which lets the CLI
    print progress without the runner knowing about output formatting.
    """
    outcomes: List[RunOutcome] = []

    if config.keep_reports:
        report_dir = tempfile.mkdtemp(prefix="flaky-finder-")
        for i in range(1, config.runs + 1):
            outcome = run_once(i, config, report_dir)
            outcomes.append(outcome)
            if on_run is not None:
                on_run(outcome)
        return outcomes

    with tempfile.TemporaryDirectory(prefix="flaky-finder-") as report_dir:
        for i in range(1, config.runs + 1):
            outcome = run_once(i, config, report_dir)
            # The XML file is deleted with the directory, so drop the path.
            outcome.xml_path = None
            outcomes.append(outcome)
            if on_run is not None:
                on_run(outcome)
    return outcomes

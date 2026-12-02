# flaky-finder

A lightweight CLI that reruns your pytest suite multiple times to detect and
rank flaky tests.

Flaky tests pass sometimes and fail other times without any change to the
code under test. They erode trust in CI and waste developer time.
`flaky-finder` runs your suite repeatedly, collects JUnit XML from every run,
and tells you which tests are unstable and how unstable they are.

## Features

- Runs pytest N times via `subprocess` and parses the JUnit XML of each run
- Computes a flakiness score per test from its pass/fail ratio
- Optional random test-order shuffling with a reproducible seed to expose
  order-dependent failures
- Plain-text or JSON summary reports ranking the most unstable tests
- Non-zero exit code when flakiness exceeds a configurable threshold, for CI
  gating
- Quarantine list support so known-flaky tests do not block CI
- Run history persisted across invocations to track trends over time
- GitHub Actions workflow annotations for flaky tests
- Per-test duration statistics to spot timing-sensitive tests
- Failure signature grouping to distinguish one root cause from many

## Installation

```bash
pip install flaky-finder
```

Or from a checkout:

```bash
pip install -e .
```

For development (tests, linting):

```bash
pip install -r requirements-dev.txt
```

## Quick start

```bash
# Run the suite 10 times and print a text report
flaky-finder --runs 10

# Target a specific directory and pass extra arguments to pytest
flaky-finder --runs 20 tests/integration -- -x -k 'not slow'
```

Example output:

```
flaky-finder: 10 runs, 142 tests, 3 flaky

Rank  Score  Passed  Failed  Test
   1  0.50       5       5  tests/test_cache.py::test_expiry
   2  0.20       8       2  tests/test_api.py::test_retry_backoff
   3  0.10       9       1  tests/test_db.py::test_concurrent_writes
```

## Scoring

Each test receives a score between `0.0` and `1.0`:

- `0.0` means the test behaved consistently (always passed or always failed).
- Higher values mean the outcome varied more between runs. A test that passes
  in exactly half of the runs has the maximum score.

Tests that fail in every run are reported as **consistently failing**, not
flaky; they are a real bug, not noise. Skipped results are ignored when
computing the ratio.

## Shuffling

Order-dependent failures only appear when tests run in a different order.
Enable shuffling with:

```bash
flaky-finder --runs 10 --shuffle --seed 1234
```

Each run uses a seed derived from the base seed and the run index, so a
failing order can always be reproduced. A seed of `0` is valid and is treated
as an explicit seed rather than "no seed". When `--seed` is omitted a random
base seed is chosen and printed in the report.

## Reports

```bash
# Plain text (default)
flaky-finder --runs 10 --format text

# JSON, written to a file
flaky-finder --runs 10 --format json --output flaky-report.json
```

The JSON report contains the run configuration (runs, seed, threshold), one
entry per test with its counts, score and durations, and the grouped failure
signatures.

## CI gating

```bash
flaky-finder --runs 10 --threshold 0.1
```

Exit codes:

| Code | Meaning                                                   |
|------|-----------------------------------------------------------|
| 0    | No non-quarantined test exceeds the threshold             |
| 1    | At least one test exceeds the flakiness threshold         |
| 2    | Usage or configuration error                              |
| 3    | pytest could not be run or produced no JUnit XML          |

## Quarantine

Known-flaky tests can be listed in a quarantine file, one node id per line.
Blank lines and lines starting with `#` are ignored:

```text
# tracked in ISSUE-412
tests/test_cache.py::test_expiry
```

```bash
flaky-finder --runs 10 --threshold 0.1 --quarantine-file .flaky-quarantine
```

Quarantined tests still appear in the report (marked as quarantined) but do
not affect the exit code. Quarantined tests that turned out stable are listed
so they can be removed from the file.

## History

Pass `--history-file` to append each invocation's results to a JSON file:

```bash
flaky-finder --runs 10 --history-file .flaky-history.json
```

The report then shows whether each flaky test is new, recurring, or
improving compared to previous invocations.

## GitHub Actions annotations

With `--github-annotations`, flaky tests are emitted as `::warning` workflow
commands so they show up inline on pull requests. Messages and file paths are
escaped according to the GitHub workflow command rules.

```yaml
- name: Detect flaky tests
  run: flaky-finder --runs 5 --threshold 0.2 --github-annotations
```

## Durations

Every test's duration is collected across runs. The report includes min,
median and max durations, and highlights tests whose duration varies widely,
which often indicates timing-sensitive code (sleeps, timeouts, races).

## Failure signatures

Failure messages are normalized (memory addresses, temporary paths, numbers
and timestamps are stripped) and grouped into signatures. A flaky test that
always fails the same way is usually a single race; a test with many distinct
signatures may have several independent problems.

## Configuration

Options can also be set in `pyproject.toml`:

```toml
[tool.flaky-finder]
runs = 10
shuffle = true
seed = 1234
threshold = 0.1
format = "text"
quarantine_file = ".flaky-quarantine"
history_file = ".flaky-history.json"
```

Command-line flags always take precedence over values from `pyproject.toml`.

## Project layout

| Module                   | Responsibility                               |
|--------------------------|----------------------------------------------|
| `flaky_finder.py`        | CLI entry point and orchestration            |
| `config.py`              | Argument and `pyproject.toml` handling       |
| `runner.py`              | Invoking pytest via subprocess               |
| `junit_parser.py`        | Parsing JUnit XML into result models         |
| `models.py`              | Shared data classes                          |
| `scoring.py`             | Flakiness score calculation                  |
| `shuffling.py`           | Seeded test-order shuffling                  |
| `reporting.py`           | Text and JSON report rendering               |
| `gating.py`              | Threshold checks and exit codes              |
| `quarantine.py`          | Quarantine file loading and filtering        |
| `history.py`             | Persisting and comparing past results        |
| `github_annotations.py`  | GitHub workflow command output               |
| `durations.py`           | Duration statistics                          |
| `failure_signatures.py`  | Failure message normalization and grouping   |

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

## License

MIT

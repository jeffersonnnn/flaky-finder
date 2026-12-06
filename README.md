# flaky-finder

A lightweight CLI that reruns your pytest suite multiple times to detect and rank flaky tests.

flaky-finder invokes pytest repeatedly in a subprocess, collects the JUnit XML report from every run, and computes a flakiness score for each test. Tests that sometimes pass and sometimes fail are ranked so you can fix the worst offenders first.

## Features

- Runs pytest N times via subprocess and parses JUnit XML results per run
- Calculates a flakiness score for each test based on its pass/fail ratio
- Optional random test-order shuffling with a seed to expose order-dependent failures
- Generates a plain-text or JSON summary report ranking the most unstable tests
- Non-zero exit code when flakiness exceeds a configurable threshold, for CI gating
- Quarantine list support so known-flaky tests do not fail the gate
- Run history persistence to track flakiness trends over time
- GitHub Actions annotations for flaky tests
- Duration statistics to spot tests with unstable runtimes
- Failure signature grouping to tell different failure modes apart

## Installation

```bash
pip install flaky-finder
```

For development:

```bash
pip install -r requirements-dev.txt
```

## Quick start

```bash
# Run the suite 10 times and print a text report
flaky-finder --runs 10

# Pass extra arguments through to pytest
flaky-finder --runs 5 -- tests/unit -x
```

## Usage

```text
flaky-finder [OPTIONS] [-- PYTEST_ARGS...]
```

| Option | Default | Description |
| --- | --- | --- |
| `--runs`, `-n` | `5` | Number of times to run the test suite |
| `--shuffle` | off | Randomize test order on every run |
| `--seed` | random | Seed used for shuffling; printed so runs are reproducible |
| `--format` | `text` | Report format: `text` or `json` |
| `--output`, `-o` | stdout | Write the report to a file |
| `--threshold` | `0.0` | Maximum allowed flakiness score before exiting non-zero |
| `--quarantine-file` | none | File listing test IDs excluded from gating |
| `--history-file` | none | JSON file where run results are appended |
| `--github-annotations` | off | Emit `::warning` annotations for GitHub Actions |
| `--durations` | off | Include per-test duration statistics in the report |
| `--signatures` | off | Group failures by normalized failure signature |

### Shuffling

Order-dependent failures often only appear when tests run in an unexpected order. With `--shuffle`, flaky-finder reorders collected tests on each run. The seed for each run is derived from `--seed`, so a seed of `0` is valid and fully reproducible:

```bash
flaky-finder --runs 20 --shuffle --seed 1234
```

### Scoring

A test's flakiness score is based on how evenly its outcomes are split across runs. A test that always passes or always fails scores `0.0`; a test that passes exactly half the time scores `1.0`. Skipped runs are ignored when computing the ratio.

### Duration statistics

With `--durations`, the report includes the mean, minimum, maximum and standard deviation of each test's runtime. Tests with a single recorded run report a standard deviation of `0.0`. Large variance is a common hint that a test depends on timing, network, or shared resources.

### Failure signatures

With `--signatures`, failure messages are normalized (memory addresses, temporary paths, timestamps and numbers are replaced with placeholders) and grouped. Signatures are listed by frequency, so a test that fails in two different ways shows both modes with their counts. See [docs/failure-signatures.md](docs/failure-signatures.md) for details.

## Reports

Text output example:

```text
flaky-finder: 10 runs, seed=1234

Rank  Score  Pass/Fail  Test
1     0.96   6/4        tests/test_api.py::test_retry_backoff
2     0.47   9/1        tests/test_cache.py::test_expiry
```

JSON output (`--format json`) contains the same data in machine-readable form, including `runs`, `seed`, and a `tests` array sorted by score.

## CI gating

flaky-finder exits with status `1` when any non-quarantined test exceeds `--threshold`. Exit status `2` indicates a usage or configuration error.

```yaml
- name: Detect flaky tests
  run: flaky-finder --runs 10 --shuffle --threshold 0.2 --github-annotations
```

### Quarantine

A quarantine file contains one pytest node ID per line. Blank lines and lines starting with `#` are ignored. Quarantined tests still appear in reports but never fail the gate.

```text
# Known flaky, tracked in #142
tests/test_api.py::test_retry_backoff
```

## Configuration

Defaults can be set in `pyproject.toml`. Command-line flags always take precedence.

```toml
[tool.flaky-finder]
runs = 10
shuffle = true
threshold = 0.2
format = "text"
quarantine_file = ".flaky-quarantine"
history_file = ".flaky-history.json"
```

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

## License

MIT

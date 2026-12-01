# flaky-finder

A lightweight CLI that reruns your pytest suite multiple times to detect and rank flaky tests.

Flaky tests pass sometimes and fail other times without any code change. They erode trust in CI and waste developer time. flaky-finder runs your suite repeatedly, collects the JUnit XML output of every run, and tells you which tests are unstable and how unstable they are.

## Features

- Runs pytest N times via `subprocess` and parses JUnit XML results per run
- Calculates a flakiness score for each test based on its pass/fail ratio
- Optional random test-order shuffling with a seed to expose order-dependent failures
- Generates a plain-text or JSON summary report ranking the most unstable tests
- Non-zero exit code when flakiness exceeds a configurable threshold, for CI gating
- Quarantine list support so known-flaky tests can be tracked without blocking CI
- Run history to compare flakiness across invocations
- Failure signature grouping to separate distinct failure modes of a single test
- Duration statistics to spot tests with unstable timing
- GitHub Actions annotations for flaky tests

## Installation

```bash
pip install -e .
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
flaky-finder --runs 5 -- tests/integration -x
```

Without any options, flaky-finder runs pytest in the current directory using the defaults described below.

## Usage

```text
flaky-finder [OPTIONS] [-- PYTEST_ARGS...]
```

| Option | Default | Description |
| --- | --- | --- |
| `--runs N` | `5` | Number of times to run the suite |
| `--shuffle` | off | Randomize test order on each run |
| `--seed N` | random | Base seed for shuffling (each run derives its own seed) |
| `--format {text,json}` | `text` | Output format of the summary report |
| `--output PATH` | stdout | Write the report to a file |
| `--threshold FLOAT` | `0.0` | Fail with a non-zero exit code if any test's score exceeds this value |
| `--quarantine PATH` | none | File listing known-flaky test IDs to exclude from gating |
| `--history PATH` | none | JSON file in which to store and compare run history |
| `--github-annotations` | off | Emit GitHub Actions workflow commands for flaky tests |
| `--config PATH` | `pyproject.toml` | Read options from a config file |

Everything after `--` is passed verbatim to pytest.

## How the flakiness score works

For every test that was observed in at least one run, flaky-finder counts the passes and failures. Skipped runs are ignored. The score is:

```text
score = min(passes, failures) / total_runs * 2
```

This yields:

- `0.0` for a test that always passes or always fails (stable, even if broken)
- `1.0` for a test that passes exactly half the time (maximally flaky)

Tests that fail consistently are reported separately as **broken** rather than flaky, because rerunning will not help them.

## Order-dependent failures

Some tests only fail when they run after a particular other test, for example because of leaked global state. Enable shuffling to surface them:

```bash
flaky-finder --runs 20 --shuffle --seed 1234
```

The seed used for each run is recorded in the report so you can reproduce a failing order. A seed of `0` is valid and is treated like any other seed.

## Reports

### Text

```text
flaky-finder: 10 runs, 142 tests

Rank  Score  Pass/Fail  Test
   1   0.80     6/4     tests/test_api.py::test_timeout_retry
   2   0.40     8/2     tests/test_cache.py::test_eviction_order

Broken (always failing): 1
  tests/test_db.py::test_migration_v12
```

### JSON

```bash
flaky-finder --runs 10 --format json --output flaky.json
```

The JSON report contains a `summary` object and a `tests` array sorted by score in descending order. Each entry includes the test ID, pass and fail counts, score, duration statistics, and grouped failure signatures.

## Failure signatures

A single flaky test can fail for several different reasons. flaky-finder normalizes failure messages (stripping memory addresses, timestamps, temporary paths, and similar noise) and groups them into signatures. The report lists each signature with the number of runs in which it occurred, which helps tell a timeout apart from an assertion error.

## Duration statistics

For each test, the report includes the min, max, mean, and standard deviation of its duration across runs. Tests with high timing variance are often good candidates for flakiness caused by timeouts or resource contention. Tests that only ran once, or reported no duration, are handled gracefully.

## Quarantine

A quarantine file lists test IDs, one per line. Blank lines and lines starting with `#` are ignored:

```text
# Known flaky, tracked in issue #42
tests/test_api.py::test_timeout_retry
```

Quarantined tests still appear in the report, marked as quarantined, but do not count toward the threshold. If a quarantined test turns out to be stable over the observed runs, the report suggests removing it from the list.

## History

With `--history`, each invocation appends a summary of its results to a JSON file. On later runs, flaky-finder compares the current scores against the previous entry and highlights tests that became newly flaky or stopped being flaky.

```bash
flaky-finder --runs 10 --history .flaky-history.json
```

## CI integration

### Gating

Use `--threshold` to fail the build when flakiness gets out of hand:

```bash
flaky-finder --runs 10 --threshold 0.2
```

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | No non-quarantined test exceeded the threshold |
| `1` | At least one test exceeded the threshold |
| `2` | Invalid usage or configuration |
| `3` | pytest could not be run or produced no results |

### GitHub Actions

```yaml
- name: Detect flaky tests
  run: flaky-finder --runs 10 --threshold 0.2 --github-annotations
```

With `--github-annotations`, each flaky test is emitted as a `::warning` workflow command pointing at its file and line where available, so it shows up inline in the pull request diff. Messages are escaped according to the workflow command rules.

## Configuration file

Options can be set in `pyproject.toml` under `[tool.flaky-finder]`. Command-line arguments take precedence:

```toml
[tool.flaky-finder]
runs = 10
shuffle = true
threshold = 0.2
format = "text"
quarantine = ".flaky-quarantine"
history = ".flaky-history.json"
```

## Project layout

| Module | Responsibility |
| --- | --- |
| `flaky_finder.py` | CLI entry point and argument parsing |
| `config.py` | Loading and merging configuration |
| `runner.py` | Invoking pytest via subprocess |
| `junit_parser.py` | Parsing JUnit XML into result models |
| `models.py` | Shared data classes |
| `scoring.py` | Flakiness score calculation |
| `shuffling.py` | Seeded test-order randomization |
| `reporting.py` | Text and JSON report rendering |
| `gating.py` | Threshold checks and exit codes |
| `quarantine.py` | Quarantine file handling |
| `history.py` | Persisted run history and comparisons |
| `durations.py` | Duration statistics |
| `failure_signatures.py` | Failure message normalization and grouping |
| `github_annotations.py` | GitHub Actions workflow commands |

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

Tests live in `tests/` and do not invoke a real nested pytest run; the runner is exercised with stubbed subprocess calls and fixture XML files.

## License

MIT

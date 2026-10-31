# flaky-finder

A lightweight CLI that reruns your pytest suite multiple times, parses the JUnit XML from each run, and ranks tests by how inconsistently they behave. Use it locally to hunt down flaky tests, or in CI to block merges when flakiness crosses a threshold.

## Installation

Requires Python 3.8+.

```bash
git clone https://github.com/your-org/flaky-finder.git
cd flaky-finder
pip install -r requirements.txt
pip install .        # installs the `flaky-finder` command
```

You can also run it without installing: `python flaky_finder.py ...`

## Usage

Arguments after `--` are passed straight through to pytest.

```bash
# Run the whole suite 10 times and print a text report
flaky-finder -n 10

# Target specific tests
flaky-finder -n 20 -- tests/test_api.py -k "timeout or retry"

# Shuffle test order on every run to expose order-dependent failures
flaky-finder -n 15 --shuffle --seed 1234

# Emit JSON and save it to a file
flaky-finder -n 10 --format json --output flaky-report.json

# CI gating: fail only if some test's flakiness score exceeds 0.3
flaky-finder -n 10 --threshold 0.3
```

## Flakiness score

For each test, skipped runs are ignored and the score is computed from the remaining runs:

```
score = 2 * min(passes, failures) / (passes + failures)
```

- `0.0` means the test is fully consistent, whether it always passes or always fails.
- `1.0` means the test passed and failed equally often, which is the most unstable case.

Tests that fail on every run are reported separately as *consistently failing*, because they are broken rather than flaky.

## Shuffling

With `--shuffle`, flaky-finder loads itself into pytest as a plugin (`-p flaky_finder`) and reorders the collected tests on each run.

- Run `i` uses the seed `seed + i`, so any ordering can be reproduced.
- If `--seed` is omitted, a seed is generated and printed.
- If you also use `pytest-randomly`, disable it during shuffled runs with `-- -p no:randomly`.

## Exit codes

| Code | Meaning |
|------|---------|
| 0 | No test's score exceeded the threshold |
| 1 | At least one test's score exceeded `--threshold` (default `0.0`) |
| 2 | Tool or usage error (e.g. pytest produced no results) |

## License

MIT

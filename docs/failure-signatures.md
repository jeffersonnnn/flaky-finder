# Failure signatures

A flaky test rarely fails the same way every time. flaky-finder groups failures by a *signature* so you can see whether a test has one failure mode or several.

## How signatures are built

1. The failure message is taken from the JUnit `<failure>` or `<error>` element. If the message attribute is empty, the first line of the element text is used.
2. The message is normalized:
   - Hex addresses such as `0x7f3a2c1b` become `<ADDR>`
   - Temporary paths (for example `/tmp/pytest-of-user/pytest-12/`) become `<TMP>`
   - ISO-8601 timestamps become `<TIME>`
   - Remaining integers and decimals become `<N>`
   - Runs of whitespace collapse to a single space
3. The normalized message, prefixed with the exception type when available, is the signature.

## Ordering

Signatures for a test are sorted by occurrence count, descending. Ties are broken alphabetically by signature so output is stable between runs.

## Example

```text
tests/test_cache.py::test_expiry  (4 failures, 2 signatures)
  3x AssertionError: assert <N> == <N>
  1x TimeoutError: operation timed out after <N>s
```

In JSON reports each test entry gains a `signatures` array of `{"signature": ..., "count": ...}` objects.

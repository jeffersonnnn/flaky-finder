from failure_signatures import compute_signature, normalize_message


def test_uuid_is_normalized_as_a_whole():
    message = "lookup failed for 123e4567-e89b-12d3-a456-426614174000"
    assert normalize_message(message) == "lookup failed for <UUID>"


def test_different_uuids_share_signature():
    a = "missing record 123e4567-e89b-12d3-a456-426614174000"
    b = "missing record 9f1c2d3e-0a1b-4c2d-8e3f-000000000001"
    assert compute_signature(a) == compute_signature(b)


def test_iso_timestamp_is_normalized_as_a_whole():
    message = "deadline exceeded at 2024-03-05T10:11:12.345Z"
    assert normalize_message(message) == "deadline exceeded at <TIMESTAMP>"


def test_timestamps_with_offset_share_signature():
    a = "stale cache 2024-01-01 00:00:00+00:00"
    b = "stale cache 2025-12-31 23:59:59-0500"
    assert compute_signature(a) == compute_signature(b)


def test_plain_numbers_still_normalized():
    assert normalize_message("expected 3 got 42") == "expected <N> got <N>"


def test_pytest_tmpdir_with_digits_normalized():
    a = "no such file /tmp/pytest-of-ci/pytest-17/test_io0/data.txt"
    b = "no such file /tmp/pytest-of-ci/pytest-203/test_io1/data.txt"
    assert normalize_message(a) == "no such file <TMPDIR>"
    assert compute_signature(a) == compute_signature(b)

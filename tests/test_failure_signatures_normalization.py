from failure_signatures import (
    EMPTY_SIGNATURE_TEXT,
    group_failures,
    is_consistent_failure,
    normalize_message,
    signature_for,
)


def test_pytest_tmp_dirs_from_different_runs_share_signature():
    first = "FileNotFoundError: /tmp/pytest-of-alice/pytest-12/test_write0/out.txt"
    second = "FileNotFoundError: /tmp/pytest-of-alice/pytest-13/test_write1/out.txt"
    assert signature_for(first) == signature_for(second)


def test_pytest_tmp_dir_keeps_test_name():
    normalized = normalize_message("missing /tmp/pytest-of-bob/pytest-3/test_v2_thing0/x")
    assert "pytest-of-<user>/pytest-<N>/test_v2_thing<N>/x" in normalized


def test_windows_pytest_tmp_dir_is_normalized():
    first = r"C:\Temp\pytest-of-bob\pytest-7\test_x0\data.txt not found"
    second = r"C:\Temp\pytest-of-bob\pytest-9\test_x3\data.txt not found"
    assert signature_for(first) == signature_for(second)


def test_uppercase_hex_addresses_are_normalized():
    first = "AssertionError: <Widget object at 0x7F3A2B10>"
    second = "AssertionError: <Widget object at 0x7f99aa00>"
    assert signature_for(first) == signature_for(second)


def test_none_and_blank_messages_do_not_crash():
    assert normalize_message(None) == EMPTY_SIGNATURE_TEXT
    assert normalize_message("   \n") == EMPTY_SIGNATURE_TEXT
    assert signature_for(None) == signature_for("")


def test_group_failures_handles_missing_messages():
    groups = group_failures([None, "", "boom"])
    assert [g.count for g in groups] == [2, 1]
    assert groups[0].example == EMPTY_SIGNATURE_TEXT


def test_distinct_failures_are_not_merged():
    assert not is_consistent_failure(["KeyError: 'a'", "TimeoutError: took 3.2s"])
    assert is_consistent_failure(["took 3.2s", "took 4.75 s"])

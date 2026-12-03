from failure_signatures import (
    FailureGroup,
    compute_signature,
    format_groups,
    group_failures,
    normalize_failure_message,
)


def test_normalize_empty_message():
    assert normalize_failure_message(None) == ""
    assert normalize_failure_message("") == ""


def test_normalize_replaces_addresses_and_numbers():
    msg = "AssertionError: <Obj at 0x7f3a2b1c> expected 42 got 17"
    assert normalize_failure_message(msg) == (
        "AssertionError: <Obj at <ADDR>> expected <NUM> got <NUM>"
    )


def test_uuid_and_timestamp_normalized_before_numbers():
    msg = "id 123e4567-e89b-12d3-a456-426614174000 at 2024-03-01T12:30:45.123Z"
    assert normalize_failure_message(msg) == "id <UUID> at <TIMESTAMP>"


def test_paths_keep_file_name():
    msg = "FileNotFoundError: /tmp/pytest-of-ci/pytest-7/data.json"
    assert normalize_failure_message(msg) == "FileNotFoundError: data.json"


def test_first_line_only_by_default():
    msg = "\n  TimeoutError: took 5s\nTraceback line 1\n"
    assert normalize_failure_message(msg) == "TimeoutError: took <NUM>s"


def test_full_message_mode_collapses_whitespace():
    msg = "Error\n   at line 12"
    assert normalize_failure_message(msg, first_line_only=False) == "Error at line <N>"


def test_signature_is_stable_across_volatile_details():
    a = compute_signature("ConnectionError: port 5432 refused at 0xdeadbeef")
    b = compute_signature("ConnectionError: port 6543 refused at 0xcafebabe")
    assert a == b
    assert len(a) == 12


def test_group_failures_orders_by_occurrences():
    failures = [
        ("test_a", "TimeoutError: 3s"),
        ("test_b", "TimeoutError: 9s"),
        ("test_a", "TimeoutError: 1s"),
        ("test_c", "KeyError: 'x'"),
    ]
    groups = group_failures(failures)
    assert len(groups) == 2
    top = groups[0]
    assert isinstance(top, FailureGroup)
    assert top.occurrences == 3
    assert top.test_ids == ["test_a", "test_b"]
    assert top.distinct_tests == 2
    assert groups[1].test_ids == ["test_c"]


def test_group_failures_empty():
    assert group_failures([]) == []


def test_format_groups_limits_output():
    failures = [(f"t{i}", f"Error kind {chr(97 + i)}") for i in range(4)]
    text = format_groups(group_failures(failures), limit=2)
    assert text.count("\n") == 2
    assert "and 2 more signature(s)" in text


def test_format_groups_empty():
    assert format_groups([]) == "No failure signatures recorded."

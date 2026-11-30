import pytest

from failure_signatures import (
    DEFAULT_MAX_LENGTH,
    EMPTY_SIGNATURE,
    group_failures,
    normalize_message,
    signature_for,
)


def test_normalize_replaces_memory_addresses():
    msg = "<Foo object at 0x7f3a2b1c> is not <Foo object at 0xdeadbeef>"
    assert normalize_message(msg) == "<Foo object at 0x<addr>> is not <Foo object at 0x<addr>>"


def test_normalize_replaces_temp_paths_and_uuids():
    msg = "missing /tmp/pytest-of-ci/pytest-3/data.json for 123e4567-e89b-12d3-a456-426614174000"
    assert normalize_message(msg) == "missing <tmp> for <uuid>"


def test_normalize_replaces_durations_and_line_numbers():
    msg = "timed out after 1.53s at line 42"
    assert normalize_message(msg) == "timed out after <duration> at line <n>"


def test_normalize_collapses_whitespace():
    assert normalize_message("  a\n\n  b\tc  ") == "a b c"


@pytest.mark.parametrize("message", [None, ""])
def test_normalize_handles_empty(message):
    assert normalize_message(message) == ""


def test_normalize_truncates_with_ellipsis():
    result = normalize_message("x" * (DEFAULT_MAX_LENGTH + 50))
    assert len(result) == DEFAULT_MAX_LENGTH
    assert result.endswith("...")


def test_normalize_does_not_truncate_short_messages():
    assert normalize_message("short", max_length=10) == "short"


def test_normalize_rejects_tiny_max_length():
    with pytest.raises(ValueError):
        normalize_message("anything", max_length=2)


def test_signature_is_stable_across_volatile_details():
    a = signature_for("AssertionError at 0x1234 after 20ms")
    b = signature_for("AssertionError at 0xabcd after 950ms")
    assert a == b
    assert len(a) == 12


def test_signature_differs_for_different_messages():
    assert signature_for("KeyError: 'a'") != signature_for("KeyError: 'b'")


@pytest.mark.parametrize("message", [None, "", "   "])
def test_signature_for_empty_message(message):
    assert signature_for(message) == EMPTY_SIGNATURE


def test_group_failures_orders_by_size_and_dedupes():
    failures = [
        ("test_b", "boom at 0x1"),
        ("test_a", "boom at 0x2"),
        ("test_a", "boom at 0x3"),
        ("test_c", "other error"),
    ]
    groups = group_failures(failures)

    signatures = list(groups)
    assert groups[signatures[0]] == ["test_a", "test_b"]
    assert groups[signatures[1]] == ["test_c"]


def test_group_failures_is_independent_of_input_order():
    failures = [
        ("test_x", "one"),
        ("test_y", "two"),
        ("test_z", None),
    ]
    assert group_failures(failures) == group_failures(list(reversed(failures)))
    assert list(group_failures(failures)) == list(group_failures(reversed(failures)))


def test_group_failures_empty_input():
    assert group_failures([]) == {}

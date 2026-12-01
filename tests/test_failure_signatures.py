import pytest

from failure_signatures import (
    EMPTY_MESSAGE_PLACEHOLDER,
    group_failures,
    normalize_message,
    signature_for,
)


def test_normalize_replaces_addresses_and_numbers():
    message = "<Foo object at 0x7f3a2b> took 1.25s on port 8080"
    assert normalize_message(message) == "<Foo object at <addr>> took <n>s on port <n>"


def test_normalize_replaces_uuids_before_numbers():
    message = "job 123e4567-e89b-12d3-a456-426614174000 failed"
    assert normalize_message(message) == "job <uuid> failed"


def test_normalize_replaces_temp_paths():
    message = "missing /tmp/pytest-of-ci/pytest-3/data.json"
    assert normalize_message(message) == "missing <tmp>"


def test_normalize_collapses_whitespace():
    assert normalize_message("  assert   a\n\n== b  ") == "assert a == b"


@pytest.mark.parametrize("message", [None, "", "   \n\t"])
def test_normalize_empty_messages(message):
    assert normalize_message(message) == EMPTY_MESSAGE_PLACEHOLDER


def test_signature_is_stable_for_equivalent_messages():
    first = signature_for("Timeout after 30s at 0xdead")
    second = signature_for("Timeout after 31s at 0xbeef")
    assert first == second
    assert len(first) == 12


@pytest.mark.parametrize("length", [0, 41, -3])
def test_signature_rejects_invalid_length(length):
    with pytest.raises(ValueError):
        signature_for("boom", length=length)


def test_group_failures_orders_by_frequency_and_dedupes_tests():
    failures = [
        ("tests/test_b.py::test_x", "Timeout after 3s"),
        ("tests/test_a.py::test_y", "Timeout after 5s"),
        ("tests/test_b.py::test_x", "Timeout after 9s"),
        ("tests/test_c.py::test_z", "KeyError: 'user'"),
    ]

    groups = group_failures(failures)

    assert len(groups) == 2
    top = groups[0]
    assert top.occurrences == 3
    assert top.sample_message == "Timeout after <n>s"
    assert top.test_ids == ["tests/test_a.py::test_y", "tests/test_b.py::test_x"]
    assert top.unique_tests == 2
    assert groups[1].test_ids == ["tests/test_c.py::test_z"]


def test_group_failures_empty_input():
    assert group_failures([]) == []

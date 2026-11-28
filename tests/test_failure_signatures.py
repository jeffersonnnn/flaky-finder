from failure_signatures import (
    NO_MESSAGE,
    format_signatures,
    group_by_test,
    group_failures,
    is_multimodal,
    normalize_message,
    signature_for,
)


def test_normalize_masks_addresses_and_numbers():
    msg = "AssertionError: <Foo object at 0x7f3a2b> != 5"
    assert normalize_message(msg) == "AssertionError: <Foo object at 0x<addr>> != <n>"


def test_normalize_masks_tmp_paths():
    msg = "FileNotFoundError: /tmp/pytest-of-ci/pytest-3/test_a0/data.json missing"
    assert normalize_message(msg) == "FileNotFoundError: <tmp> missing"


def test_normalize_masks_timestamps_and_uuids():
    msg = "job 123e4567-e89b-12d3-a456-426614174000 expired at 2024-01-02T03:04:05Z"
    assert normalize_message(msg) == "job <uuid> expired at <ts>"


def test_normalize_collapses_whitespace():
    assert normalize_message("  a\n\n   b\tc  ") == "a b c"


def test_normalize_handles_missing_message():
    assert normalize_message(None) == NO_MESSAGE
    assert normalize_message("   ") == NO_MESSAGE


def test_normalize_does_not_mask_digits_inside_identifiers():
    assert normalize_message("test_case2 failed") == "test_case2 failed"


def test_signature_is_stable_across_volatile_details():
    a = signature_for("timeout after 3.2s at 0xdeadbeef")
    b = signature_for("timeout after 4.9s at 0xcafef00d")
    assert a == b
    assert len(a) == 10


def test_signature_differs_for_different_errors():
    assert signature_for("KeyError: 'a'") != signature_for("ValueError: bad")


def test_group_failures_orders_by_count_then_first_run():
    failures = [
        (0, "ValueError: bad"),
        (1, "timeout after 3s"),
        (2, "timeout after 7s"),
        (4, "KeyError: 'x'"),
    ]
    groups = group_failures(failures)
    assert [g.count for g in groups] == [2, 1, 1]
    assert groups[0].runs == [1, 2]
    assert groups[0].example == "timeout after 3s"
    assert groups[1].normalized == "ValueError: bad"
    assert groups[2].normalized == "KeyError: 'x'"


def test_group_failures_empty():
    assert group_failures([]) == []


def test_group_by_test_skips_tests_without_failures():
    result = group_by_test(
        {
            "tests/test_a.py::test_ok": [],
            "tests/test_a.py::test_flaky": [(0, None), (3, "")],
        }
    )
    assert list(result) == ["tests/test_a.py::test_flaky"]
    groups = result["tests/test_a.py::test_flaky"]
    assert len(groups) == 1
    assert groups[0].example == NO_MESSAGE
    assert groups[0].runs == [0, 3]


def test_is_multimodal():
    single = group_failures([(0, "boom 1"), (1, "boom 2")])
    multi = group_failures([(0, "boom"), (1, "crash")])
    assert not is_multimodal(single)
    assert is_multimodal(multi)


def test_format_signatures_marks_multimodal():
    groups = group_failures([(0, "boom"), (1, "crash"), (2, "crash")])
    text = format_signatures("t::x", groups)
    lines = text.splitlines()
    assert lines[0] == "t::x: 3 failure(s), 2 distinct mode(s) [multimodal]"
    assert "x2 (runs: 1, 2)" in lines[1]
    assert lines[2].strip() == "crash"


def test_to_dict_round_trip_fields():
    group = group_failures([(5, "oops 42")])[0]
    data = group.to_dict()
    assert data["count"] == 1
    assert data["runs"] == [5]
    assert data["normalized"] == "oops <n>"
    assert data["example"] == "oops 42"

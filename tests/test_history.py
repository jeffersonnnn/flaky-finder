import json

import pytest

from history import (
    DIRECTION_IMPROVING,
    DIRECTION_NEW,
    DIRECTION_STABLE,
    DIRECTION_WORSENING,
    HistoryEntry,
    append_entry,
    compute_trends,
    load_history,
    prune_history,
    worsening_tests,
)


def test_load_missing_file_returns_empty(tmp_path):
    assert load_history(str(tmp_path / "nope.jsonl")) == []


def test_append_and_load_roundtrip(tmp_path):
    path = str(tmp_path / "hist.jsonl")
    append_entry(path, {"t::a": 0.2}, runs=5, timestamp="2024-01-01T00:00:00+00:00")
    append_entry(path, {"t::a": 0.4, "t::b": 0.0}, runs=5, timestamp="2024-01-02T00:00:00+00:00")

    entries = load_history(path)
    assert len(entries) == 2
    assert entries[0].scores == {"t::a": 0.2}
    assert entries[1].scores["t::b"] == 0.0
    assert entries[1].timestamp.startswith("2024-01-02")


def test_append_creates_parent_directory(tmp_path):
    path = str(tmp_path / "nested" / "dir" / "hist.jsonl")
    append_entry(path, {"t::a": 0.1}, runs=3)
    assert len(load_history(path)) == 1


def test_append_rejects_invalid_runs(tmp_path):
    with pytest.raises(ValueError):
        append_entry(str(tmp_path / "h.jsonl"), {}, runs=0)


def test_load_skips_malformed_lines(tmp_path):
    path = tmp_path / "hist.jsonl"
    good = HistoryEntry(timestamp="x", runs=2, scores={"t::a": 0.5}).to_json()
    path.write_text(
        "not json\n"
        + json.dumps({"runs": 2}) + "\n"
        + "\n"
        + good + "\n"
        + '{"timestamp": "y", "runs": 1, "scores": [1, 2]}\n',
        encoding="utf-8",
    )
    entries = load_history(str(path))
    assert len(entries) == 1
    assert entries[0].scores == {"t::a": 0.5}


def test_prune_keeps_most_recent(tmp_path):
    path = str(tmp_path / "hist.jsonl")
    for i in range(5):
        append_entry(path, {"t::a": i / 10}, runs=1, timestamp=str(i))
    removed = prune_history(path, keep=2)
    assert removed == 3
    assert [e.timestamp for e in load_history(path)] == ["3", "4"]


def test_prune_noop_when_small(tmp_path):
    path = str(tmp_path / "hist.jsonl")
    append_entry(path, {"t::a": 0.1}, runs=1)
    assert prune_history(path, keep=10) == 0


def _entry(scores):
    return HistoryEntry(timestamp="t", runs=10, scores=scores)


def test_compute_trends_empty():
    assert compute_trends([]) == {}


def test_compute_trends_directions():
    history = [
        _entry({"worse": 0.1, "better": 0.6, "same": 0.3}),
        _entry({"worse": 0.1, "better": 0.6, "same": 0.3}),
        _entry({"worse": 0.5, "better": 0.1, "same": 0.32, "fresh": 0.2}),
    ]
    trends = compute_trends(history)
    assert trends["worse"].direction == DIRECTION_WORSENING
    assert trends["better"].direction == DIRECTION_IMPROVING
    assert trends["same"].direction == DIRECTION_STABLE
    assert trends["fresh"].direction == DIRECTION_NEW
    assert trends["fresh"].delta is None
    assert trends["worse"].delta == pytest.approx(0.4)
    assert trends["worse"].samples == 3


def test_compute_trends_respects_window():
    history = [_entry({"a": 1.0})] + [_entry({"a": 0.0})] * 3 + [_entry({"a": 0.0})]
    trends = compute_trends(history, window=3)
    assert trends["a"].baseline == 0.0
    assert trends["a"].direction == DIRECTION_STABLE


def test_compute_trends_invalid_window():
    with pytest.raises(ValueError):
        compute_trends([_entry({})], window=0)


def test_worsening_tests_sorted_by_delta():
    history = [
        _entry({"a": 0.0, "b": 0.0, "c": 0.0}),
        _entry({"a": 0.2, "b": 0.6, "c": 0.0}),
    ]
    ranked = worsening_tests(compute_trends(history))
    assert [t.test_id for t in ranked] == ["b", "a"]

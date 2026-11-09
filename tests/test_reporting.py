import json
from dataclasses import dataclass

import pytest

from reporting import Report, ReportEntry, render, render_json, render_text


@dataclass
class FakeScore:
    nodeid: str
    passed: int
    failed: int
    score: float


@pytest.fixture
def scores():
    return [
        FakeScore("tests/test_a.py::test_stable", 5, 0, 0.0),
        FakeScore("tests/test_b.py::test_half", 3, 2, 0.8),
        FakeScore("tests/test_c.py::test_rare", 4, 1, 0.4),
        FakeScore("tests/test_d.py::test_broken", 0, 5, 0.0),
    ]


def test_entry_flaky_requires_mixed_outcomes():
    assert ReportEntry("x", 2, 1, 0.5).is_flaky
    assert not ReportEntry("x", 3, 0, 0.0).is_flaky
    assert not ReportEntry("x", 0, 3, 0.0).is_flaky


def test_build_ranks_by_score_and_filters_stable(scores):
    report = Report.build(scores, total_runs=5)
    assert [e.nodeid for e in report.entries] == [
        "tests/test_b.py::test_half",
        "tests/test_c.py::test_rare",
    ]
    assert report.flaky_count == 2
    assert report.max_score == pytest.approx(0.8)


def test_build_can_include_stable(scores):
    report = Report.build(scores, total_runs=5, include_stable=True)
    assert len(report.entries) == 4
    assert report.flaky_count == 2


def test_render_text_contains_ranked_rows(scores):
    output = render_text(Report.build(scores, total_runs=5, seed=42))
    assert "5 runs, seed=42" in output
    lines = output.splitlines()
    half_idx = next(i for i, l in enumerate(lines) if "test_half" in l)
    rare_idx = next(i for i, l in enumerate(lines) if "test_rare" in l)
    assert half_idx < rare_idx


def test_render_text_empty_report():
    output = render_text(Report.build([], total_runs=3))
    assert "No flaky tests detected." in output


def test_render_json_structure(scores):
    data = json.loads(render_json(Report.build(scores, total_runs=5)))
    assert data["total_runs"] == 5
    assert data["seed"] is None
    assert data["flaky_count"] == 2
    first = data["tests"][0]
    assert first["nodeid"] == "tests/test_b.py::test_half"
    assert first["runs"] == 5
    assert first["flaky"] is True


def test_render_rejects_unknown_format(scores):
    with pytest.raises(ValueError):
        render(Report.build(scores, total_runs=5), fmt="xml")

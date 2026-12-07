from types import SimpleNamespace

import pytest

from scoring import (
    OutcomeTally,
    flakiness_score,
    rank_scores,
    score_tally,
    score_tests,
    tally_outcomes,
)


def test_tally_add_is_immutable():
    base = OutcomeTally()
    updated = base.add("passed")
    assert base.passed == 0
    assert updated.passed == 1


@pytest.mark.parametrize(
    "outcome, field",
    [("passed", "passed"), ("failed", "failed"), ("error", "failed"), ("skipped", "skipped")],
)
def test_tally_add_routes_outcomes(outcome, field):
    tally = OutcomeTally().add(outcome)
    assert getattr(tally, field) == 1
    assert tally.total == 1


def test_tally_add_normalizes_case_and_objects():
    tally = OutcomeTally().add(" PASSED ").add(SimpleNamespace(outcome="Failed"))
    assert (tally.passed, tally.failed) == (1, 1)


def test_tally_ignores_unknown_outcomes():
    tally = OutcomeTally().add("xpassed").add(None)
    assert tally == OutcomeTally()


def test_tally_outcomes_across_runs():
    runs = [
        {"t::a": "passed", "t::b": "failed"},
        {"t::a": "failed", "t::b": "failed"},
        {"t::a": "skipped"},
    ]
    tallies = tally_outcomes(runs)
    assert tallies["t::a"] == OutcomeTally(passed=1, failed=1, skipped=1)
    assert tallies["t::b"] == OutcomeTally(failed=2)


def test_flakiness_score_bounds():
    assert flakiness_score(5, 0) == 0.0
    assert flakiness_score(0, 5) == 0.0
    assert flakiness_score(0, 0) == 0.0
    assert flakiness_score(2, 2) == 1.0
    assert flakiness_score(3, 1) == 0.5


def test_flakiness_score_rejects_negative_counts():
    with pytest.raises(ValueError):
        flakiness_score(-1, 2)


def test_score_tally_excludes_skips_from_score():
    score = score_tally("t::a", OutcomeTally(passed=1, failed=1, skipped=10))
    assert score.score == 1.0
    assert score.runs == 12
    assert score.pass_rate == 0.5


def test_rank_scores_is_deterministic():
    a = score_tally("t::a", OutcomeTally(passed=1, failed=1))
    b = score_tally("t::b", OutcomeTally(passed=2, failed=2))
    c = score_tally("t::c", OutcomeTally(passed=3))
    ranked = rank_scores([c, a, b])
    assert [s.nodeid for s in ranked] == ["t::b", "t::a", "t::c"]


def test_score_tests_end_to_end():
    runs = [{"t::x": "passed", "t::y": "passed"}, {"t::x": "failed", "t::y": "passed"}]
    ranked = score_tests(runs)
    assert ranked[0].nodeid == "t::x"
    assert ranked[0].is_flaky
    assert not ranked[1].is_flaky

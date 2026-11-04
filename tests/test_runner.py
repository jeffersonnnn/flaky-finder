import subprocess
from pathlib import Path

import pytest

import runner
from runner import RunConfig, build_command, run_suite


def _xml_path_from(cmd):
    for arg in cmd:
        if arg.startswith("--junitxml="):
            return arg.split("=", 1)[1]
    raise AssertionError("no --junitxml argument in command")


def _fake_run_factory(returncodes, write_xml=True):
    codes = iter(returncodes)

    def fake_run(cmd, **kwargs):
        if write_xml:
            Path(_xml_path_from(cmd)).write_text("<testsuite/>")
        return subprocess.CompletedProcess(cmd, next(codes), stdout="")

    return fake_run


def test_build_command_includes_junitxml_and_user_args():
    cmd = build_command("/tmp/out.xml", ["-k", "slow"], "python")
    assert cmd[:3] == ["python", "-m", "pytest"]
    assert "--junitxml=/tmp/out.xml" in cmd
    assert cmd[-2:] == ["-k", "slow"]


def test_run_config_rejects_zero_runs():
    with pytest.raises(ValueError):
        RunConfig(runs=0)


def test_run_suite_collects_results_per_run(monkeypatch):
    monkeypatch.setattr(runner.subprocess, "run", _fake_run_factory([0, 1, 0]))
    monkeypatch.setattr(runner, "parse_junit_xml", lambda path: ["result"])

    seen = []
    outcomes = run_suite(RunConfig(runs=3), on_run=seen.append)

    assert [o.index for o in outcomes] == [1, 2, 3]
    assert all(o.ok for o in outcomes)
    assert all(o.results == ["result"] for o in outcomes)
    assert seen == outcomes


def test_run_suite_flags_unusable_exit_code(monkeypatch):
    monkeypatch.setattr(runner.subprocess, "run", _fake_run_factory([5]))
    monkeypatch.setattr(runner, "parse_junit_xml", lambda path: [])

    (outcome,) = run_suite(RunConfig(runs=1))

    assert not outcome.ok
    assert "no tests were collected" in outcome.error


def test_run_suite_flags_missing_report(monkeypatch):
    monkeypatch.setattr(
        runner.subprocess, "run", _fake_run_factory([0], write_xml=False)
    )

    (outcome,) = run_suite(RunConfig(runs=1))

    assert not outcome.ok
    assert "JUnit XML" in outcome.error


def test_run_suite_handles_timeout(monkeypatch):
    def fake_run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    (outcome,) = run_suite(RunConfig(runs=1, timeout=1.5))

    assert outcome.returncode is None
    assert "timed out" in outcome.error

from pathlib import Path

import pytest

from config import ConfigError, RunConfig, build_config, load_pyproject_settings


def test_defaults_are_valid(tmp_path):
    config = RunConfig(workdir=tmp_path).validate()
    assert config.runs == 10
    assert config.report_format == "text"
    assert config.shuffle is False
    assert config.pytest_args == ()


@pytest.mark.parametrize(
    "overrides",
    [
        {"runs": 0},
        {"report_format": "xml"},
        {"threshold": 1.5},
        {"timeout": -1},
        {"top": 0},
        {"seed": 42},
    ],
)
def test_invalid_values_raise(tmp_path, overrides):
    with pytest.raises(ConfigError):
        RunConfig(workdir=tmp_path).with_overrides(**overrides).validate()


def test_seed_allowed_with_shuffle(tmp_path):
    config = RunConfig(workdir=tmp_path).with_overrides(shuffle=True, seed="7")
    assert config.validate().seed == 7


def test_with_overrides_ignores_none(tmp_path):
    config = RunConfig(workdir=tmp_path, runs=5)
    assert config.with_overrides(runs=None).runs == 5


def test_with_overrides_rejects_unknown(tmp_path):
    with pytest.raises(ConfigError, match="unknown"):
        RunConfig(workdir=tmp_path).with_overrides(bogus=1)


def test_pytest_args_string_is_split(tmp_path):
    config = RunConfig(workdir=tmp_path).with_overrides(pytest_args="-x -k slow")
    assert config.pytest_args == ("-x", "-k", "slow")


def test_missing_pyproject_returns_empty(tmp_path):
    assert load_pyproject_settings(tmp_path) == {}


def test_pyproject_section_normalises_keys(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.flaky-finder]\nruns = 3\nreport-format = "json"\n'
    )
    settings = load_pyproject_settings(tmp_path)
    assert settings == {"runs": 3, "report_format": "json"}


def test_cli_values_override_pyproject(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.flaky-finder]\nruns = 3\nthreshold = 0.2\n"
    )
    config = build_config({"runs": 8, "threshold": None}, workdir=tmp_path)
    assert config.runs == 8
    assert config.threshold == pytest.approx(0.2)
    assert config.workdir == Path(tmp_path)


def test_invalid_pyproject_raises(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.flaky-finder\nruns = ")
    with pytest.raises(ConfigError, match="could not parse"):
        load_pyproject_settings(tmp_path)

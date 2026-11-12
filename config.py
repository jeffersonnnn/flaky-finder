"""Central configuration for a flaky-finder session.

This module gathers every knob the CLI exposes into a single immutable
``RunConfig`` object. Keeping the settings in one place lets the runner,
shuffling, reporting and gating modules share configuration without each
reaching into ``argparse`` namespaces or ``pyproject.toml`` themselves.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any, Mapping, Optional, Tuple

try:  # Python 3.11+
    import tomllib as _toml
except ModuleNotFoundError:  # pragma: no cover - exercised on older Pythons
    try:
        import tomli as _toml  # type: ignore[no-redef]
    except ModuleNotFoundError:  # pragma: no cover
        _toml = None  # type: ignore[assignment]


PYPROJECT_SECTION = "flaky-finder"
VALID_FORMATS = ("text", "json")


class ConfigError(ValueError):
    """Raised when a configuration value is missing or invalid."""


@dataclass(frozen=True)
class RunConfig:
    """All settings needed to execute and report on a flaky-finder session."""

    runs: int = 10
    pytest_args: Tuple[str, ...] = field(default_factory=tuple)
    shuffle: bool = False
    seed: Optional[int] = None
    report_format: str = "text"
    output: Optional[Path] = None
    threshold: Optional[float] = None
    workdir: Path = field(default_factory=Path.cwd)
    timeout: Optional[float] = None
    top: Optional[int] = None

    def validate(self) -> "RunConfig":
        """Check invariants and return ``self`` so calls can be chained."""
        if self.runs < 1:
            raise ConfigError(f"runs must be at least 1, got {self.runs}")
        if self.report_format not in VALID_FORMATS:
            raise ConfigError(
                f"report_format must be one of {', '.join(VALID_FORMATS)}, "
                f"got {self.report_format!r}"
            )
        if self.threshold is not None and not 0.0 <= self.threshold <= 1.0:
            raise ConfigError(
                f"threshold must be between 0.0 and 1.0, got {self.threshold}"
            )
        if self.timeout is not None and self.timeout <= 0:
            raise ConfigError(f"timeout must be positive, got {self.timeout}")
        if self.top is not None and self.top < 1:
            raise ConfigError(f"top must be at least 1, got {self.top}")
        if self.seed is not None and not self.shuffle:
            raise ConfigError("seed has no effect unless shuffle is enabled")
        if not self.workdir.is_dir():
            raise ConfigError(f"workdir does not exist: {self.workdir}")
        return self

    def with_overrides(self, **overrides: Any) -> "RunConfig":
        """Return a copy with non-``None`` overrides applied."""
        known = {f.name for f in fields(self)}
        unknown = set(overrides) - known
        if unknown:
            raise ConfigError(f"unknown config option(s): {', '.join(sorted(unknown))}")
        cleaned = {k: _coerce(k, v) for k, v in overrides.items() if v is not None}
        return replace(self, **cleaned)


def _coerce(name: str, value: Any) -> Any:
    """Normalise raw values (e.g. from TOML or argparse) to field types."""
    if name in ("output", "workdir") and not isinstance(value, Path):
        return Path(os.path.expanduser(str(value)))
    if name == "pytest_args":
        if isinstance(value, str):
            return tuple(value.split())
        return tuple(value)
    if name in ("runs", "seed", "top"):
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"{name} must be an integer, got {value!r}") from exc
    if name in ("threshold", "timeout"):
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ConfigError(f"{name} must be a number, got {value!r}") from exc
    if name == "shuffle":
        return bool(value)
    return value


def load_pyproject_settings(directory: Path) -> Mapping[str, Any]:
    """Read ``[tool.flaky-finder]`` from ``pyproject.toml`` in *directory*.

    Returns an empty mapping if the file or section is absent, or if no TOML
    parser is available. Dashes in keys are normalised to underscores so that
    ``report-format`` maps onto ``report_format``.
    """
    path = directory / "pyproject.toml"
    if _toml is None or not path.is_file():
        return {}
    try:
        with path.open("rb") as fh:
            data = _toml.load(fh)
    except _toml.TOMLDecodeError as exc:
        raise ConfigError(f"could not parse {path}: {exc}") from exc
    section = data.get("tool", {}).get(PYPROJECT_SECTION, {})
    if not isinstance(section, dict):
        raise ConfigError(f"[tool.{PYPROJECT_SECTION}] must be a table")
    return {key.replace("-", "_"): value for key, value in section.items()}


def build_config(
    cli_values: Optional[Mapping[str, Any]] = None,
    workdir: Optional[Path] = None,
) -> RunConfig:
    """Merge defaults, ``pyproject.toml`` settings and CLI values.

    Precedence (highest last): built-in defaults, pyproject settings, CLI.
    The resulting config is validated before being returned.
    """
    base_dir = Path(workdir) if workdir is not None else Path.cwd()
    config = RunConfig(workdir=base_dir)
    config = config.with_overrides(**dict(load_pyproject_settings(base_dir)))
    if cli_values:
        config = config.with_overrides(**dict(cli_values))
    return config.validate()

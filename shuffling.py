"""Deterministic test-order shuffling for exposing order-dependent failures.

This module serves two roles:

1. Helpers used by the runner to build the extra pytest arguments and
   environment needed to enable shuffling for a given run.
2. A tiny pytest plugin, loaded via ``-p shuffling``, that reorders the
   collected test items using a seed passed through an environment variable.

Each run gets its own seed derived from a user-supplied base seed, so runs
explore different orderings while the whole session stays reproducible.
"""

from __future__ import annotations

import os
import random
from typing import Dict, List, Mapping, MutableSequence, Optional, Tuple, TypeVar

SEED_ENV_VAR = "FLAKY_FINDER_SHUFFLE_SEED"
PLUGIN_MODULE = "shuffling"

_MAX_SEED = 2**32

T = TypeVar("T")


def derive_run_seed(base_seed: int, run_index: int) -> int:
    """Return a reproducible per-run seed derived from ``base_seed``.

    String seeding of :class:`random.Random` is hash-randomisation
    independent, so the result is stable across interpreter invocations.
    """
    if run_index < 0:
        raise ValueError(f"run_index must be non-negative, got {run_index}")
    rng = random.Random(f"flaky-finder:{base_seed}:{run_index}")
    return rng.randrange(_MAX_SEED)


def shuffle_items(items: MutableSequence[T], seed: int) -> None:
    """Shuffle ``items`` in place using a deterministic RNG."""
    random.Random(seed).shuffle(items)


def read_seed_from_env(environ: Optional[Mapping[str, str]] = None) -> Optional[int]:
    """Read the shuffle seed from the environment, or ``None`` if unset."""
    env = os.environ if environ is None else environ
    raw = env.get(SEED_ENV_VAR)
    if raw is None or raw.strip() == "":
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(
            f"{SEED_ENV_VAR} must be an integer, got {raw!r}"
        ) from exc


def _plugin_dir() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def build_shuffle_invocation(
    base_seed: Optional[int],
    run_index: int,
    environ: Optional[Mapping[str, str]] = None,
) -> Tuple[List[str], Dict[str, str]]:
    """Build extra pytest args and the environment for a single run.

    When ``base_seed`` is ``None`` shuffling is disabled: no extra args are
    returned and any inherited seed variable is removed so a stray value in
    the parent environment cannot silently reorder tests.
    """
    env: Dict[str, str] = dict(os.environ if environ is None else environ)

    if base_seed is None:
        env.pop(SEED_ENV_VAR, None)
        return [], env

    env[SEED_ENV_VAR] = str(derive_run_seed(base_seed, run_index))

    # pytest imports ``-p`` plugins by module name, so make sure this
    # module is importable from whatever directory pytest is run in.
    plugin_dir = _plugin_dir()
    existing = env.get("PYTHONPATH", "")
    paths = [p for p in existing.split(os.pathsep) if p]
    if plugin_dir not in paths:
        paths.insert(0, plugin_dir)
    env["PYTHONPATH"] = os.pathsep.join(paths)

    return ["-p", PLUGIN_MODULE], env


# ---------------------------------------------------------------------------
# pytest plugin hooks
# ---------------------------------------------------------------------------


def pytest_report_header(config):  # pragma: no cover - exercised via pytest
    seed = read_seed_from_env()
    if seed is None:
        return None
    return f"flaky-finder shuffle seed: {seed}"


def pytest_collection_modifyitems(session, config, items):
    seed = read_seed_from_env()
    if seed is None:
        return
    shuffle_items(items, seed)

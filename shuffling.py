"""Deterministic test-order shuffling helpers.

flaky-finder can shuffle the order in which pytest executes collected tests
to expose order-dependent failures. Shuffling is driven by a base seed
supplied on the command line. Each run derives its own seed from the base
seed, so runs differ from one another but the whole session stays
reproducible.

The seed is passed to the pytest subprocess through an environment
variable. The pytest plugin hook below reads that variable and reorders the
collected items.
"""

from __future__ import annotations

import os
import random
from typing import Dict, List, Mapping, Optional, Sequence, TypeVar

T = TypeVar("T")

SEED_ENV_VAR = "FLAKY_FINDER_SEED"

# Keep derived seeds within an unsigned 32-bit range so they print nicely
# and remain stable across platforms.
_SEED_MODULUS = 2**32
# Large prime stride used to spread per-run seeds apart.
_RUN_STRIDE = 1_000_003


def derive_run_seed(base_seed: Optional[int], run_index: int) -> Optional[int]:
    """Return the seed for a given run, or ``None`` when shuffling is off.

    ``0`` is a perfectly valid seed. Earlier versions used a truthiness
    check here, which silently disabled shuffling when ``--seed 0`` was
    passed. Only ``None`` means "no shuffling" now.
    """
    if base_seed is None:
        return None
    if run_index < 0:
        raise ValueError(f"run_index must be non-negative, got {run_index}")
    return (base_seed + run_index * _RUN_STRIDE) % _SEED_MODULUS


def shuffle_order(items: Sequence[T], seed: Optional[int]) -> List[T]:
    """Return a shuffled copy of ``items`` using ``seed``.

    When ``seed`` is ``None`` the original order is preserved. The input
    sequence is never mutated.
    """
    ordered = list(items)
    if seed is None:
        return ordered
    rng = random.Random(seed)
    rng.shuffle(ordered)
    return ordered


def shuffle_env(
    seed: Optional[int], base_env: Optional[Mapping[str, str]] = None
) -> Dict[str, str]:
    """Build the environment for a pytest subprocess.

    The seed variable is set whenever a seed is provided (including ``0``)
    and removed otherwise, so a stale value inherited from the parent
    environment cannot leak into an unshuffled run.
    """
    env = dict(base_env if base_env is not None else os.environ)
    if seed is None:
        env.pop(SEED_ENV_VAR, None)
    else:
        env[SEED_ENV_VAR] = str(seed)
    return env


def read_seed_from_env(env: Optional[Mapping[str, str]] = None) -> Optional[int]:
    """Parse the shuffle seed from the environment, if present."""
    source = env if env is not None else os.environ
    raw = source.get(SEED_ENV_VAR)
    if raw is None or raw.strip() == "":
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(
            f"{SEED_ENV_VAR} must be an integer, got {raw!r}"
        ) from exc


def pytest_collection_modifyitems(session, config, items) -> None:  # pragma: no cover - exercised via subprocess
    """pytest hook: reorder collected items when a seed is configured."""
    seed = read_seed_from_env()
    if seed is None:
        return
    items[:] = shuffle_order(items, seed)

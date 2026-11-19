import pytest

from shuffling import (
    SEED_ENV_VAR,
    derive_run_seed,
    read_seed_from_env,
    shuffle_env,
    shuffle_order,
)


def test_derive_run_seed_accepts_zero():
    assert derive_run_seed(0, 0) == 0
    assert derive_run_seed(0, 1) is not None
    assert derive_run_seed(0, 1) != derive_run_seed(0, 0)


def test_derive_run_seed_none_disables_shuffling():
    assert derive_run_seed(None, 3) is None


def test_derive_run_seed_rejects_negative_run_index():
    with pytest.raises(ValueError):
        derive_run_seed(1, -1)


def test_shuffle_order_with_zero_seed_is_deterministic():
    items = list(range(20))
    first = shuffle_order(items, 0)
    second = shuffle_order(items, 0)
    assert first == second
    assert sorted(first) == items
    assert first != items


def test_shuffle_order_does_not_mutate_input():
    items = ["a", "b", "c", "d"]
    shuffle_order(items, 0)
    assert items == ["a", "b", "c", "d"]


def test_shuffle_env_sets_zero_seed():
    env = shuffle_env(0, base_env={})
    assert env[SEED_ENV_VAR] == "0"
    assert read_seed_from_env(env) == 0


def test_shuffle_env_removes_stale_seed_when_disabled():
    env = shuffle_env(None, base_env={SEED_ENV_VAR: "42", "OTHER": "x"})
    assert SEED_ENV_VAR not in env
    assert env["OTHER"] == "x"


def test_read_seed_from_env_rejects_garbage():
    with pytest.raises(ValueError):
        read_seed_from_env({SEED_ENV_VAR: "not-a-number"})


def test_read_seed_from_env_blank_means_unset():
    assert read_seed_from_env({SEED_ENV_VAR: "  "}) is None

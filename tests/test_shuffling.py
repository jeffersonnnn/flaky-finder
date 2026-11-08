import os

import pytest

import shuffling
from shuffling import (
    PLUGIN_MODULE,
    SEED_ENV_VAR,
    build_shuffle_invocation,
    derive_run_seed,
    read_seed_from_env,
    shuffle_items,
)


def test_derive_run_seed_is_deterministic():
    assert derive_run_seed(42, 3) == derive_run_seed(42, 3)


def test_derive_run_seed_varies_by_run_and_base():
    seeds = {derive_run_seed(42, i) for i in range(10)}
    assert len(seeds) == 10
    assert derive_run_seed(1, 0) != derive_run_seed(2, 0)


def test_derive_run_seed_rejects_negative_index():
    with pytest.raises(ValueError):
        derive_run_seed(1, -1)


def test_shuffle_items_is_deterministic_permutation():
    original = list(range(50))
    first = list(original)
    second = list(original)
    shuffle_items(first, 1234)
    shuffle_items(second, 1234)
    assert first == second
    assert sorted(first) == original
    assert first != original


def test_read_seed_from_env_handles_missing_and_blank():
    assert read_seed_from_env({}) is None
    assert read_seed_from_env({SEED_ENV_VAR: "  "}) is None
    assert read_seed_from_env({SEED_ENV_VAR: "17"}) == 17


def test_read_seed_from_env_rejects_garbage():
    with pytest.raises(ValueError, match=SEED_ENV_VAR):
        read_seed_from_env({SEED_ENV_VAR: "abc"})


def test_build_invocation_disabled_strips_inherited_seed():
    args, env = build_shuffle_invocation(None, 0, {SEED_ENV_VAR: "5", "FOO": "bar"})
    assert args == []
    assert SEED_ENV_VAR not in env
    assert env["FOO"] == "bar"


def test_build_invocation_enabled_sets_plugin_and_seed():
    args, env = build_shuffle_invocation(7, 2, {"PYTHONPATH": "/existing"})
    assert args == ["-p", PLUGIN_MODULE]
    assert env[SEED_ENV_VAR] == str(derive_run_seed(7, 2))
    parts = env["PYTHONPATH"].split(os.pathsep)
    assert parts[0] == os.path.dirname(os.path.abspath(shuffling.__file__))
    assert "/existing" in parts


def test_build_invocation_does_not_duplicate_plugin_dir():
    plugin_dir = os.path.dirname(os.path.abspath(shuffling.__file__))
    _, env = build_shuffle_invocation(1, 0, {"PYTHONPATH": plugin_dir})
    assert env["PYTHONPATH"].split(os.pathsep).count(plugin_dir) == 1


def test_collection_hook_shuffles_when_seed_set(monkeypatch):
    monkeypatch.setenv(SEED_ENV_VAR, "99")
    items = list(range(20))
    expected = list(items)
    shuffle_items(expected, 99)
    shuffling.pytest_collection_modifyitems(None, None, items)
    assert items == expected


def test_collection_hook_noop_without_seed(monkeypatch):
    monkeypatch.delenv(SEED_ENV_VAR, raising=False)
    items = list(range(20))
    shuffling.pytest_collection_modifyitems(None, None, items)
    assert items == list(range(20))

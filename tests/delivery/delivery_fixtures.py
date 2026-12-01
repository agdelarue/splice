"""The delivery world fixtures, loaded by test modules with `pytest_plugins = ["delivery_fixtures"]`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from delivery_world import World, make_world, profiled_settings

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.fixture
def world(tmp_path: Path) -> World:
    return make_world(tmp_path)


@pytest.fixture
def world_factory(tmp_path_factory: pytest.TempPathFactory) -> Callable[[], World]:
    return lambda: make_world(tmp_path_factory.mktemp("queue-lock"))


@pytest.fixture
def profiled(tmp_path: Path) -> World:
    """A world whose repository configures execution profiles; its contracts declare Tier, Model and Budget."""
    return make_world(tmp_path, profiled_settings())

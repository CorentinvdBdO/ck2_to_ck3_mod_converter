"""Shared pytest setup.

The repo's committed tests pin Faerûn behaviour (its tables, its counts), so by
default every test runs with the Faerûn add-on layered over the core, exactly as
`addons/faerun/config.toml` configures a real run. A test that wants the bare
core (`tests/test_core_addon.py`) calls `layers.configure(())` itself.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ck2ck3 import layers

FAERUN_ADDON = Path(__file__).resolve().parents[1] / "addons" / "faerun"


# Module-scoped fixtures run before the per-test one below, so configure on import.
layers.configure([FAERUN_ADDON])


@pytest.fixture(autouse=True)
def _faerun_addon_layer():
    layers.configure([FAERUN_ADDON])
    yield
    # Leave the Faerun layer on: a later module-scoped fixture runs before this one.
    layers.configure([FAERUN_ADDON])

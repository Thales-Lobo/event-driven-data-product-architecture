"""Suite-wide wiring.

Each test layer lives in its own directory and takes its marker from it, so a test
cannot forget its marker and CI selects a layer with ``-m unit``, ``-m integration``
or ``-m e2e``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_LAYERS = ("unit", "integration", "e2e")
_ROOT = Path(__file__).parent


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        layer = item.path.relative_to(_ROOT).parts[0]
        if layer not in _LAYERS:
            raise pytest.UsageError(
                f"{item.nodeid}: tests live under tests/<layer>/, layer in {_LAYERS}"
            )
        item.add_marker(getattr(pytest.mark, layer))

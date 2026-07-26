"""Classify Tkinter tests as integration tests requiring a GUI runtime."""

import pytest


def pytest_collection_modifyitems(items):
    """Keep GUI/Tcl-dependent tests out of the headless fast-test gate."""
    integration = pytest.mark.integration
    for item in items:
        if "tests/gui" in item.nodeid.replace("\\", "/"):
            item.add_marker(integration)

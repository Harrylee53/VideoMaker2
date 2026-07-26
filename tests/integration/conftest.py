"""Classify tests in this directory as integration tests."""

import pytest


def pytest_collection_modifyitems(items):
    integration = pytest.mark.integration
    for item in items:
        if "tests/integration" in item.nodeid.replace("\\", "/"):
            item.add_marker(integration)

"""Tests for automatic Windows browser fallback used by video capture."""

from unittest import mock

import pytest

pytestmark = pytest.mark.integration

from playwright.sync_api import Error as PlaywrightError

from utils.browser_runtime import launch_compatible_chromium


def test_launch_prefers_playwright_chromium():
    browser_type = mock.MagicMock()
    expected = object()
    browser_type.launch.return_value = expected

    assert launch_compatible_chromium(browser_type, headless=True) is expected
    browser_type.launch.assert_called_once_with(headless=True)


def test_launch_falls_back_to_installed_edge(tmp_path):
    edge = tmp_path / "msedge.exe"
    edge.touch()
    browser_type = mock.MagicMock()
    expected = object()
    browser_type.launch.side_effect = [PlaywrightError("missing chromium"), expected]

    with mock.patch(
        "utils.browser_runtime._windows_browser_candidates",
        return_value=iter((("msedge", edge),)),
    ):
        result = launch_compatible_chromium(browser_type, headless=True, timeout=1000)

    assert result is expected
    assert browser_type.launch.call_args_list[-1] == mock.call(
        channel="msedge", headless=True, timeout=1000
    )

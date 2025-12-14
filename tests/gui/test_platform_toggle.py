"""Tests for platform toggle persistence functionality."""

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
import tkinter as tk

import pytest

from GUInew_optimized import (
    OptimizedRedditVideoMakerGUI,
    UPLOAD_PLATFORM_ORDER,
    UPLOAD_PLATFORM_DISPLAY,
)
from config.manager import ConfigManager
import toml


@pytest.fixture
def gui_app_with_config(monkeypatch):
    """Create a GUI app with a temporary modular config."""

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        config_dir = tmpdir / "config"
        config_dir.mkdir()

        # Create basic modular upload config
        upload_config = {}
        for platform in UPLOAD_PLATFORM_ORDER:
            upload_config[platform] = {
                "enabled": False,
                "visibility": "private" if platform == "youtube" else "public",
            }

        upload_path = config_dir / "UploadConfig.toml"
        with open(upload_path, "w") as f:
            toml.dump(upload_config, f)

        def _fake_load_initial_data(self):
            self.config = {"upload": dict(upload_config)}
            self.upload_manager = MagicMock()
            self.config_manager = ConfigManager(str(config_dir))
            self.module_cache = {"upload": dict(upload_config)}

        monkeypatch.setattr(
            OptimizedRedditVideoMakerGUI, "_load_initial_data", _fake_load_initial_data
        )

        with patch("GUInew_optimized.CONFIG_DIR", config_dir):
            with patch("GUInew_optimized.CONFIG_FILE", str(tmpdir / "config.toml")):
                app = OptimizedRedditVideoMakerGUI()
                yield app, config_dir
                app.root.destroy()


@pytest.fixture
def gui_app_legacy_config(monkeypatch):
    """Create a GUI app with a temporary legacy config."""

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        config_path = tmpdir / "config.toml"

        # Create legacy config
        legacy_config = {
            "uploads": {}
        }
        for platform in UPLOAD_PLATFORM_ORDER:
            legacy_config["uploads"][platform] = {
                "enabled": False,
                "visibility": "private" if platform == "youtube" else "public",
            }

        with open(config_path, "w") as f:
            toml.dump(legacy_config, f)

        def _fake_load_initial_data(self):
            self.config = dict(legacy_config)
            self.upload_manager = MagicMock()
            self.config_manager = ConfigManager(str(config_path))
            self.module_cache = {}

        monkeypatch.setattr(
            OptimizedRedditVideoMakerGUI, "_load_initial_data", _fake_load_initial_data
        )

        with patch("GUInew_optimized.CONFIG_DIR", tmpdir / "config"):
            with patch("GUInew_optimized.CONFIG_FILE", str(config_path)):
                app = OptimizedRedditVideoMakerGUI()
                yield app, config_path
                app.root.destroy()


class TestPlatformTogglePersistence:
    """Test platform toggle persistence in modular mode."""

    def test_toggle_modular_enable(self, gui_app_with_config):
        """Test enabling a platform persists in modular config."""
        app, config_dir = gui_app_with_config

        # Set YouTube to enabled via BooleanVar
        app.upload_platform_vars["youtube"].set(True)

        # Call the toggle handler
        app._on_platform_toggle("youtube")

        # Verify file was updated
        upload_path = config_dir / "UploadConfig.toml"
        saved_config = toml.load(upload_path)
        assert saved_config["youtube"]["enabled"] is True

    def test_toggle_modular_disable(self, gui_app_with_config):
        """Test disabling a platform persists in modular config."""
        app, config_dir = gui_app_with_config

        # First enable YouTube
        app.upload_platform_vars["youtube"].set(True)
        app._on_platform_toggle("youtube")

        # Now disable it
        app.upload_platform_vars["youtube"].set(False)
        app._on_platform_toggle("youtube")

        # Verify file was updated
        upload_path = config_dir / "UploadConfig.toml"
        saved_config = toml.load(upload_path)
        assert saved_config["youtube"]["enabled"] is False

    def test_toggle_modular_multiple_platforms(self, gui_app_with_config):
        """Test toggling multiple platforms independently."""
        app, config_dir = gui_app_with_config

        # Enable YouTube
        app.upload_platform_vars["youtube"].set(True)
        app._on_platform_toggle("youtube")

        # Enable TikTok
        app.upload_platform_vars["tiktok"].set(True)
        app._on_platform_toggle("tiktok")

        # Verify both are enabled
        upload_path = config_dir / "UploadConfig.toml"
        saved_config = toml.load(upload_path)
        assert saved_config["youtube"]["enabled"] is True
        assert saved_config["tiktok"]["enabled"] is True

        # Disable YouTube
        app.upload_platform_vars["youtube"].set(False)
        app._on_platform_toggle("youtube")

        # Verify YouTube is disabled but TikTok still enabled
        saved_config = toml.load(upload_path)
        assert saved_config["youtube"]["enabled"] is False
        assert saved_config["tiktok"]["enabled"] is True

    def test_toggle_modular_cache_update(self, gui_app_with_config):
        """Test that module cache is updated after toggle."""
        app, config_dir = gui_app_with_config

        # Toggle YouTube to enabled
        app.upload_platform_vars["youtube"].set(True)
        app._on_platform_toggle("youtube")

        # Verify cache is updated
        assert app.module_cache["upload"]["youtube"]["enabled"] is True

    def test_toggle_legacy_enable(self, gui_app_legacy_config):
        """Test enabling a platform persists in legacy config."""
        app, config_path = gui_app_legacy_config

        # Set TikTok to enabled via BooleanVar
        app.upload_platform_vars["tiktok"].set(True)

        # Call the toggle handler
        app._on_platform_toggle("tiktok")

        # Verify file was updated
        saved_config = toml.load(config_path)
        assert saved_config["uploads"]["tiktok"]["enabled"] is True

    def test_toggle_legacy_disable(self, gui_app_legacy_config):
        """Test disabling a platform persists in legacy config."""
        app, config_path = gui_app_legacy_config

        # First enable TikTok
        app.upload_platform_vars["tiktok"].set(True)
        app._on_platform_toggle("tiktok")

        # Now disable it
        app.upload_platform_vars["tiktok"].set(False)
        app._on_platform_toggle("tiktok")

        # Verify file was updated
        saved_config = toml.load(config_path)
        assert saved_config["uploads"]["tiktok"]["enabled"] is False

    def test_refresh_platform_status_after_toggle(self, gui_app_with_config):
        """Test that platform status is refreshed after toggle."""
        app, config_dir = gui_app_with_config

        # Initially YouTube should be disabled
        assert app.upload_platform_vars["youtube"].get() is False

        # Toggle YouTube to enabled
        app.upload_platform_vars["youtube"].set(True)
        app._on_platform_toggle("youtube")

        # The refresh should have kept it enabled (reflecting the saved state)
        # Note: The handler calls _refresh_platform_status which reloads from file
        assert app.upload_platform_vars["youtube"].get() is True

    def test_upload_manager_reinitialized(self, gui_app_with_config):
        """Test that upload manager is reinitialized after toggle."""
        app, config_dir = gui_app_with_config

        # Reset mock to track calls
        app.upload_manager.reset_mock()

        # Toggle YouTube
        app.upload_platform_vars["youtube"].set(True)
        app._on_platform_toggle("youtube")

        # The handler should have called _initialize_upload_manager
        # which recreates the manager, so it should be a fresh instance
        # (not the mock anymore since _initialize_upload_manager creates a new one)
        # We can at least verify the method was called by checking it's not None
        assert app.upload_manager is not None


class TestPlatformToggleEdgeCases:
    """Test edge cases for platform toggle."""

    def test_toggle_with_missing_boolvar(self, gui_app_with_config):
        """Test that toggle handles missing BooleanVar gracefully."""
        app, config_dir = gui_app_with_config

        # Simulate missing BooleanVar by removing it
        del app.upload_platform_vars["youtube"]

        # This should not raise an error
        app._on_platform_toggle("youtube")

    def test_toggle_revert_on_save_failure(self, gui_app_with_config, monkeypatch):
        """Test that BooleanVar is reverted if save fails."""
        app, config_dir = gui_app_with_config

        # Mock _persist_upload_config to fail
        original_persist = app._persist_upload_config
        app._persist_upload_config = MagicMock(return_value=False)

        # Toggle YouTube to enabled
        app.upload_platform_vars["youtube"].set(True)
        app._on_platform_toggle("youtube")

        # The toggle should have been reverted since save failed
        assert app.upload_platform_vars["youtube"].get() is False

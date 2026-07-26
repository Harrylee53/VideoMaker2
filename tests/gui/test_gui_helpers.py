"""Unit tests for GUI helper functions."""

import datetime
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.integration


class TestGUIHelpers:
    """Test suite for GUI helper functions."""

    @pytest.fixture
    def gui_app(self):
        """Create a minimal GUI instance for testing."""
        # Mock tkinter before importing
        with patch('tkinter.Tk'), \
             patch('tkinter.ttk.Notebook'), \
             patch('GUInew_optimized.VOICE_MANAGER_AVAILABLE', False):
            from GUInew_optimized import OptimizedRedditVideoMakerGUI
            # Mock the heavy initialization parts
            with patch.object(OptimizedRedditVideoMakerGUI, '_setup_ui'), \
                 patch.object(OptimizedRedditVideoMakerGUI, '_load_initial_data'), \
                 patch.object(OptimizedRedditVideoMakerGUI, '_setup_fonts'), \
                 patch.object(OptimizedRedditVideoMakerGUI, '_setup_gui_logging'):
                app = OptimizedRedditVideoMakerGUI()
                app.notebook = MagicMock()
                yield app

    @pytest.fixture
    def temp_credential_file(self, tmp_path):
        """Create a temporary credential file with content."""
        cred_file = tmp_path / "test_token.txt"
        cred_file.write_text("test_token_content")
        return cred_file

    @pytest.fixture
    def empty_credential_file(self, tmp_path):
        """Create an empty temporary credential file."""
        cred_file = tmp_path / "empty_token.txt"
        cred_file.write_text("")
        return cred_file

    def test_format_platform_status_disabled(self, gui_app):
        """Test status formatting for disabled platforms."""
        config = {"enabled": False}
        status = gui_app._format_platform_status("youtube", config)
        assert status == "Status: Disabled"

    def test_format_platform_status_enabled_no_token_path(self, gui_app):
        """Test status formatting when no token path is configured."""
        config = {"enabled": True}
        status = gui_app._format_platform_status("youtube", config)
        assert status == "Status: Enabled (no token path configured)"

    def test_format_platform_status_enabled_missing_token_path(self, gui_app):
        """Test status formatting when token path is missing from config."""
        config = {"enabled": True, "refresh_token_path": ""}
        status = gui_app._format_platform_status("youtube", config)
        assert status == "Status: Enabled (missing refresh_token_path)"

    def test_format_platform_status_file_not_found(self, gui_app, tmp_path):
        """Test status formatting when credential file doesn't exist."""
        non_existent_file = tmp_path / "non_existent.txt"
        config = {"enabled": True, "refresh_token_path": str(non_existent_file)}
        
        status = gui_app._format_platform_status("youtube", config)
        assert status == "Status: Enabled (credentials file not found)"

    def test_format_platform_status_empty_file(self, gui_app, empty_credential_file):
        """Test status formatting when credential file exists but is empty."""
        config = {"enabled": True, "refresh_token_path": str(empty_credential_file)}
        
        status = gui_app._format_platform_status("youtube", config)
        assert status == "Status: Enabled (credentials file empty)"

    def test_format_platform_status_valid_file_recent(self, gui_app, temp_credential_file):
        """Test status formatting with valid recent credential file."""
        # Set file modification time to 5 minutes ago
        five_minutes_ago = datetime.datetime.now() - datetime.timedelta(minutes=5)
        temp_credential_file.touch()
        
        # Mock the file modification time
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=five_minutes_ago.timestamp(),
                st_size=len(temp_credential_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(temp_credential_file)}
            status = gui_app._format_platform_status("youtube", config)
            assert "Status: Enabled (credentials found, updated 5 minutes ago)" in status

    def test_format_platform_status_valid_file_hours_ago(self, gui_app, temp_credential_file):
        """Test status formatting with credential file modified hours ago."""
        # Set file modification time to 3 hours ago
        three_hours_ago = datetime.datetime.now() - datetime.timedelta(hours=3)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=three_hours_ago.timestamp(),
                st_size=len(temp_credential_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(temp_credential_file)}
            status = gui_app._format_platform_status("youtube", config)
            assert "Status: Enabled (credentials found, updated 3 hours ago)" in status

    def test_format_platform_status_valid_file_days_ago(self, gui_app, temp_credential_file):
        """Test status formatting with credential file modified days ago."""
        # Set file modification time to 5 days ago
        five_days_ago = datetime.datetime.now() - datetime.timedelta(days=5)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=five_days_ago.timestamp(),
                st_size=len(temp_credential_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(temp_credential_file)}
            status = gui_app._format_platform_status("youtube", config)
            assert "Status: Enabled (credentials found, updated 5 days ago)" in status

    def test_format_platform_status_valid_file_weeks_ago(self, gui_app, temp_credential_file):
        """Test status formatting with credential file modified weeks ago."""
        # Set file modification time to 2 weeks ago
        two_weeks_ago = datetime.datetime.now() - datetime.timedelta(weeks=2)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=two_weeks_ago.timestamp(),
                st_size=len(temp_credential_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(temp_credential_file)}
            status = gui_app._format_platform_status("youtube", config)
            assert "Status: Enabled (credentials found, updated 2 weeks ago)" in status

    def test_format_platform_status_valid_file_months_ago(self, gui_app, temp_credential_file):
        """Test status formatting with credential file modified months ago."""
        # Set file modification time to 2 months ago
        two_months_ago = datetime.datetime.now() - datetime.timedelta(days=60)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=two_months_ago.timestamp(),
                st_size=len(temp_credential_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(temp_credential_file)}
            status = gui_app._format_platform_status("youtube", config)
            assert "Status: Enabled (credentials found, updated 2 months ago)" in status

    def test_format_platform_status_all_platforms(self, gui_app, temp_credential_file):
        """Test status formatting works for all supported platforms."""
        # Mock recent file modification
        recent_time = datetime.datetime.now() - datetime.timedelta(minutes=10)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=recent_time.timestamp(),
                st_size=len(temp_credential_file.read_text())
            )
            
            platforms_config = {
                "youtube": {"enabled": True, "refresh_token_path": str(temp_credential_file)},
                "tiktok": {"enabled": True, "session_id_path": str(temp_credential_file)},
                "instagram": {"enabled": True, "auth_token_path": str(temp_credential_file)},
                "facebook": {"enabled": True, "access_token_path": str(temp_credential_file)},
            }
            
            for platform, config in platforms_config.items():
                status = gui_app._format_platform_status(platform, config)
                assert "Status: Enabled (credentials found, updated 10 minutes ago)" in status
                # Verify platform-specific token path is mentioned when missing
                config_missing = config.copy()
                config_missing.pop(list(config.keys())[1])  # Remove the token path
                status_missing = gui_app._format_platform_status(platform, config_missing)
                assert "(missing " in status_missing

    def test_format_platform_status_file_stat_error(self, gui_app, temp_credential_file):
        """Test status formatting when file stat raises an exception."""
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.side_effect = OSError("Permission denied")
            
            config = {"enabled": True, "refresh_token_path": str(temp_credential_file)}
            status = gui_app._format_platform_status("youtube", config)
            assert status == "Status: Enabled (credentials found, status unknown)"

    def test_resolve_secret_path_absolute(self, gui_app, tmp_path):
        """Test resolving absolute secret paths."""
        absolute_path = tmp_path / "absolute_secret.txt"
        resolved = gui_app._resolve_secret_path(str(absolute_path))
        assert resolved == absolute_path.resolve()

    def test_resolve_secret_path_relative(self, gui_app):
        """Test resolving relative secret paths."""
        relative_path = "secrets/test.txt"
        resolved = gui_app._resolve_secret_path(relative_path)
        # Should resolve relative to BASE_DIR
        from GUInew_optimized import BASE_DIR
        expected = (BASE_DIR / relative_path).resolve()
        assert resolved == expected

    def test_resolve_secret_path_empty(self, gui_app):
        """Test resolving empty secret paths."""
        resolved = gui_app._resolve_secret_path("")
        assert resolved is None

    def test_resolve_secret_path_none(self, gui_app):
        """Test resolving None secret paths."""
        resolved = gui_app._resolve_secret_path(None)
        assert resolved is None

    def test_get_automation_content_all_platforms(self, gui_app):
        """Test that automation content is available for all platforms."""
        platforms = ["youtube", "tiktok", "instagram", "facebook"]
        
        for platform in platforms:
            content = gui_app._get_automation_content(platform)
            assert content is not None
            assert len(content) > 50  # Should have substantial content
            assert "automation" in content.lower() or "oauth" in content.lower()
            # Should mention requirements
            assert "requirements" in content.lower()

    def test_get_automation_content_unknown_platform(self, gui_app):
        """Test automation content for unknown platform."""
        content = gui_app._get_automation_content("unknown_platform")
        assert content == "Automation features are not yet available for this platform."

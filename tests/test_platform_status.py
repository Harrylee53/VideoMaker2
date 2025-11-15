"""Unit tests for platform status formatting helper functions."""

import datetime
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

# Import just the functions we need to test
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# Mock the imports that would fail in headless environment
sys.modules['tkinter'] = MagicMock()
sys.modules['tkinter.ttk'] = MagicMock()
sys.modules['tkinter.messagebox'] = MagicMock()
sys.modules['tkinter.font'] = MagicMock()
sys.modules['tkinter.scrolledtext'] = MagicMock()
sys.modules['tkinter.simpledialog'] = MagicMock()
sys.modules['tkinter.filedialog'] = MagicMock()

# Now import our functions
from GUInew_optimized import _format_platform_status, _resolve_secret_path
from GUInew_optimized import UPLOAD_PLATFORM_ORDER, UPLOAD_PLATFORM_DISPLAY, BASE_DIR


def test_format_platform_status_disabled():
    """Test status formatting for disabled platforms."""
    config = {"enabled": False}
    status = _format_platform_status(None, "youtube", config)
    assert status == "Status: Disabled"


def test_format_platform_status_enabled_no_token_path():
    """Test status formatting when no token path is configured."""
    config = {"enabled": True}
    status = _format_platform_status(None, "youtube", config)
    assert status == "Status: Enabled (no token path configured)"


def test_format_platform_status_enabled_missing_token_path():
    """Test status formatting when token path is missing from config."""
    config = {"enabled": True, "refresh_token_path": ""}
    status = _format_platform_status(None, "youtube", config)
    assert status == "Status: Enabled (missing refresh_token_path)"


def test_format_platform_status_file_not_found():
    """Test status formatting when credential file doesn't exist."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        non_existent_file = Path(tmp_dir) / "non_existent.txt"
        config = {"enabled": True, "refresh_token_path": str(non_existent_file)}
        
        status = _format_platform_status(None, "youtube", config)
        assert status == "Status: Enabled (credentials file not found)"


def test_format_platform_status_empty_file():
    """Test status formatting when credential file exists but is empty."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        empty_file = Path(tmp_dir) / "empty_token.txt"
        empty_file.write_text("")
        config = {"enabled": True, "refresh_token_path": str(empty_file)}
        
        status = _format_platform_status(None, "youtube", config)
        assert status == "Status: Enabled (credentials file empty)"


def test_format_platform_status_valid_file_recent():
    """Test status formatting with valid recent credential file."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        # Mock file modification time to 5 minutes ago
        five_minutes_ago = datetime.datetime.now() - datetime.timedelta(minutes=5)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=five_minutes_ago.timestamp(),
                st_size=len(cred_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(cred_file)}
            status = _format_platform_status(None, "youtube", config)
            assert "Status: Enabled (credentials found, updated 5 minutes ago)" in status


def test_format_platform_status_valid_file_hours_ago():
    """Test status formatting with credential file modified hours ago."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        # Mock file modification time to 3 hours ago
        three_hours_ago = datetime.datetime.now() - datetime.timedelta(hours=3)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=three_hours_ago.timestamp(),
                st_size=len(cred_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(cred_file)}
            status = _format_platform_status(None, "youtube", config)
            assert "Status: Enabled (credentials found, updated 3 hours ago)" in status


def test_format_platform_status_valid_file_days_ago():
    """Test status formatting with credential file modified days ago."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        # Mock file modification time to 5 days ago
        five_days_ago = datetime.datetime.now() - datetime.timedelta(days=5)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=five_days_ago.timestamp(),
                st_size=len(cred_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(cred_file)}
            status = _format_platform_status(None, "youtube", config)
            assert "Status: Enabled (credentials found, updated 5 days ago)" in status


def test_format_platform_status_valid_file_weeks_ago():
    """Test status formatting with credential file modified weeks ago."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        # Mock file modification time to 2 weeks ago
        two_weeks_ago = datetime.datetime.now() - datetime.timedelta(weeks=2)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=two_weeks_ago.timestamp(),
                st_size=len(cred_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(cred_file)}
            status = _format_platform_status(None, "youtube", config)
            assert "Status: Enabled (credentials found, updated 2 weeks ago)" in status


def test_format_platform_status_valid_file_months_ago():
    """Test status formatting with credential file modified months ago."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        # Mock file modification time to 2 months ago
        two_months_ago = datetime.datetime.now() - datetime.timedelta(days=60)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=two_months_ago.timestamp(),
                st_size=len(cred_file.read_text())
            )
            
            config = {"enabled": True, "refresh_token_path": str(cred_file)}
            status = _format_platform_status(None, "youtube", config)
            assert "Status: Enabled (credentials found, updated 2 months ago)" in status


def test_format_platform_status_all_platforms():
    """Test status formatting works for all supported platforms."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        # Mock recent file modification
        recent_time = datetime.datetime.now() - datetime.timedelta(minutes=10)
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.return_value = MagicMock(
                st_mtime=recent_time.timestamp(),
                st_size=len(cred_file.read_text())
            )
            
            platforms_config = {
                "youtube": {"enabled": True, "refresh_token_path": str(cred_file)},
                "tiktok": {"enabled": True, "session_id_path": str(cred_file)},
                "instagram": {"enabled": True, "auth_token_path": str(cred_file)},
                "facebook": {"enabled": True, "access_token_path": str(cred_file)},
            }
            
            for platform, config in platforms_config.items():
                status = _format_platform_status(None, platform, config)
                assert "Status: Enabled (credentials found, updated 10 minutes ago)" in status


def test_format_platform_status_file_stat_error():
    """Test status formatting when file stat raises an exception."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        cred_file = Path(tmp_dir) / "test_token.txt"
        cred_file.write_text("test_token_content")
        
        with patch.object(Path, 'stat') as mock_stat:
            mock_stat.side_effect = OSError("Permission denied")
            
            config = {"enabled": True, "refresh_token_path": str(cred_file)}
            status = _format_platform_status(None, "youtube", config)
            assert status == "Status: Enabled (credentials found, status unknown)"


def test_resolve_secret_path_absolute():
    """Test resolving absolute secret paths."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        absolute_path = Path(tmp_dir) / "absolute_secret.txt"
        absolute_path.write_text("test")
        resolved = _resolve_secret_path(None, str(absolute_path))
        assert resolved == absolute_path.resolve()


def test_resolve_secret_path_relative():
    """Test resolving relative secret paths."""
    relative_path = "secrets/test.txt"
    resolved = _resolve_secret_path(None, relative_path)
    # Should resolve relative to BASE_DIR
    expected = (BASE_DIR / relative_path).resolve()
    assert resolved == expected


def test_resolve_secret_path_empty():
    """Test resolving empty secret paths."""
    resolved = _resolve_secret_path(None, "")
    assert resolved is None


def test_resolve_secret_path_none():
    """Test resolving None secret paths."""
    resolved = _resolve_secret_path(None, None)
    assert resolved is None
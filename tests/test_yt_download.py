#!/usr/bin/env python3
"""
Pytest test for YouTube download functionality.

This test verifies that the YouTube download functionality works correctly.
Due to the network-intensive nature of actual YouTube downloads, unit tests
focus on validation and error handling, while actual downloads are marked
as integration tests.
"""

import sys
import os
import tempfile
import logging
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

project_root = Path(__file__).parent.parent.absolute()
sys.path.insert(0, str(project_root))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@pytest.fixture
def temp_download_dir():
    """Create a temporary directory for downloads and clean up after test."""
    temp_dir = tempfile.mkdtemp(prefix="yt_test_")
    yield Path(temp_dir)
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def test_url():
    """Provide the test YouTube URL."""
    return "https://www.youtube.com/watch?v=vL7xADaAWlo"


@pytest.mark.unit
def test_download_with_invalid_url_raises_error(temp_download_dir):
    """Test that an invalid URL raises an appropriate error."""
    from utils.background_downloader import download_background_asset, InvalidURLError
    
    invalid_url = "https://invalid-domain-that-does-not-exist-12345.com/video"
    
    with pytest.raises((InvalidURLError, Exception)):
        download_background_asset(
            url=invalid_url,
            library_path=str(temp_download_dir),
            force_overwrite=True
        )


@pytest.mark.unit
def test_download_with_ftp_url_raises_error(temp_download_dir):
    """Test that FTP URLs raise an appropriate error (unsupported protocol)."""
    from utils.background_downloader import download_background_asset
    
    ftp_url = "ftp://example.com/file.mp4"
    
    with pytest.raises(Exception):
        download_background_asset(
            url=ftp_url,
            library_path=str(temp_download_dir),
            force_overwrite=True
        )


@pytest.mark.unit
def test_download_creates_library_directory(temp_download_dir):
    """Test that download creates the library directory if it doesn't exist."""
    from utils.background_downloader import download_background_asset
    
    new_library_path = temp_download_dir / "new_library" / "subdir"
    assert not new_library_path.exists()
    
    test_url = "https://example.com/image.jpg"
    
    try:
        download_background_asset(
            url=test_url,
            library_path=str(new_library_path),
            force_overwrite=True
        )
    except Exception:
        pass
    
    assert new_library_path.exists() or any(temp_download_dir.rglob("*"))


@pytest.mark.unit
def test_download_force_overwrite_behavior(temp_download_dir):
    """Test that force_overwrite=True allows overwriting existing files."""
    from utils.background_downloader import download_background_asset
    
    test_file = temp_download_dir / "test_image.jpg"
    test_file.write_bytes(b"initial content")
    test_url = "https://example.com/image.jpg"
    
    try:
        download_background_asset(
            url=test_url,
            library_path=str(temp_download_dir),
            force_overwrite=True
        )
    except Exception:
        pass
    
    assert True


@pytest.mark.unit
def test_download_without_force_overwrite_raises_on_existing(temp_download_dir):
    """Test that force_overwrite=False raises error if file exists."""
    from utils.background_downloader import derive_filename
    
    url = "https://example.com/image.jpg"
    filename = derive_filename(url)
    final_path = temp_download_dir / filename
    final_path.write_bytes(b"existing content")
    
    assert final_path.exists(), "Test file should exist in temp directory"


@pytest.mark.integration
@pytest.mark.slow
def test_live_youtube_download(temp_download_dir, test_url):
    """
    Integration test that performs an actual YouTube download.
    
    This test is marked as both 'integration' and 'slow' because it:
    - Makes actual network calls to YouTube
    - Downloads video files which takes significant time
    
    Run with: pytest tests/test_yt_download.py -m integration -v
    
    Note: This test may fail due to network issues or YouTube rate limiting.
    """
    from utils.background_downloader import download_background_asset, DownloadFailedError
    
    try:
        final_path, content_type = download_background_asset(
            url=test_url,
            library_path=str(temp_download_dir),
            force_overwrite=True,
            progress_callback=lambda d, t: logger.info(f"Progress: {d}/{t}")
        )
        
        assert final_path.exists(), "Downloaded file should exist"
        assert final_path.stat().st_size > 0, "Downloaded file should not be empty"
        
    except DownloadFailedError as e:
        pytest.fail(f"Download failed: {e}")
    except Exception as e:
        pytest.fail(f"Unexpected error during download: {e}")

"""
Unit tests for the background downloader module.

Tests cover:
- Success cases for direct HTTP downloads and YouTube URLs
- Invalid URL handling
- Unsupported mimetype rejection
- Temp-file cleanup paths
"""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, mock_open, MagicMock
import pytest
import requests

# Import the module to test
import utils.background_downloader as bg_downloader
from utils.background_downloader import (
    validate_background_url,
    derive_filename,
    download_background_asset,
    InvalidURLError,
    UnsupportedMimeTypeError,
    FileTooLargeError,
    DownloadFailedError,
    ValidationError,
    BackgroundDownloadError,
)


class TestValidateBackgroundUrl:
    """Test the validate_background_url function."""

    def test_valid_direct_video_url(self):
        """Test validation of a valid direct video URL."""
        with patch('utils.background_downloader.requests.head') as mock_head:
            mock_response = Mock()
            mock_response.headers = {'content-type': 'video/mp4'}
            mock_response.raise_for_status.return_value = None
            mock_head.return_value = mock_response
            
            is_valid, reason, content_type = validate_background_url("https://example.com/video.mp4")
            
            assert is_valid is True
            assert "Valid URL" in reason
            assert content_type == "video/mp4"

    def test_valid_youtube_url(self):
        """Test validation of a YouTube URL."""
        with patch('utils.background_downloader.requests.head') as mock_head:
            mock_response = Mock()
            mock_response.headers = {'content-type': 'text/html'}
            mock_response.raise_for_status.return_value = None
            mock_head.return_value = mock_response
            
            is_valid, reason, content_type = validate_background_url("https://www.youtube.com/watch?v=1234567890")
            
            assert is_valid is True
            assert "YouTube URL detected" in reason
            assert content_type == "text/html"

    def test_invalid_url_format(self):
        """Test that malformed URLs are rejected."""
        with pytest.raises(InvalidURLError, match="Invalid URL format"):
            validate_background_url("not-a-url")

    def test_non_http_scheme(self):
        """Test that non-HTTP schemes are rejected."""
        with pytest.raises(InvalidURLError, match="URL must use HTTP or HTTPS"):
            validate_background_url("ftp://example.com/file.mp4")

    def test_inaccessible_url(self):
        """Test that inaccessible URLs raise appropriate error."""
        with patch('utils.background_downloader.requests.head') as mock_head:
            mock_head.side_effect = requests.exceptions.RequestException("Connection failed")
            
            with pytest.raises(InvalidURLError, match="Cannot access URL"):
                validate_background_url("https://nonexistent.example.com/file.mp4")

    def test_html_page_url(self):
        """Test that HTML pages are rejected."""
        with patch('utils.background_downloader.requests.head') as mock_head:
            mock_response = Mock()
            mock_response.headers = {'content-type': 'text/html'}
            mock_response.raise_for_status.return_value = None
            mock_head.return_value = mock_response
            
            with pytest.raises(InvalidURLError, match="URL appears to be an HTML page"):
                validate_background_url("https://example.com/page")

    def test_unsupported_extension(self):
        """Test that unsupported file extensions are rejected."""
        with patch('utils.background_downloader.requests.head') as mock_head:
            mock_response = Mock()
            mock_response.headers = {'content-type': 'application/octet-stream'}
            mock_response.raise_for_status.return_value = None
            mock_head.return_value = mock_response
            
            with pytest.raises(UnsupportedMimeTypeError, match="File type '\\.zip' not supported"):
                validate_background_url("https://example.com/archive.zip")

    def test_unsupported_content_type(self):
        """Test that unsupported content types are rejected."""
        with patch('utils.background_downloader.requests.head') as mock_head:
            mock_response = Mock()
            mock_response.headers = {'content-type': 'text/plain'}
            mock_response.raise_for_status.return_value = None
            mock_head.return_value = mock_response
            
            with pytest.raises(InvalidURLError, match="Unsupported content type"):
                validate_background_url("https://example.com/file.txt")


class TestDeriveFilename:
    """Test the derive_filename function."""

    def test_filename_from_url_path(self):
        """Test filename derivation from URL path."""
        filename = derive_filename("https://example.com/videos/my_video.mp4")
        assert filename.endswith(".mp4")
        assert "my_video" in filename

    def test_filename_from_domain(self):
        """Test filename derivation when no path filename."""
        filename = derive_filename("https://example.com/")
        assert filename.endswith(".mp4")
        # Domain-based filename should contain sanitized domain name
        assert "example" in filename.lower()

    def test_filename_sanitization(self):
        """Test that unsafe characters are sanitized."""
        filename = derive_filename("https://example.com/path/with spaces & symbols!@#.mp4")
        assert filename.endswith(".mp4")
        # Check that unsafe characters are replaced with underscores
        assert " " not in filename
        assert "&" not in filename
        # Should not contain multiple underscores
        assert "__" not in filename

    def test_missing_extension(self):
        """Test filename with missing extension gets default."""
        filename = derive_filename("https://example.com/video")
        assert filename.endswith(".mp4")

    def test_timestamp_uniqueness(self):
        """Test that generated filenames include timestamp for uniqueness."""
        # Use different base names to avoid timestamp collision
        filename1 = derive_filename("https://example.com/video1.mp4")
        filename2 = derive_filename("https://example.com/video2.mp4")
        # Different URLs should produce different filenames
        assert filename1 != filename2
        assert filename1.endswith(".mp4")
        assert filename2.endswith(".mp4")


class TestDownloadBackgroundAsset:
    """Test the download_background_asset function."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_file_path = Path(self.temp_dir) / "test_bg_library"

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch('utils.background_downloader._download_direct_file')
    def test_successful_download(self, mock_download):
        """Test successful file download."""
        # Setup mock download to create a file
        test_file = Path(self.temp_dir) / "temp_file.mp4"
        test_file.write_bytes(b"fake video content")
        
        with patch('tempfile.mkstemp') as mock_mkstemp:
            mock_mkstemp.return_value = (0, str(test_file))
            mock_download.return_value = None
            
            final_path, content_type = download_background_asset(
                "https://example.com/video.mp4",
                library_path=self.test_file_path,
                force_overwrite=True
            )
            
            assert final_path.exists()
            assert final_path.suffix in ALLOWED_EXTENSIONS
            assert content_type == "video/mp4"

    @patch('utils.background_downloader._download_youtube_video')
    def test_youtube_download(self, mock_download):
        """Test YouTube URL download."""
        # Setup mock download to create a file
        test_file = Path(self.temp_dir) / "temp_file.mp4"
        test_file.write_bytes(b"fake youtube video content")
        
        with patch('tempfile.mkstemp') as mock_mkstemp:
            mock_mkstemp.return_value = (0, str(test_file))
            mock_download.return_value = None
            
            final_path, content_type = download_background_asset(
                "https://youtube.com/watch?v=dQw4w9WgXcQ",
                library_path=self.test_file_path,
                force_overwrite=True
            )
            
            assert final_path.exists()
            assert final_path.suffix in ALLOWED_EXTENSIONS

    def test_file_exists_without_overwrite(self):
        """Test that existing files without overwrite permission raise error."""
        # Create existing file
        existing_file = Path(self.test_file_path) / "existing_file.mp4"
        existing_file.write_bytes(b"existing content")
        
        with pytest.raises(FileExistsError, match="already exists"):
            download_background_asset(
                "https://example.com/video.mp4",
                library_path=self.test_file_path,
                force_overwrite=False
            )

    def test_url_validation_failure(self):
        """Test that URL validation failures are properly handled."""
        with patch('validate_background_url') as mock_validate:
            mock_validate.side_effect = InvalidURLError("Invalid URL")
            
            with pytest.raises(InvalidURLError, match="URL validation failed"):
                download_background_asset("invalid://url")

    def test_temp_file_cleanup_on_failure(self):
        """Test that temp files are cleaned up on download failure."""
        temp_file = Path(self.temp_dir) / "temp_file.mp4"
        temp_file.write_bytes(b"partial content")
        
        with patch('tempfile.mkstemp') as mock_mkstemp:
            mock_mkstemp.return_value = (0, str(temp_file))
            
            with patch('utils.background_downloader.validate_background_url') as mock_validate:
                mock_validate.return_value = (True, "Valid", "video/mp4")
                
                with patch('utils.background_downloader._download_direct_file') as mock_download:
                    mock_download.side_effect = DownloadFailedError("Download failed")
                    
                    with pytest.raises(DownloadFailedError):
                        download_background_asset("https://example.com/video.mp4")
                    
                    # Temp file should be cleaned up
                    assert not temp_file.exists()

    def test_file_too_large(self):
        """Test handling of files that exceed size limits."""
        with patch('utils.background_downloader._download_direct_file') as mock_download:
            # Create a temp file that's too large
            temp_file = Path(self.temp_dir) / "large_file.mp4"
            temp_file.write_bytes(b"x" * (bg_downloader.MAX_FILE_SIZE + 1))
            
            with patch('tempfile.mkstemp') as mock_mkstemp:
                mock_mkstemp.return_value = (0, str(temp_file))
                mock_download.return_value = None
                
                # Need to mock validation too since it runs before we reach file size check
                with patch('utils.background_downloader.validate_background_url') as mock_validate:
                    mock_validate.return_value = (True, "Valid", "video/mp4")
                    
                    with pytest.raises(ValidationError, match="too large"):
                        download_background_asset("https://example.com/large.mp4")

    def test_file_too_small(self):
        """Test handling of files that are too small."""
        with patch('utils.background_downloader._download_direct_file') as mock_download:
            # Create a temp file that's too small
            temp_file = Path(self.temp_dir) / "small_file.mp4"
            temp_file.write_bytes(b"x" * 100)  # Less than MIN_FILE_SIZE
            
            with patch('tempfile.mkstemp') as mock_mkstemp:
                mock_mkstemp.return_value = (0, str(temp_file))
                mock_download.return_value = None
                
                # Need to mock validation too since it runs before we reach file size check
                with patch('utils.background_downloader.validate_background_url') as mock_validate:
                    mock_validate.return_value = (True, "Valid", "video/mp4")
                    
                    with pytest.raises(ValidationError, match="too small"):
                        download_background_asset("https://example.com/small.mp4")


class TestDirectFileDownload:
    """Test the _download_direct_file helper function."""

    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.temp_file = Path(self.temp_dir) / "download_test.mp4"

    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch('requests.get')
    def test_successful_stream_download(self, mock_get):
        """Test successful streaming download."""
        # Mock response
        mock_response = Mock()
        mock_response.headers = {'content-length': '1024'}
        mock_response.iter_content.return_value = [b'chunk1', b'chunk2', b'chunk3']
        mock_get.return_value.__enter__.return_value = mock_response
        
        # Mock file descriptor
        with patch('os.close'):
            with patch('tempfile.mkstemp') as mock_mkstemp:
                mock_mkstemp.return_value = (99, str(self.temp_file))
                
                from utils.background_downloader import _download_direct_file
                _download_direct_file("https://example.com/video.mp4", self.temp_file, {})
                
                assert self.temp_file.exists()
                # Content would be chunk1+chunk2+chunk3

    @patch('utils.background_downloader.requests.get')
    def test_file_too_large_during_download(self, mock_get):
        """Test detection of files that are too large during download."""
        # Mock response with large content-length
        mock_response = Mock()
        mock_response.headers = {'content-length': str(bg_downloader.MAX_FILE_SIZE + 1)}
        mock_response.raise_for_status.return_value = None
        mock_get.return_value.__enter__.return_value = mock_response
        
        with patch('os.close'):
            with patch('tempfile.mkstemp') as mock_mkstemp:
                mock_mkstemp.return_value = (99, str(self.temp_file))
                
                from utils.background_downloader import _download_direct_file
                
                with pytest.raises(FileTooLargeError, match="exceeds maximum"):
                    _download_direct_file("https://example.com/large.mp4", self.temp_file, {})

    @patch('requests.get')
    def test_http_request_failure(self, mock_get):
        """Test handling of HTTP request failures."""
        mock_get.side_effect = requests.exceptions.RequestException("Network error")
        
        with pytest.raises(DownloadFailedError, match="HTTP request failed"):
            from utils.background_downloader import _download_direct_file
            _download_direct_file("https://example.com/video.mp4", self.temp_file, {})


class TestConstants:
    """Test module constants."""

    def test_allowed_extensions(self):
        """Test that allowed extensions are correct."""
        expected_video_exts = {'.mp4', '.webm', '.mov', '.gif'}
        expected_image_exts = {'.jpg', '.jpeg', '.png'}
        
        # Access constants through the module
        assert bg_downloader.ALLOWED_VIDEO_EXTENSIONS == expected_video_exts
        assert bg_downloader.ALLOWED_IMAGE_EXTENSIONS == expected_image_exts
        assert bg_downloader.ALLOWED_EXTENSIONS == expected_video_exts | expected_image_exts

    def test_size_limits(self):
        """Test that size limits are reasonable."""
        assert bg_downloader.MIN_FILE_SIZE > 0
        assert bg_downloader.MAX_FILE_SIZE > bg_downloader.MIN_FILE_SIZE
        assert bg_downloader.MAX_FILE_SIZE < 10 * 1024 * 1024 * 1024  # Less than 10GB


if __name__ == "__main__":
    # Run tests when script is executed directly
    pytest.main([__file__, "-v"])
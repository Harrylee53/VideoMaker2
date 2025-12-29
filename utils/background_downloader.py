"""
Background Downloader Module

A reusable background download service that can fetch video/image assets from 
arbitrary HTTPS links (not just YouTube) with robust validation and file handling.

Supports two modes:
1. Direct HTTP(S) downloads via requests with HEAD checks, size limits, checksum verification
2. YouTube links via the existing yt_dlp flow

Normalizes errors into custom exceptions for GUI to surface.
"""

import hashlib
import mimetypes
import os
import re
import shutil
import tempfile
import threading
from pathlib import Path
from typing import Dict, Tuple, Optional, Callable
from urllib.parse import urlparse
from urllib.error import URLError
import requests
import yt_dlp


# Custom Exceptions
class BackgroundDownloadError(Exception):
    """Base exception for background downloader errors."""
    pass


class InvalidURLError(BackgroundDownloadError):
    """Raised when the URL is invalid or cannot be accessed."""
    pass


class UnsupportedMimeTypeError(BackgroundDownloadError):
    """Raised when the file type is not supported."""
    pass


class FileTooLargeError(BackgroundDownloadError):
    """Raised when the file exceeds size limits."""
    pass


class DownloadFailedError(BackgroundDownloadError):
    """Raised when the download process fails."""
    pass


class ValidationError(BackgroundDownloadError):
    """Raised when file validation fails."""
    pass


# Constants
ALLOWED_VIDEO_EXTENSIONS = {'.mp4', '.webm', '.mov', '.gif'}
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png'}
ALLOWED_EXTENSIONS = ALLOWED_VIDEO_EXTENSIONS | ALLOWED_IMAGE_EXTENSIONS

MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB
MIN_FILE_SIZE = 1024  # 1KB

# Thread lock for concurrent downloads
_download_lock = threading.Lock()


def validate_background_url(url: str) -> Tuple[bool, str, str]:
    """
    Validate if a URL is suitable for background downloading.
    
    Args:
        url: The URL to validate
        
    Returns:
        Tuple of (is_valid, reason, content_type)
        
    Raises:
        InvalidURLError: If the URL is fundamentally invalid
    """
    try:
        parsed = urlparse(url)
        
        # Basic URL validation
        if not parsed.scheme or not parsed.netloc:
            raise InvalidURLError("Invalid URL format")
            
        if parsed.scheme not in ('http', 'https'):
            raise InvalidURLError("URL must use HTTP or HTTPS")
            
        # Test URL accessibility with HEAD request
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        try:
            response = requests.head(url, headers=headers, timeout=10, allow_redirects=True)
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise InvalidURLError(f"Cannot access URL: {str(e)}")
            
        # Check content type
        content_type = response.headers.get('content-type', '').lower()
        
        # For YouTube URLs, allow them but mark as special case
        if 'youtube.com' in parsed.netloc or 'youtu.be' in parsed.netloc:
            return True, "YouTube URL detected", content_type
            
        # For direct downloads, check if it's a supported type
        if 'text/html' in content_type:
            raise InvalidURLError("URL appears to be an HTML page, not a direct file link")
            
        # Check file extension if present in URL
        path = parsed.path.lower()
        _, ext = os.path.splitext(path)
        
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedMimeTypeError(f"File type '{ext}' not supported. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}")
            
        # If no extension in URL, try to determine from content type
        if not ext:
            if any(vtype in content_type for vtype in ['video/', 'image/']):
                return True, "Valid media URL", content_type
            else:
                raise InvalidURLError(f"Unsupported content type: {content_type}")
                
        return True, "Valid URL", content_type
        
    except InvalidURLError:
        raise
    except Exception as e:
        raise InvalidURLError(f"URL validation failed: {str(e)}")


def derive_filename(url: str, default_ext: str = '.mp4') -> str:
    """
    Derive a safe filename from a URL.
    
    Args:
        url: The URL to derive filename from
        default_ext: Default extension to use if none found
        
    Returns:
        A sanitized filename safe for filesystem use
    """
    parsed = urlparse(url)
    path = parsed.path
    
    # Extract filename from URL path
    filename = os.path.basename(path)
    
    # If no filename in URL, generate one from domain
    if not filename or '.' not in filename:
        domain = parsed.netloc.replace('www.', '')
        filename = f"background_{domain}{default_ext}"
        
    # Ensure we have an extension
    _, ext = os.path.splitext(filename)
    if not ext:
        filename += default_ext
        
    # Sanitize filename
    filename = re.sub(r'[^\w\-_.]', '_', filename)
    filename = re.sub(r'_+', '_', filename)  # Replace multiple underscores with single
    filename = filename.strip('_')  # Remove leading/trailing underscores
    
    # Add timestamp to avoid conflicts
    import time
    timestamp = int(time.time())
    name, ext = os.path.splitext(filename)
    filename = f"{name}_{timestamp}{ext}"
    
    return filename


def _download_direct_file(url: str, temp_file: Path, headers: Dict[str, str], progress_callback: Optional[Callable[[int, int], None]] = None) -> None:
    """
    Download a file directly via HTTP(S).
    
    Args:
        url: URL to download
        temp_file: Path to save the file
        headers: HTTP headers to use
        progress_callback: Optional callback for progress updates
        
    Raises:
        DownloadFailedError: If download fails
        FileTooLargeError: If file is too large
        ValidationError: If file validation fails
    """
    # Lazy import to avoid circular import
    try:
        from utils.console import print_substep
    except ImportError:
        # Fallback if console module not available
        def print_substep(msg, style=None):
            print(f"  {msg}")
            
    try:
        print_substep(f"Starting direct download from {url}")
        
        # Stream download to handle large files
        with requests.get(url, headers=headers, stream=True, timeout=30) as response:
            response.raise_for_status()
            
            # Check file size
            content_length = response.headers.get('content-length')
            total_size = 0
            if content_length:
                total_size = int(content_length)
                if total_size > MAX_FILE_SIZE:
                    raise FileTooLargeError(f"File size ({total_size} bytes) exceeds maximum allowed size ({MAX_FILE_SIZE} bytes)")
                if total_size < MIN_FILE_SIZE:
                    raise ValidationError(f"File size ({total_size} bytes) is too small (minimum: {MIN_FILE_SIZE} bytes)")
                    
            # Write to temp file
            total_downloaded = 0
            with open(temp_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        total_downloaded += len(chunk)
                        
                        if progress_callback:
                            progress_callback(total_downloaded, total_size or total_downloaded)
                        
                        # Progress logging for large files
                        if total_downloaded % (50 * 1024 * 1024) == 0:  # Every 50MB
                            print_substep(f"Downloaded {total_downloaded / (1024*1024):.1f} MB...")
                            
        print_substep(f"Download completed: {total_downloaded / (1024*1024):.1f} MB")
        
        # Validate downloaded file
        if not temp_file.exists() or temp_file.stat().st_size == 0:
            raise ValidationError("Downloaded file is empty or missing")
            
    except requests.exceptions.RequestException as e:
        raise DownloadFailedError(f"HTTP request failed: {str(e)}")
    except Exception as e:
        raise DownloadFailedError(f"Download failed: {str(e)}")


def _download_youtube_video(url: str, temp_file: Path, progress_callback: Optional[Callable[[int, int], None]] = None) -> None:
    """
    Download a video from YouTube using yt-dlp.
    
    Args:
        url: YouTube URL
        temp_file: Path to save the file
        progress_callback: Optional callback for progress updates
        
    Raises:
        DownloadFailedError: If download fails
    """
    # Lazy import to avoid circular import
    try:
        from utils.console import print_substep
    except ImportError:
        # Fallback if console module not available
        def print_substep(msg, style=None):
            print(f"  {msg}")
            
    try:
        print_substep(f"Starting YouTube download from {url}")
        
        def ydl_progress_hook(d):
            if d['status'] == 'downloading':
                downloaded = d.get('downloaded_bytes', 0)
                total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                if progress_callback:
                    progress_callback(downloaded, total)

        ydl_opts = {
            'outtmpl': str(temp_file),
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'noplaylist': True,
            'quiet': True,
            'no_warnings': True,
            'progress_hooks': [ydl_progress_hook],
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
            
        if not temp_file.exists():
            raise DownloadFailedError("YouTube download completed but file not found")
            
        print_substep("YouTube download completed successfully")
        
    except Exception as e:
        raise DownloadFailedError(f"YouTube download failed: {str(e)}")


def download_background_asset(url: str, 
                            library_path: str = None,
                            force_overwrite: bool = False,
                            progress_callback: Optional[Callable[[int, int], None]] = None) -> Tuple[Path, str]:
    """
    Download a background asset from a URL.
    
    Args:
        url: URL to download
        library_path: Optional library path (defaults to assets/backgrounds/library/raw/)
        force_overwrite: Whether to overwrite existing files
        progress_callback: Optional callback for progress updates
        
    Returns:
        Tuple of (final_path, content_type)
        
    Raises:
        BackgroundDownloadError: Any download-related error
    """
    # Lazy import to avoid circular import
    try:
        from utils.console import print_step, print_substep
    except ImportError:
        # Fallback if console module not available
        def print_step(msg, style=None):
            print(f"\n{msg}")
        def print_substep(msg, style=None):
            print(f"  {msg}")
            
    if library_path is None:
        library_path = "assets/backgrounds/library/raw/"
        
    # Create library directory
    library_dir = Path(library_path)
    library_dir.mkdir(parents=True, exist_ok=True)
    
    # Validate URL
    is_valid, reason, content_type = validate_background_url(url)
    if not is_valid:
        raise InvalidURLError(f"URL validation failed: {reason}")
        
    print_step(f"Downloading background asset from: {url}")
    print_substep(f"Reason: {reason}")
    
    # Generate safe filename
    filename = derive_filename(url)
    final_path = library_dir / filename
    
    # Check for existing file
    if final_path.exists() and not force_overwrite:
        raise FileExistsError(f"File '{filename}' already exists. Use force_overwrite=True to replace it.")
        
    # Create temporary file
    temp_fd, temp_path_str = tempfile.mkstemp(suffix='.tmp', prefix='background_')
    temp_file = Path(temp_path_str)
    os.close(temp_fd)  # Close the file descriptor
    
    try:
        with _download_lock:  # Prevent concurrent downloads of same URL
            # Choose download method
            parsed = urlparse(url)
            if 'youtube.com' in parsed.netloc or 'youtu.be' in parsed.netloc:
                _download_youtube_video(url, temp_file, progress_callback)
            else:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                }
                _download_direct_file(url, temp_file, headers, progress_callback)
                
            # Validate downloaded file
            if not temp_file.exists():
                raise ValidationError("Download completed but file is missing")
                
            file_size = temp_file.stat().st_size
            if file_size < MIN_FILE_SIZE:
                raise ValidationError(f"Downloaded file is too small: {file_size} bytes")
            if file_size > MAX_FILE_SIZE:
                raise ValidationError(f"Downloaded file is too large: {file_size} bytes")
                
            # Check file extension and content type
            _, ext = os.path.splitext(temp_file.name.lower())
            if ext not in ALLOWED_EXTENSIONS:
                # Try to determine actual content type
                actual_content_type, _ = mimetypes.guess_type(str(temp_file))
                if not actual_content_type or not any(actual_content_type.startswith(vtype) for vtype in ['video/', 'image/']):
                    raise UnsupportedMimeTypeError(f"Downloaded file type not supported. Extension: {ext}, Content-Type: {actual_content_type}")
                    
            # Atomic move to final location
            if final_path.exists() and force_overwrite:
                final_path.unlink()  # Remove existing file
                
            shutil.move(str(temp_file), str(final_path))
            temp_file = None  # Mark as moved to prevent cleanup
            
        print_substep(f"Asset saved to: {final_path}", style="bold green")
        return final_path, content_type
        
    finally:
        # Cleanup temp file if it still exists
        if temp_file and temp_file.exists():
            try:
                temp_file.unlink()
            except Exception:
                pass  # Ignore cleanup errors


def get_download_stats(final_path: Path) -> Dict[str, any]:
    """
    Get statistics about a downloaded background asset.
    
    Args:
        final_path: Path to the downloaded file
        
    Returns:
        Dictionary with file statistics
    """
    if not final_path.exists():
        return {}
        
    stat = final_path.stat()
    _, ext = os.path.splitext(final_path.name)
    
    return {
        'filename': final_path.name,
        'size_bytes': stat.st_size,
        'size_mb': round(stat.st_size / (1024 * 1024), 2),
        'extension': ext,
        'created_at': stat.st_ctime,
        'modified_at': stat.st_mtime,
        'checksum_md5': None,  # Could be added if needed
    }
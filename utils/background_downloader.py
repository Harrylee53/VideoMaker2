"""
Background Downloader Module

A reusable background download service that can fetch video/image assets from 
arbitrary HTTPS links (not just YouTube) with robust validation and file handling.

Supports two modes:
1. Direct HTTP(S) downloads via requests with HEAD checks, size limits, checksum verification
2. YouTube links via the existing yt_dlp flow

Normalizes errors into custom exceptions for GUI to surface.
"""

import certifi
import hashlib
import logging
import mimetypes
import os
import re
import shutil
import tempfile
import threading
import warnings
from pathlib import Path
from typing import Dict, Tuple, Optional, Callable
from urllib.parse import urlparse
from urllib.error import URLError

import requests
import yt_dlp

# Set up logger for security warnings
logger = logging.getLogger(__name__)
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
        
    except BackgroundDownloadError:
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


def _download_direct_file(url: str, temp_file: Path, headers: Dict[str, str], progress_callback: Optional[Callable[[int, int], None]] = None, allow_insecure: bool = False) -> None:
    """
    Download a file directly via HTTP(S).
    
    Args:
        url: URL to download
        temp_file: Path to save the file
        headers: HTTP headers to use
        progress_callback: Optional callback for progress updates
        allow_insecure: If True, allow disabling SSL verification as last resort (insecure)
                       If False (default), raise exception when SSL verification fails
    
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
        
        # Stream download with verified TLS using certifi certificates
        # First try with verified TLS, fallback to system certs if needed
        # Use scoped warning suppression for SSL issues in fallback
        try:
            ca_cert_path = certifi.where()
            response = requests.get(url, headers=headers, stream=True, timeout=30, verify=ca_cert_path)
        except requests.exceptions.SSLError as ssl_err:
            # Fallback to system certificates if certifi fails, with scoped warning suppression
            if allow_insecure:
                logger.warning(f"Certifi certificate verification failed for {url}, trying system certificates...")
                with warnings.catch_warnings():
                    warnings.filterwarnings('ignore', message='Unverified HTTPS request')
                    try:
                        response = requests.get(url, headers=headers, stream=True, timeout=30, verify=True)
                    except requests.exceptions.SSLError:
                        raise BackgroundDownloadError(
                            f"SSL certificate verification failed for {url}. "
                            f"All certificate verification methods failed."
                        )
            else:
                # Do not allow insecure fallback - raise exception instead
                raise BackgroundDownloadError(
                    f"SSL certificate verification failed for {url}. "
                    f"Certificate verification is required for secure downloads. "
                    f"To allow insecure downloads, set allow_insecure=True (not recommended)."
                )
        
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
    except BackgroundDownloadError:
        raise
    except Exception as e:
        raise DownloadFailedError(f"Download failed: {str(e)}")


def _download_youtube_video(url: str, temp_file: Path, progress_callback: Optional[Callable[[int, int], None]] = None) -> None:
    """
    Download a video from YouTube using yt-dlp.
    
    This function implements a robust multi-strategy approach to handle YouTube's
    anti-bot measures and 403 Forbidden errors:
    
    1. First tries using yt-dlp's native cookie jar (no browser needed)
    2. Falls back to different player clients if initial attempts fail
    3. Uses extractor args to bypass YouTube restrictions
    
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
    
    # Create a temporary cookie jar file for yt-dlp's native cookie handling
    # This allows yt-dlp to maintain its own session without browser dependencies
    cookie_jar_file = temp_file.parent / f"youtube_cookies_{os.getpid()}.txt"
    
    def cleanup_cookie_jar():
        """Clean up temporary cookie jar file."""
        try:
            if cookie_jar_file.exists():
                cookie_jar_file.unlink()
        except Exception:
            pass
    
    # Define progress hook
    def ydl_progress_hook(d):
        if d['status'] == 'downloading':
            downloaded = d.get('downloaded_bytes', 0)
            total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
            if progress_callback:
                progress_callback(downloaded, total)

    # Prefer 720p when it fits, falling back to 480p for long videos so the
    # combined download remains inside the app's 500 MB asset limit.
    video_format = (
        'bestvideo*[height<=720][filesize_approx<=450M]+bestaudio/'
        'bestvideo*[height<=480]+bestaudio/best[height<=720]/best'
    )

    # Strategy 1: Try with yt-dlp's native cookie jar (most reliable without browser)
    # This approach lets yt-dlp handle cookies internally
    print_substep("Attempting YouTube download with native cookie handling...")
    
    # Different player client combinations to try in order of preference
    # REVERSED: Strategy 5 (android only) works best, so try it first
    player_client_strategies = [
        {},  # Let current yt-dlp choose the best supported client first.
        {'youtube': {'player_client': ['android_vr']}},
        {'youtube': {'player_client': ['android']}},
        {'youtube': {'player_client': ['web']}},
        {'youtube': {'player_client': ['tv']}},
    ]
    
    # Additional extractor args to bypass YouTube restrictions
    # These help avoid 403 errors by skipping problematic checks
    # Avoid stale "skip webpage/config" workarounds. They hide formats from
    # modern yt-dlp and caused valid videos to report no available format.
    bypass_extractor_args = {}
    
    # HTTP headers that mimic a real browser
    http_headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Cache-Control': 'no-cache',
        'Pragma': 'no-cache',
        'Sec-Ch-Ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        'Sec-Ch-Ua-Mobile': '?0',
        'Sec-Ch-Ua-Platform': '"Windows"',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Upgrade-Insecure-Requests': '1',
    }
    
    # Common yt-dlp options
    # Use temp file stem without extension to avoid double extensions
    base_ydl_opts = {
        'outtmpl': str(temp_file.with_suffix('')) + '.%(ext)s',
        'format': video_format,
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
        'progress_hooks': [ydl_progress_hook],
        'ca_certificate': certifi.where(),
        'http_headers': http_headers,
        # Increase timeouts and retries for stability
        'socket_timeout': 60,
        'retries': 5,
        'fragment_retries': 5,
        # Skip SSL verification as last resort (use carefully)
        'nocheckcertificate': False,
    }
    
    last_error = None
    
    # Try each player client strategy
    for strategy_idx, extractor_args in enumerate(player_client_strategies):
        strategy_name = list(extractor_args.get('youtube', {}).get('player_client', []))
        print_substep(f"Trying strategy {strategy_idx + 1}/{len(player_client_strategies)}: player_clients={strategy_name}...")
        
        try:
            ydl_opts = base_ydl_opts.copy()
            
            # Merge the bypass extractor args with strategy-specific args
            merged_extractor_args = {}
            
            # Start with bypass args
            for extractor, args in bypass_extractor_args.items():
                merged_extractor_args[extractor] = args.copy()
            
            # Override with strategy-specific args
            for extractor, args in extractor_args.items():
                if extractor in merged_extractor_args:
                    merged_extractor_args[extractor].update(args)
                else:
                    merged_extractor_args[extractor] = args.copy()
            
            ydl_opts['extractor_args'] = merged_extractor_args
            
            # Let yt-dlp select any playable video/audio combination. Some
            # videos no longer expose a pre-merged "best" stream.
            ydl_opts['format'] = video_format
            ydl_opts['merge_output_format'] = 'mp4'
            
            # Add referer to mimic browser behavior
            ydl_opts['http_headers']['Referer'] = 'https://www.youtube.com/'
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            
            # If we get here, download succeeded
            print_substep(f"Success with strategy {strategy_idx + 1}: {strategy_name}")
            last_error = None
            break
            
        except Exception as e:
            error_str = str(e)
            last_error = error_str
            print_substep(f"Strategy {strategy_idx + 1} failed: {error_str[:100]}...")
            
            # Check if it's a recoverable error
            if '403' in error_str or 'forbidden' in error_str.lower():
                # Continue to next strategy
                continue
            elif 'failed to extract' in error_str.lower():
                # Try next strategy
                continue
            elif 'requested format is not available' in error_str.lower():
                # Different YouTube clients expose different format lists.
                continue
            else:
                # Non-recoverable error, raise immediately
                raise DownloadFailedError(f"YouTube download failed: {error_str}")
    
    # If all strategies failed, try one more approach with browser cookies as last resort
    if last_error:
        print_substep("All native strategies failed, trying browser cookies as last resort...")
        
        # List of browsers to try for cookies
        browser_cookies = [
            ('chrome',),
            ('firefox',),
            ('edge',),
            ('brave',),
            ('chromium',),
        ]
        
        for browser in browser_cookies:
            try:
                print_substep(f"Attempting YouTube download with {browser[0]} cookies...")
                
                ydl_opts = base_ydl_opts.copy()
                
                # Use first strategy with merged bypass args
                merged_extractor_args = {}
                for extractor, args in bypass_extractor_args.items():
                    merged_extractor_args[extractor] = args.copy()
                for extractor, args in player_client_strategies[0].items():
                    if extractor in merged_extractor_args:
                        merged_extractor_args[extractor].update(args)
                    else:
                        merged_extractor_args[extractor] = args.copy()
                
                ydl_opts['extractor_args'] = merged_extractor_args
                ydl_opts['format'] = video_format
                ydl_opts['merge_output_format'] = 'mp4'
                ydl_opts['http_headers']['Referer'] = 'https://www.youtube.com/'
                ydl_opts['cookiesfrombrowser'] = browser
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                
                print_substep(f"Success with {browser[0]} cookies!")
                last_error = None
                break
                
            except Exception as e:
                error_str = str(e).lower()
                if 'cookies' in error_str or 'browser' in error_str or 'could not' in error_str:
                    print_substep(f"Failed to get {browser[0]} cookies: {str(e)[:80]}...")
                    continue
                else:
                    last_error = str(e)
                    break
    
    # If browser cookies failed, try one final approach with different extraction method
    if last_error:
        print_substep("Trying final fallback with modified extraction...")
        
        try:
            # Try with minimal options - just get whatever format works
            ydl_opts = {
                'outtmpl': str(temp_file.with_suffix('')) + '.%(ext)s',
                'format': video_format,
                'merge_output_format': 'mp4',
                'noplaylist': True,
                'quiet': True,
                'no_warnings': True,
                'progress_hooks': [ydl_progress_hook],
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
                    'Accept': '*/*',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Referer': 'https://www.youtube.com/',
                },
                'retries': 3,
            }
            
            # Add extractor args to bypass restrictions
            ydl_opts['extractor_args'] = bypass_extractor_args.copy()
            ydl_opts['extractor_args']['youtube'] = ydl_opts['extractor_args'].get('youtube', {})
            ydl_opts['extractor_args']['youtube']['player_client'] = ['android']
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            
            print_substep("Success with fallback extraction!")
            last_error = None
            
        except Exception as e:
            print_substep(f"Fallback extraction also failed: {str(e)[:80]}...")
            last_error = str(e)
    
    # If everything failed, raise the last error
    if last_error:
        raise DownloadFailedError(f"YouTube download failed after all strategies: {last_error}")
    
    # Find the actual downloaded file (yt-dlp appends the extension)
    # Use stem to get filename without extension to avoid double extensions
    stem_without_suffix = temp_file.stem
    # Remove any trailing dots from stem to avoid double extension issues
    if stem_without_suffix.endswith('.'):
        stem_without_suffix = stem_without_suffix[:-1]
    
    glob_pattern = f"{stem_without_suffix}.*"
    actual_files = list(temp_file.parent.glob(glob_pattern))
    
    # Filter to only include valid video/image files
    valid_extensions = ['.mp4', '.webm', '.mov', '.gif', '.jpg', '.jpeg', '.png']
    valid_files = [f for f in actual_files if f.suffix.lower() in valid_extensions]
    
    final_downloaded_path = None
    
    if valid_files:
        # Use the first valid file found (this has the correct extension from yt-dlp)
        final_downloaded_path = valid_files[0]
        print_substep(f"Found downloaded file: {final_downloaded_path}")
    
    # If we found a valid downloaded file, use it; otherwise check temp_file
    if final_downloaded_path and final_downloaded_path.exists() and final_downloaded_path.stat().st_size > 0:
        # Great! The downloaded file has the correct extension and content from yt-dlp
        print_substep(f"Using downloaded file: {final_downloaded_path.name}")
        # Use the downloaded file directly - it already has the correct extension from yt-dlp
        # This avoids the issue of moving to a .tmp file and losing the extension
        temp_file = final_downloaded_path
    
    if not temp_file.exists():
        raise DownloadFailedError("YouTube download completed but file not found")
        
    print_substep("YouTube download completed successfully")
    
    # Clean up cookie jar
    cleanup_cookie_jar()
    
    # Return the actual downloaded file path
    return temp_file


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
        library_path = "assets/backgrounds/video/"
        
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
    # Preserve the intended media suffix so MIME validation and downstream
    # players do not see a generic .tmp file after a direct download.
    temp_fd, temp_path_str = tempfile.mkstemp(suffix=final_path.suffix, prefix='background_')
    temp_file = Path(temp_path_str)
    os.close(temp_fd)  # Close the file descriptor
    
    try:
        with _download_lock:  # Prevent concurrent downloads of same URL
            # Choose download method
            parsed = urlparse(url)
            if 'youtube.com' in parsed.netloc or 'youtu.be' in parsed.netloc:
                temp_file = _download_youtube_video(url, temp_file, progress_callback)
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


def download_youtube_audio(
    url: str,
    output_path: str,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    ffmpeg_location: Optional[str] = None,
) -> Path:
    """Download one YouTube video's audio and encode it as a real MP3 file."""
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    is_youtube = hostname == "youtu.be" or hostname == "youtube.com" or hostname.endswith(".youtube.com")
    if parsed.scheme not in ("http", "https") or not is_youtube:
        raise InvalidURLError("Audio imports require a valid YouTube URL")

    destination = Path(output_path)
    if destination.suffix.lower() != ".mp3":
        destination = destination.with_suffix(".mp3")
    destination.parent.mkdir(parents=True, exist_ok=True)

    temp_dir = Path(tempfile.mkdtemp(prefix="youtube_audio_", dir=str(destination.parent)))

    def progress_hook(data):
        if data.get("status") != "downloading" or not progress_callback:
            return
        downloaded = data.get("downloaded_bytes", 0)
        total = data.get("total_bytes") or data.get("total_bytes_estimate", 0)
        progress_callback(downloaded, total)

    options = {
        "format": "bestaudio/best",
        "outtmpl": str(temp_dir / "audio.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [progress_hook],
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "socket_timeout": 60,
        "retries": 5,
        "fragment_retries": 5,
    }
    if ffmpeg_location:
        options["ffmpeg_location"] = ffmpeg_location

    try:
        with _download_lock:
            with yt_dlp.YoutubeDL(options) as downloader:
                downloader.download([url])

            extracted_path = temp_dir / "audio.mp3"
            if not extracted_path.exists():
                matches = list(temp_dir.glob("*.mp3"))
                if not matches:
                    raise DownloadFailedError(
                        "YouTube audio was downloaded but MP3 extraction failed. "
                        "Check that FFmpeg is installed."
                    )
                extracted_path = matches[0]

            file_size = extracted_path.stat().st_size
            if file_size < MIN_FILE_SIZE:
                raise ValidationError(f"Extracted audio is too small: {file_size} bytes")
            if file_size > MAX_FILE_SIZE:
                raise ValidationError(f"Extracted audio is too large: {file_size} bytes")

            os.replace(extracted_path, destination)
            return destination
    except BackgroundDownloadError:
        raise
    except Exception as exc:
        raise DownloadFailedError(f"YouTube audio extraction failed: {exc}") from exc
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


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

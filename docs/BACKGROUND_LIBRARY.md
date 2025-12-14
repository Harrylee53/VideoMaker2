# Background Downloader Service

The Background Downloader Service is a reusable, robust system for downloading video and image assets from arbitrary HTTPS URLs, with support for both direct downloads and YouTube content.

## Overview

This service provides a unified interface for downloading background assets with:

- **Multi-protocol support**: HTTP/HTTPS direct downloads and YouTube URLs
- **Robust validation**: MIME type checking, file size limits, URL accessibility
- **Safe file handling**: Atomic operations, temporary files, cleanup on failure
- **Error normalization**: Custom exceptions for consistent error handling
- **Logging integration**: Status updates via `utils.console`

## Key Features

### Supported File Types
- **Videos**: MP4, WebM, MOV, GIF
- **Images**: JPG, JPEG, PNG

### File Size Limits
- **Minimum**: 1 KB (1024 bytes)
- **Maximum**: 500 MB (524,288,000 bytes)

### Validation Features
- URL accessibility testing via HEAD requests
- Content-type validation
- File extension checking
- Size validation

## API Reference

### Core Functions

#### `validate_background_url(url: str) -> Tuple[bool, str, str]`

Validates a URL for background asset downloading.

**Parameters:**
- `url`: URL to validate

**Returns:**
- Tuple of `(is_valid, reason, content_type)`

**Raises:**
- `InvalidURLError`: URL is fundamentally invalid or inaccessible

**Example:**
```python
from utils.background_downloader import validate_background_url

try:
    is_valid, reason, content_type = validate_background_url("https://example.com/video.mp4")
    if is_valid:
        print(f"Valid URL: {reason}, Content-Type: {content_type}")
except InvalidURLError as e:
    print(f"Invalid URL: {e}")
```

#### `derive_filename(url: str, default_ext: str = '.mp4') -> str`

Generates a safe, unique filename from a URL.

**Parameters:**
- `url`: URL to derive filename from
- `default_ext`: Extension to use if none found in URL

**Returns:**
- Sanitized filename with timestamp for uniqueness

**Example:**
```python
from utils.background_downloader import derive_filename

filename = derive_filename("https://example.com/my-video.mp4")
print(filename)  # my-video_1234567890.mp4
```

#### `download_background_asset(url: str, library_path: str = None, force_overwrite: bool = False) -> Tuple[Path, str]`

Downloads a background asset from URL.

**Parameters:**
- `url`: URL to download
- `library_path`: Target directory (defaults to `assets/backgrounds/library/raw/`)
- `force_overwrite`: Whether to overwrite existing files

**Returns:**
- Tuple of `(final_path, content_type)`

**Raises:**
- `InvalidURLError`: URL validation failed
- `UnsupportedMimeTypeError`: File type not supported
- `FileTooLargeError`: File exceeds size limits
- `DownloadFailedError`: Download process failed
- `ValidationError`: Downloaded file failed validation
- `FileExistsError`: File exists and overwrite not allowed

**Example:**
```python
from utils.background_downloader import download_background_asset
from pathlib import Path

try:
    final_path, content_type = download_background_asset(
        "https://example.com/video.mp4",
        library_path="assets/backgrounds/library/raw/",
        force_overwrite=False
    )
    print(f"Downloaded: {final_path}")
except BackgroundDownloadError as e:
    print(f"Download failed: {e}")
```

### Integration Functions

#### `download_background_asset_from_url(url: str, library_path: str = None, force_overwrite: bool = False)`

Integration function for `video_creation.background` module.

**Parameters:**
- `url`: URL to download from
- `library_path`: Optional library path
- `force_overwrite`: Whether to overwrite existing files

**Returns:**
- Path to downloaded file

**Example:**
```python
from video_creation.background import download_background_asset_from_url

try:
    file_path = download_background_asset_from_url(
        "https://youtube.com/watch?v=dQw4w9WgXcQ",
        force_overwrite=True
    )
    print(f"Background asset ready: {file_path}")
except BackgroundDownloadError as e:
    print(f"Background download failed: {e}")
```

## Error Handling

### Exception Hierarchy

```
BackgroundDownloadError (base)
├── InvalidURLError
├── UnsupportedMimeTypeError
├── FileTooLargeError
├── DownloadFailedError
└── ValidationError
```

### Best Practices

1. **URL Validation First**: Always validate URLs before downloading
2. **Graceful Error Handling**: Catch specific exceptions for different responses
3. **Library Path Setup**: Ensure library directories exist before downloading
4. **Overwrite Strategy**: Use `force_overwrite=True` carefully
5. **Temp File Cleanup**: Service handles cleanup automatically

### Error Examples

```python
from utils.background_downloader import (
    download_background_asset,
    InvalidURLError,
    UnsupportedMimeTypeError,
    FileTooLargeError,
    BackgroundDownloadError
)

try:
    download_background_asset("https://example.com/invalid.mp4")
except InvalidURLError as e:
    print(f"Invalid URL: {e}")
except UnsupportedMimeTypeError as e:
    print(f"Unsupported file type: {e}")
except FileTooLargeError as e:
    print(f"File too large: {e}")
except BackgroundDownloadError as e:
    print(f"Download failed: {e}")
```

## File Organization

### Library Structure

```
assets/backgrounds/library/raw/
├── video1_1234567890.mp4
├── video2_1234567890.webm
└── image1_1234567890.png
```

### Naming Convention

- Original name (sanitized) + timestamp
- Example: `my-video_1704067200.mp4`

### Sanitization Rules

- Unsafe characters replaced with underscore
- Multiple underscores collapsed to single
- Leading/trailing underscores removed
- Timestamp added for uniqueness

## Integration Examples

### CLI Integration

```python
from utils.background_downloader import download_background_asset
from utils.console import print_step

# Download for CLI usage
print_step("Downloading background asset...")
try:
    file_path, content_type = download_background_asset(url)
    print(f"Success: {file_path}")
except Exception as e:
    print(f"Error: {e}")
```

### GUI Integration

```python
from tkinter import messagebox
from utils.background_downloader import download_background_asset, BackgroundDownloadError

def add_background_from_url(url):
    try:
        file_path, content_type = download_background_asset(url)
        messagebox.showinfo("Success", f"Background downloaded: {file_path.name}")
        return file_path
    except BackgroundDownloadError as e:
        messagebox.showerror("Download Failed", str(e))
        return None
```

### Video Generation Integration

```python
from video_creation.background import download_background_asset_from_url

# In video generation pipeline
try:
    bg_path = download_background_asset_from_url(
        background_url,
        library_path="assets/backgrounds/library/raw/"
    )
    # Use bg_path in video composition
except BackgroundDownloadError as e:
    # Fall back to default background
    print(f"Background download failed: {e}")
```

## Configuration

### Environment Variables

- No required environment variables
- Optional: Standard HTTP proxy settings via environment

### Runtime Configuration

- File size limits: `MAX_FILE_SIZE`, `MIN_FILE_SIZE` constants
- Allowed extensions: `ALLOWED_EXTENSIONS` constant
- Download timeout: 30 seconds (HTTP), no timeout (YouTube)

## Thread Safety

The downloader uses thread-safe operations:
- Thread lock for concurrent downloads (`_download_lock`)
- Atomic file operations
- Proper resource cleanup

## Testing

Run tests with:
```bash
pytest tests/utils/test_background_downloader.py
```

Test coverage includes:
- Success cases (direct HTTP, YouTube)
- Error cases (invalid URL, unsupported type, size limits)
- Resource cleanup (temp files, network failures)
- Thread safety considerations

## Migration Guide

### From Old Download Logic

**Before (YouTube-only):**
```python
ydl_opts = {'outtmpl': path}
with yt_dlp.YoutubeDL(ydl_opts) as ydl:
    ydl.download([url])
```

**After (Universal):**
```python
from video_creation.background import download_background_asset_from_url

file_path = download_background_asset_from_url(url)
```

### Backward Compatibility

- Existing YouTube download logic unchanged
- New service provides additional capability
- Gradual migration path available

## Future Enhancements

Potential improvements:
- Checksum validation (MD5/SHA256)
- Resume interrupted downloads
- Progress callbacks for GUI
- Cache management
- Bandwidth throttling
- Multiple format support
- Cloud storage integration

## Dependencies

- `requests`: HTTP/HTTPS downloads
- `yt_dlp`: YouTube downloads
- `pathlib`: File operations
- `tempfile`: Temporary file handling
- `shutil`: File operations
- `threading`: Thread safety

## Logging

All operations logged via `utils.console`:
- `print_step`: Major operations
- `print_substep`: Detailed progress
- Styled output (green for success, red for errors)

## Troubleshooting

### Common Issues

1. **URL Access Denied**
   - Check URL accessibility in browser
   - Verify HTTP headers are appropriate
   - Consider rate limiting

2. **File Too Large**
   - Increase `MAX_FILE_SIZE` if needed
   - Implement chunked processing for large files

3. **Invalid MIME Type**
   - Verify file extension matches content
   - Check content-type headers

4. **Download Interrupted**
   - Retry with exponential backoff
   - Implement resume capability (future)

### Debug Mode

Enable debug logging by setting:
```python
import os
os.environ['DEBUG_DOWNLOADER'] = '1'
```

## Performance Considerations

- Streaming downloads for large files
- Temporary file cleanup to prevent disk usage
- Thread-safe operations prevent corruption
- Memory-efficient chunked downloads
- Atomic file operations prevent partial files

This service provides a robust foundation for background asset management that can be extended for future needs while maintaining reliability and user experience.
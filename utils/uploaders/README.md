# TikTok Uploader Documentation

## Overview

The hardened TikTok uploader provides robust automation for uploading videos to TikTok with comprehensive error handling, multiple selector fallbacks, and enhanced session management.

## Features

### Robust Upload Automation
- **Multiple Selector Fallbacks**: Supports both Creator Center and standard TikTok upload interfaces
- **Resilient Waits**: Network idle handling and intelligent polling for upload progress
- **Retry Logic**: Automatic retries for network timeouts and transient failures
- **Progress Tracking**: Real-time feedback during upload processing

### Enhanced Session Management
- **Quick File Validation**: Fast file-based session checking (< 1 second)
- **Full Playwright Validation**: Comprehensive browser-based session verification
- **Session Caching**: 5-minute cache to avoid repeated validations
- **Status Indicators**: Clear feedback on session validity (Valid/Invalid/Expired/None)

### Comprehensive Error Handling
- **Structured Error Types**: Specific error categories for different failure modes
- **Context Capture**: Detailed error information including failed selectors and steps
- **User-Friendly Messages**: Actionable error feedback for troubleshooting
- **Graceful Degradation**: Continues processing when non-critical errors occur

### Scheduling Support
- **Date/Time Handling**: Robust input parsing and validation
- **Locale Awareness**: Handles different date/time formats
- **Schedule Verification**: Confirms successful scheduling

## Usage

### Basic Upload

```python
from utils.uploaders.tiktok_uploader import TikTokUploader, UploadJob

# Initialize uploader
uploader = TikTokUploader(
    profile_dir="/path/to/tiktok/profile",
    log_callback=lambda level, msg: print(f"[{level}] {msg}")
)

# Validate session first
if uploader.validate_session():
    # Create upload job
    job = UploadJob(
        file_path="/path/to/video.mp4",
        caption="My amazing video!",
        hashtags="#fyp #tiktok #viral",
        visibility="public"
    )
    
    # Perform upload
    result = uploader.upload_video(job, page)
    print(f"Upload result: {result}")
```

### Scheduled Upload

```python
job = UploadJob(
    file_path="/path/to/video.mp4",
    caption="Scheduled content!",
    hashtags="#scheduled #content",
    visibility="public",
    schedule_upload=True,
    schedule_date="2024-12-25",
    schedule_time="14:30"
)
```

### Session Validation

```python
from utils.uploaders.session_validator import SessionValidator

validator = SessionValidator("/path/to/profile")
status, errors = validator.validate_session()

if status == SessionStatus.VALID:
    print("Session is valid")
else:
    print(f"Session invalid: {errors}")
```

## Configuration

### Upload Settings

The uploader respects the following configuration settings:

```toml
[uploads.tiktok]
profile_dir = "/path/to/profiles/tiktok"
visibility = "public"  # public, friends, private
default_hashtags = ["reddit", "redditstories", "fyp"]
max_hashtags = 8
```

### Browser Arguments

Default browser arguments for optimal compatibility:

```python
args=[
    '--disable-blink-features=AutomationControlled',
    '--disable-web-security',
    '--disable-background-timer-throttling',
    '--no-sandbox',
    '--disable-dev-shm-usage'
]
```

## Error Types

### UploadResult Enum
- `SUCCESS`: Upload completed successfully
- `SCHEDULED`: Video scheduled successfully
- `FAILED`: General upload failure
- `SESSION_INVALID`: TikTok session invalid/expired
- `FILE_ERROR`: Video file issues
- `NETWORK_ERROR`: Network connectivity problems
- `UI_ERROR`: TikTok interface changes/blocks

### Common Error Scenarios

1. **Session Invalid**
   - Cause: Login expired or session files missing
   - Solution: Re-login to TikTok
   - Error: `UploadResult.SESSION_INVALID`

2. **Upload Timeout**
   - Cause: Slow network or large file
   - Solution: Check connection, reduce file size
   - Error: `UploadResult.NETWORK_ERROR`

3. **UI Changes**
   - Cause: TikTok updated their interface
   - Solution: Update selectors/fallbacks
   - Error: `UploadResult.UI_ERROR`

## Selector Fallbacks

The uploader includes comprehensive selector fallbacks for different TikTok UI versions:

### Upload Elements
- File inputs: `input[type="file"]`, `input[accept*="video"]`, `[data-testid="upload-input"]`
- Upload buttons: `[role="button"]:has-text("Upload")`, `.upload-button`

### Caption Elements
- Textareas: `textarea[placeholder*="caption"]`, `textarea[placeholder*="describe"]`
- Data attributes: `[data-testid="caption-input"]`, `.caption-textarea`

### Scheduling Elements
- Toggle: `label:has-text("Schedule")`, `[data-testid="schedule-toggle"]`
- Date/Time: `input[type="date"]`, `input[type="time"]`

### Post Elements
- Post button: `button:has-text("Post")`, `[data-testid="post-button"]`
- Schedule button: `button:has-text("Schedule")`, `[data-testid="schedule-button"]`

## Troubleshooting

### Common Issues

1. **"No session files found"**
   - Ensure you've logged into TikTok at least once
   - Check profile directory path in configuration
   - Try logging in again

2. **"Upload failed with UI_ERROR"**
   - TikTok may have updated their interface
   - Check logs for specific selector failures
   - Report the issue for selector updates

3. **"Session validation timed out"**
   - Network connectivity issues
   - TikTok server problems
   - Try again with longer timeout

### Debug Logging

Enable detailed logging:

```python
def debug_log(level: str, message: str):
    print(f"[{level.upper()}] {message}")

uploader = TikTokUploader(profile_dir, log_callback=debug_log)
```

### Session Information

Get detailed session information:

```python
info = validator.get_session_info()
print(f"Profile exists: {info['profile_exists']}")
print(f"Session files: {len(info['session_files'])}")
print(f"Indicators: {info['indicators']}")
```

## Integration with GUI

The hardened uploader integrates seamlessly with the existing GUI:

1. **Session Status**: Real-time validation with color-coded indicators
2. **Upload Queue**: Batch processing with individual status tracking
3. **Error Feedback**: Detailed error messages in GUI logs
4. **Progress Updates**: Real-time progress during upload processing

## Best Practices

1. **Session Management**
   - Validate session before starting uploads
   - Re-login if session becomes invalid
   - Avoid multiple simultaneous sessions

2. **Upload Batching**
   - Process videos in reasonable batches
   - Add delays between uploads (2-5 seconds)
   - Monitor for rate limiting

3. **Error Handling**
   - Log all errors for debugging
   - Implement retry logic for transient failures
   - Provide user-friendly error messages

4. **File Management**
   - Verify video files exist before upload
   - Move successful uploads to separate directory
   - Clean up temporary files

## Testing

### Manual Testing

1. **Session Validation**
   ```bash
   python -c "
   from utils.uploaders.session_validator import SessionValidator
   v = SessionValidator('/path/to/profile')
   print(v.validate_session())
   "
   ```

2. **Upload Test**
   - Create test video (short, small file)
   - Test with different captions/hashtags
   - Verify scheduling functionality

3. **Error Scenarios**
   - Test with invalid session
   - Test with network issues
   - Test with malformed video files

## Contributing

When updating selectors or adding new features:

1. **Selector Updates**
   - Add new selectors to fallback lists
   - Test with multiple TikTok accounts
   - Maintain backward compatibility

2. **Error Handling**
   - Add new error types as needed
   - Provide context for debugging
   - Include user-friendly messages

3. **Testing**
   - Test with various TikTok UI versions
   - Verify error scenarios
   - Update documentation

## Version History

- **v2.0**: Hardened uploader with robust error handling
- **v1.0**: Basic upload functionality

## Support

For issues or questions:

1. Check GUI logs for detailed error information
2. Verify session status before reporting issues
3. Include error context and selector information
4. Test with different TikTok interfaces if available
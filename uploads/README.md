# Uploads Package

Multi-platform video upload service for automating uploads to YouTube, TikTok, Instagram, and Facebook.

## Features

- **Multi-platform Support**: YouTube, TikTok, Instagram, Facebook
- **OAuth Authentication**: Secure token-based authentication with automatic refresh
- **Resumable Uploads**: Large file support with chunk-based uploading
- **Retry Logic**: Exponential backoff with configurable retry limits
- **Progress Tracking**: Real-time upload progress callbacks
- **Event System**: Structured events for UI/CLI integration
- **Error Classification**: Categorized errors (network, auth, quota, validation, etc.)
- **Job Queue Management**: Threaded job processing with status tracking
- **Persistent History**: Upload history saved to disk

## Architecture

### Core Components

- **UploadManager**: Central coordinator for managing upload jobs and workers
- **Base Adapter**: Abstract base class with common retry/auth logic
- **Platform Adapters**: Specific implementations for each platform
  - `YouTubeAdapter`: YouTube Data API v3 with resumable uploads
  - `TikTokAdapter`: TikTok API for Business
  - `InstagramAdapter`: Instagram Graph API for Reels
  - `FacebookAdapter`: Facebook Graph API with chunked uploads

### Data Models

- **UploadJob**: Represents a video upload with metadata and status
- **UploadStatus**: Enum for job states (pending, uploading, completed, failed, etc.)
- **UploadEvent**: Structured events emitted during upload process
- **ErrorCategory**: Classification of errors for better handling

## Usage

### Basic Example

```python
from uploads import UploadManager
from utils.settings import get_upload_settings

# Load configuration
upload_config = get_upload_settings()

# Initialize manager
manager = UploadManager(upload_config)

# Create upload job
job = manager.create_job(
    platform="youtube",
    video_path="/path/to/video.mp4",
    title="My Video Title",
    description="Video description with #hashtags",
    tags=["gaming", "tutorial"],
    visibility="private"
)

# Upload synchronously
success = manager.upload_sync(job)

if success:
    print(f"Uploaded: {job.platform_url}")
else:
    print(f"Failed: {job.error_message}")
```

### Asynchronous Uploads

```python
# Add event callback
def on_event(event):
    print(f"[{event.event_type}] {event.data}")

manager.add_event_callback(on_event)

# Create jobs
job1 = manager.create_job(platform="youtube", ...)
job2 = manager.create_job(platform="tiktok", ...)

# Queue jobs
manager.queue_job(job1)
manager.queue_job(job2)

# Start workers
manager.start_workers(num_workers=2)

# ... jobs process in background ...

# Stop workers when done
manager.stop_workers()
```

### Platform-Specific Adapters

Each adapter can be used independently:

```python
from uploads import YouTubeAdapter

# Initialize adapter
adapter = YouTubeAdapter(
    config=upload_config["youtube"],
    event_callback=lambda e: print(e.event_type)
)

# Authenticate
adapter.authenticate()

# Upload with retry
result = adapter.upload_with_retry(job)
print(f"Video ID: {result['platform_id']}")
```

## Configuration

Upload configuration is defined in `UploadConfig.toml`:

```toml
[youtube]
enabled = true
client_id = "your_client_id"
client_secret = "your_client_secret"
refresh_token_path = "secrets/youtube_refresh_token.txt"
visibility = "private"
retry_limit = 3
playlist_id = ""
tags = ["reddit", "stories"]
category = "Entertainment"

[tiktok]
enabled = true
session_id_path = "secrets/tiktok_session.txt"
visibility = "public"
retry_limit = 3
max_hashtags = 8
default_hashtags = ["reddit", "redditstories", "fyp"]
auto_captions = true

# ... similar for instagram and facebook
```

## Authentication

### YouTube

Requires OAuth2 credentials (client_id, client_secret, refresh_token):

1. Create project in Google Cloud Console
2. Enable YouTube Data API v3
3. Create OAuth2 credentials
4. Obtain refresh token using OAuth flow
5. Store in `secrets/youtube_refresh_token.txt`

### TikTok

Requires session ID from TikTok for Business:

1. Register TikTok for Business account
2. Obtain session ID from cookies
3. Store in `secrets/tiktok_session.txt`

### Instagram

Requires Instagram Business account and access token:

1. Set up Facebook App
2. Add Instagram Graph API permissions
3. Generate long-lived user access token
4. Store in `secrets/instagram_auth_token.txt`

### Facebook

Requires Facebook Page and access token:

1. Create Facebook App
2. Generate page access token
3. Store in `secrets/facebook_access_token.txt`
4. Configure `page_id` in config

## Events

The manager emits structured events throughout the upload process:

- `job_queued`: Job added to queue
- `auth_start`: Authentication starting
- `auth_success`: Authentication successful
- `preparing`: Preparing upload payload
- `upload_start`: Upload started
- `progress`: Upload progress update
- `processing`: Platform processing video
- `upload_complete`: Upload finished successfully
- `retry`: Retrying after failure
- `job_completed`: Job completed successfully
- `job_failed`: Job failed with error
- `quota_exceeded`: API quota exceeded

## Error Handling

Errors are classified into categories:

- **AUTHENTICATION**: Auth token invalid/expired
- **NETWORK**: Network connectivity issues
- **QUOTA**: API rate limits exceeded
- **VALIDATION**: Invalid upload data
- **FILE**: File not found or invalid
- **PLATFORM**: Platform-specific errors
- **UNKNOWN**: Unexpected errors

Retry behavior depends on error type:
- Network errors: Retried with exponential backoff
- Quota errors: Not retried (fail immediately)
- Auth errors: Trigger token refresh then retry
- Validation errors: Not retried (fail immediately)

## Statistics

Get upload statistics:

```python
stats = manager.get_statistics()
print(f"Total jobs: {stats['total_jobs']}")
print(f"Completed: {stats['completed']}")
print(f"Failed: {stats['failed']}")
print(f"Pending: {stats['pending']}")

# Per-platform stats
for platform, data in stats['by_platform'].items():
    print(f"{platform}: {data['completed']}/{data['total']}")
```

## Testing

Comprehensive test suite with mocked API calls:

```bash
# Run all upload tests
pytest tests/uploads/ -v

# Run specific test file
pytest tests/uploads/test_youtube_adapter.py -v

# Run with coverage
pytest tests/uploads/ --cov=uploads --cov-report=html
```

Tests cover:
- Happy path uploads for all platforms
- Authentication and token refresh
- Retry logic with network failures
- Error classification
- Progress tracking
- Job queue management
- Event emission
- History persistence

## Dependencies

```
google-api-python-client==2.108.0  # YouTube
google-auth-oauthlib==1.2.0         # YouTube OAuth
google-auth-httplib2==0.2.0         # YouTube auth
requests==2.32.3                     # HTTP client (already in requirements)
```

## Security Considerations

- Store all tokens/credentials in `secrets/` directory (gitignored)
- Use environment variables for sensitive data in CI/CD
- Never commit tokens or API keys to version control
- Rotate tokens regularly
- Use minimal required API scopes
- Implement rate limiting to avoid quota exhaustion

## Troubleshooting

### Authentication Errors

- Verify token files exist and are readable
- Check token expiration and refresh
- Ensure API credentials are valid
- Verify API permissions/scopes

### Upload Failures

- Check file size limits for platform
- Verify video format compatibility
- Check internet connectivity
- Review platform API quotas
- Check error logs for details

### Quota Exceeded

- Wait for quota reset (usually 24 hours)
- Request quota increase from platform
- Implement upload scheduling
- Use multiple API keys (if allowed)

## Additional Documentation

For a comprehensive guide covering platform differences, authentication setup, troubleshooting, and FAQ, see:

- **[Upload System Tutorial](../docs/UPLOAD_TUTORIAL.md)** - Complete guide to TikTok, Instagram, YouTube, and Facebook uploads

Other related documentation:
- [Credential Automation Guide](../docs/CREDENTIAL_AUTOMATION.md) - Automated credential setup
- [TikTok Credential Flow](../docs/TIKTOK_CREDENTIAL_FLOW.md) - TikTok-specific setup details
- [Testing Upload Features](../docs/TESTING_UPLOAD_FEATURES.md) - Testing guidelines

## Future Enhancements

- Support for video scheduling
- Thumbnail upload support
- Subtitle/caption uploads
- Live streaming support
- Playlist management
- Analytics integration
- Webhook notifications
- S3/Cloud storage integration for video hosting

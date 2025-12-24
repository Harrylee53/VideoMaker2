# Upload Workflow Integration Guide

## Overview

The upload workflow integrates video generation, platform rendering, and multi-platform uploads into a cohesive pipeline. After generating videos, the system automatically queues uploads to enabled platforms and manages them with a threaded worker pool.

## Architecture

### Components

1. **UploadWorkflow** (`uploads/workflow.py`):
   - Orchestrates the flow from video generation to upload queuing
   - Extracts metadata from Reddit posts and config
   - Manages upload job creation and queuing
   - Handles schedule timestamp derivation

2. **UploadManager** (`uploads/manager.py`):
   - Manages job queue and worker threads
   - Tracks upload status and history
   - Emits events for UI/CLI integration
   - Persists history to JSON

3. **Platform Adapters** (`uploads/*.py`):
   - YouTube, TikTok, Instagram, Facebook implementations
   - Handle authentication, uploads, and retries
   - Support resumable uploads and progress tracking

## Integration Flow

```
Config Loading
    ↓
Video Generation (with platform variants)
    ↓
Metadata Extraction (title, description, schedule)
    ↓
Job Creation & Queuing (for enabled platforms)
    ↓
Upload Workers (parallel processing)
    ↓
History Persistence (JSON)
    ↓
Event Callbacks (GUI/CLI updates)
```

## CLI Usage

### Basic Video Generation with Uploads

Generate a video and automatically upload to configured platforms:

```bash
python main.py --enable-uploads
```

### Override Target Platforms

Generate a video and upload to specific platforms only:

```bash
python main.py --enable-uploads --target-platforms youtube,tiktok
```

### Disable Uploads

Generate video without uploading (even if uploads are configured):

```bash
python main.py --disable-uploads
```

### Headless Upload Mode

Run upload workers without video generation. Useful for processing queued videos:

```bash
# Start workers and wait for all uploads to complete
python main.py --upload-only --upload-wait --upload-workers 2
```

### Display Upload History

Show upload history and exit:

```bash
python main.py --upload-history
```

### All Upload-Related Flags

- `--enable-uploads`: Enable upload workflow during video generation
- `--disable-uploads`: Disable uploads even if configured
- `--target-platforms`: Comma-separated platform override (youtube,tiktok,instagram,facebook)
- `--force-rerender`: Force re-render of platform variants
- `--upload-only`: Run only upload workers (headless mode)
- `--upload-history`: Display upload history and exit
- `--upload-wait`: Wait for all queued uploads to complete
- `--upload-workers N`: Number of parallel upload workers (default: 1)

## Configuration

Upload settings are stored in `config/UploadConfig.toml` (modular config) or `config.toml` (legacy).

### Automated Credential Setup

**NEW:** Instead of manually obtaining API keys and tokens, use the automated credential flows:

1. **Install Playwright:**
   ```bash
   pip install playwright
   playwright install chromium
   ```

2. **Run the GUI and click "Connect / OAuth…"** for each platform you want to use

3. **Follow the browser-based authentication flow** - credentials are automatically extracted and saved

For complete instructions, see **[Credential Automation Guide](docs/CREDENTIAL_AUTOMATION.md)**.

### Configuration Reference

Each platform supports:

```toml
[youtube]
enabled = true
client_id = "your_client_id.apps.googleusercontent.com"
client_secret = "your_client_secret"
refresh_token_path = "secrets/youtube_refresh_token.txt"
channel_id = ""  # Populated by automation
channel_title = ""  # Populated by automation
output_profile = "youtube_1080p"
visibility = "unlisted"
schedule_offset_minutes = 0
retry_limit = 3
tags = ["reddit", "stories"]
category = "Entertainment"

[tiktok]
enabled = true
username = ""  # Populated by automation
session_id_path = "secrets/tiktok_session.txt"
profile_dir = "profiles/tiktok"
output_profile = "tiktok_1080x1920"
visibility = "public"
schedule_offset_minutes = 60
retry_limit = 3

[instagram]
enabled = false
auth_token_path = "secrets/instagram_auth_token.txt"
business_account_id = ""  # Populated by automation
username = ""  # Populated by automation
output_profile = "instagram_1080x1350"
visibility = "public"

[facebook]
enabled = false
app_id = ""  # Populated by automation
app_secret_path = "secrets/facebook_app_secret.txt"
page_id = ""  # Populated by automation or configured manually
page_name = ""  # Populated by automation
access_token_path = "secrets/facebook_access_token.txt"
visibility = "EVERYONE"
```

### Schedule Timestamps

You can schedule uploads using either:

1. **Legacy offsets**: `schedule_offset_minutes` (for backward compatibility)
2. **ISO datetime strings**: `schedule_datetime = "2024-12-25T14:30"`

The workflow prioritizes `schedule_datetime` when present. If only `schedule_offset_minutes` is set, it converts to an absolute timestamp:

```python
if schedule_datetime:
    schedule_time = datetime.fromisoformat(schedule_datetime)
else:
    schedule_time = now + timedelta(minutes=schedule_offset_minutes)
```

Example: `schedule_datetime = "2024-12-25T14:30"` schedules the upload for December 25, 2024 at 14:30 local time. `schedule_offset_minutes = 60` schedules the upload 1 hour from now.

## Python API

### Basic Usage

```python
from uploads.workflow import UploadWorkflow
from utils.settings import get_upload_settings

# Initialize
config = get_upload_settings()
workflow = UploadWorkflow(config)

# Queue videos for upload
reddit_obj = {
    'thread_title': 'Amazing Reddit Post',
    'thread_id': 'post_123',
    'subreddit': 'AskReddit'
}

jobs = workflow.queue_video_for_platforms(
    video_path='results/askreddit/video.mp4',
    reddit_obj=reddit_obj,
    platform_list=['youtube', 'tiktok']
)

# Start workers
workflow.start_upload_workers(num_workers=2)

# Wait for completion
workflow.wait_for_completion()

# Get history
history = workflow.get_upload_history()
print(f"Completed: {history['statistics']['completed']}")
```

### Event Callbacks

```python
def on_upload_event(event):
    print(f"{event.event_type}: {event.platform} ({event.job_id})")
    if event.event_type == "job_completed":
        print(f"  URL: {event.data.get('platform_url')}")
    elif event.event_type == "job_failed":
        print(f"  Error: {event.data.get('error')}")

workflow.add_event_callback(on_upload_event)
```

### Synchronous Upload

```python
# Create job
job = workflow.queue_video_for_platforms(...)[0]

# Remove from queue and upload immediately
workflow.manager.job_queue.get_nowait()

# Upload synchronously
success = workflow.upload_sync(job)
```

## Metadata Extraction

The workflow automatically extracts and derives metadata from Reddit posts:

```python
# From reddit_obj
title = thread_title (truncated to 100 chars)
description = "From r/subreddit\n\n{thread_title}\n\nPost ID: {post_id}\n\nSubscribe..."

# In job metadata
job.metadata = {
    'subreddit': 'AskReddit',
    'post_id': 'post_123',
    'original_title': 'Full reddit post title',
    'scheduled_for': '2024-11-12T18:30:00.000000'
}
```

## Upload History

Upload history is persisted in `data/upload_history.json`:

```json
{
  "last_updated": "2024-11-12T18:15:00.000000",
  "jobs": [
    {
      "job_id": "uuid-here",
      "platform": "youtube",
      "title": "Reddit Video Title",
      "status": "completed",
      "platform_id": "dQw4w9WgXcQ",
      "platform_url": "https://youtube.com/watch?v=dQw4w9WgXcQ",
      "created_at": "2024-11-12T18:10:00.000000",
      "completed_at": "2024-11-12T18:14:30.000000"
    }
  ]
}
```

### Statistics

```python
stats = workflow.get_upload_history()['statistics']

print(f"Total jobs: {stats['total_jobs']}")
print(f"Completed: {stats['completed']}")
print(f"Failed: {stats['failed']}")
print(f"Pending: {stats['pending']}")
print(f"Queue size: {stats['queue_size']}")

# Per-platform breakdown
for platform, counts in stats['by_platform'].items():
    print(f"{platform}: {counts['completed']}/{counts['total']} completed")
```

## Integration with main.py

The main pipeline automatically initializes the upload workflow when:

1. `--enable-uploads` flag is used
2. `--upload-only` or `--upload-wait` flags are used
3. `--upload-history` flag is used

After video generation, videos are automatically queued for enabled platforms.

### Example Flow

```bash
# Generate 2 videos and upload both
python main.py --times-to-run 2 --enable-uploads --upload-wait

# Generates video 1 → queues uploads → generates video 2 → queues uploads
# Then waits for all uploads to complete before exiting
```

## Headless Upload Mode

Perfect for running uploads on a separate server or scheduled task:

```bash
# Start 4 parallel workers, wait indefinitely
python main.py --upload-only --upload-workers 4 --upload-wait

# On another schedule/machine: Generate videos
python main.py --times-to-run 10 --disable-uploads

# Workers on first machine automatically pick up queued jobs
```

## Logging

The workflow logs to the standard Python logger with prefix `uploads.workflow`:

```python
import logging

logger = logging.getLogger('uploads.workflow')
logger.setLevel(logging.DEBUG)

# Handler configuration...
```

Key log messages:

- `Queued {platform} upload: {job_id}` - Job added to queue
- `Upload queued: {platform} ({job_id})` - Event emitted
- `Upload completed: {platform} ({job_id})` - Successful upload
- `Upload failed: {platform} ({job_id}): {error}` - Failed upload
- `Upload progress: {platform} {percentage}%` - Progress update

## Error Handling

Upload failures are categorized and logged:

```python
# From event data
error_category = event.data.get('category')

# Categories: authentication, network, quota, validation, file, platform, unknown

# Retry behavior:
# - Network errors: exponential backoff (configurable max retries)
# - Quota errors: no retry
# - Auth errors: attempt token refresh, then retry
# - Validation errors: no retry (log error)
```

## Testing

Integration tests cover:

- Configuration loading and validation
- Metadata extraction from Reddit objects
- Job queuing for single/multiple platforms
- Schedule timestamp conversion
- Event callbacks
- History persistence
- Headless mode with workers
- End-to-end flow (config → render → queue → upload)

Run tests:

```bash
pytest tests/test_upload_workflow_integration.py -v
```

## Performance Considerations

1. **Worker Threads**: Default is 1 worker. Use `--upload-workers N` for parallel uploads.
2. **Job Queue**: Non-blocking queue, workers process asynchronously.
3. **History Persistence**: Lightweight JSON writes, only on job state changes.
4. **Memory**: Job objects stored in memory; large-scale deployments should monitor this.

## Troubleshooting

### Credential Issues

If uploads fail due to authentication:
1. **Run credential automation again** - Click "Connect / OAuth…" in the GUI
2. **Check secret files exist** - Verify files in `secrets/` directory
3. **Check token expiration** - Tokens may need periodic refresh
4. **See detailed guide** - [Credential Automation Guide](docs/CREDENTIAL_AUTOMATION.md)

### Uploads Not Queuing

1. Check if platforms are enabled: `python main.py --upload-history`
2. Check config: `config/UploadConfig.toml` or `config.toml` for enabled flags
3. Check logs for metadata extraction errors
4. Verify credentials are set up correctly

### Videos Not Found

Workflow searches for most recent `.mp4` in `results/{subreddit}/`. Verify:
- Video generation completed successfully
- Video files exist in expected location
- File permissions allow reading

### Worker Hangs

- Check if adapter authentication failed
- Verify network connectivity
- Check logs for error details
- Use `--upload-workers 1` for debugging

### Platform-Specific Issues

See `uploads/README.md` and [Credential Automation Guide](docs/CREDENTIAL_AUTOMATION.md) for platform-specific troubleshooting.

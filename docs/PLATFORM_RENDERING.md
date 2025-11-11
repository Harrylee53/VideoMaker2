# Platform-Aware Video Rendering

This document describes the new platform-aware video rendering functionality that allows creating platform-specific video variants from a single master timeline.

## Overview

The platform rendering system enables automatic generation of video variants optimized for different social media platforms (YouTube, TikTok, Instagram, Facebook) from a single video creation pipeline. This ensures optimal video quality and compliance with each platform's specific requirements.

## Architecture

### Components

1. **Platform Profiles** (`video_creation/platform_profiles.py`)
   - Defines canonical requirements for each platform
   - Includes resolution, aspect ratio, codec, bitrate, FPS, and duration constraints
   - Provides validation and FFmpeg filter generation

2. **Platform Renderer** (`video_creation/platform_renderer.py`)
   - Handles rendering platform-specific variants from master timeline
   - Applies appropriate scaling, cropping, and padding
   - Generates metadata for downstream processing

3. **Integration Layer** (`video_creation/final_video.py`)
   - Modified to support platform-aware rendering
   - Creates master timeline and platform variants
   - Integrates with existing pipeline

### Workflow

```
Reddit Thread → TTS Generation → Screenshots → Master Timeline → Platform Variants
```

## Platform Profiles

### Supported Platforms

| Platform | Profiles | Resolution | Aspect Ratio | Max Duration |
|-----------|-----------|-------------|---------------|---------------|
| YouTube | 1080p, 720p | 16:9 (landscape) | Unlimited |
| TikTok | 1080x1920, 720x1280 | 9:16 (vertical) | 3 minutes |
| Instagram | 1080x1920 (Reels), 1080x1350 (Stories) | 9:16, 4:5 (vertical) | 90s (Reels), 60s (Stories) |
| Facebook | 1080x1920, 1280x720 | 9:16, 16:9 | 4 minutes |

### Profile Specifications

Each profile includes:
- **Resolution**: Target width and height in pixels
- **Aspect Ratio**: Standard ratio (16:9, 9:16, 4:5, 1:1)
- **Codec**: Video encoding (libx264)
- **Quality Settings**: Bitrate, CRF, preset
- **Duration Constraints**: Platform-specific min/max limits
- **Platform Metadata**: Platform identification and description

## Configuration

### Upload Configuration

Platform rendering uses the existing upload configuration system:

```toml
[youtube]
enabled = true
output_profile = "youtube_1080p"
visibility = "private"

[tiktok]
enabled = true
output_profile = "tiktok_1080x1920"
visibility = "public"

[instagram]
enabled = true
output_profile = "instagram_1080x1920"
visibility = "public"

[facebook]
enabled = false
output_profile = "facebook_1080x1920"
visibility = "EVERYONE"
```

### Enabling Platform Rendering

1. Set `enabled = true` for desired platforms in upload config
2. Specify appropriate `output_profile` for each platform
3. Run the main pipeline - platform variants will be created automatically

## Usage

### Automatic Integration

When platforms are enabled in upload configuration, the main pipeline automatically:

1. Creates the standard video using existing logic
2. Generates a high-quality master timeline (1920x1920 square)
3. Renders platform-specific variants from master
4. Saves variants with platform suffixes in results directory
5. Creates metadata JSON for upload pipeline

### Manual Usage

```python
from video_creation.final_video import make_final_video_with_platforms
from video_creation.platform_renderer import render_platform_videos

# Define platform configurations
platform_configs = [
    {'platform': 'tiktok', 'output_profile': 'tiktok_1080x1920'},
    {'platform': 'youtube', 'output_profile': 'youtube_1080p'},
    {'platform': 'instagram', 'output_profile': 'instagram_1080x1920'}
]

# Create platform variants (integrated approach)
results = make_final_video_with_platforms(
    number_of_clips=10,
    length=120,
    reddit_obj=reddit_object,
    background_config=background_config,
    platform_configs=platform_configs
)

# Or render from existing master timeline (manual approach)
results = render_platform_videos(
    master_video_path="path/to/master.mp4",
    master_audio_path="path/to/master.mp3",
    reddit_obj=reddit_object,
    platform_configs=platform_configs,
    base_filename="video_title"
)
```

### Output Files

Platform variants are saved with descriptive names:

```
results/subreddit/
├── video_title.mp4                    # Standard video
├── video_title_tiktok.mp4           # TikTok variant
├── video_title_youtube.mp4          # YouTube variant
├── video_title_instagram.mp4        # Instagram variant
└── video_title_platforms.json        # Metadata file
```

### Metadata Format

Each render generates comprehensive metadata:

```json
{
  "reddit_id": "abc123",
  "reddit_title": "Thread Title",
  "base_filename": "thread_title",
  "render_timestamp": 1634567890,
  "render_results": {
    "tiktok": {
      "platform": "tiktok",
      "profile_name": "tiktok_1080x1920",
      "width": 1080,
      "height": 1920,
      "duration": 120.5,
      "file_size": 15728640,
      "render_time": 45.2,
      "aspect_ratio": "9:16",
      "output_path": "/tmp/platforms/thread_title_tiktok_1080x1920.mp4",
      "final_path": "results/subreddit/thread_title_tiktok.mp4",
      "validation": {
        "duration_valid": true,
        "validation_message": "OK"
      }
    }
  },
  "summary": {
    "total_platforms": 3,
    "successful_renders": 3,
    "failed_renders": 0,
    "platforms": ["tiktok", "youtube", "instagram"]
  }
}
```

## FFmpeg Processing

### Filter Generation

The system automatically generates appropriate FFmpeg filters for aspect ratio conversion:

**Landscape to Vertical (e.g., 1920x1080 → 1080x1920)**
```
scale=3413:1920
pad=1080:1920:-1167:0
```

**Vertical to Landscape (e.g., 1080x1920 → 1920x1080)**
```
scale=1920:3413
pad=1920:1080:0:-1167
```

**Same Aspect Ratio**
```
scale=1080:1920
```

### Quality Settings

**Master Timeline** (highest quality)
- Video: 20M bitrate, CRF 18, slow preset
- Audio: 320k bitrate
- Resolution: 1920x1920 square

**Platform Variants** (optimized)
- Video: Platform-specific bitrate, CRF 23, medium preset
- Audio: 192k bitrate
- Resolution: Platform-specific

## Validation

### Duration Constraints

The system validates video duration against platform limits:

| Platform | Min Duration | Max Duration | Enforcement |
|-----------|---------------|---------------|--------------|
| YouTube | 30s | Unlimited | Warning only |
| TikTok | 15s | 180s (3min) | Warning + continue |
| Instagram Reels | 15s | 90s | Warning + continue |
| Instagram Stories | 15s | 60s | Warning + continue |
| Facebook | 15s | 240s (4min) | Warning + continue |

### Profile Validation

- Validates profile-platform compatibility
- Checks required parameters are present
- Ensures quality settings are reasonable

## Testing

### Unit Tests

```bash
# Run platform profile tests
python -m pytest tests/test_platform_profiles.py

# Run platform renderer tests
python -m pytest tests/test_platform_renderer.py

# Run integration tests
python -m pytest tests/test_platform_integration.py
```

### Demo Script

```bash
# Run comprehensive demo
python demo_platform_rendering.py

# Run basic integration test
python test_platform_integration_basic.py
```

## Performance Considerations

### Master Timeline Quality
- Rendered at high quality (CRF 18, 20M bitrate)
- Square format (1920x1920) accommodates all aspect ratios
- Serves as source for all platform variants

### Efficient Processing
- Platform variants rendered in parallel when possible
- Deduplication for identical profiles across platforms
- Temporary file cleanup after rendering

### Resource Usage
- Master timeline requires additional storage (~20MB per minute)
- Platform variants add ~50% overhead per enabled platform
- FFmpeg processing scales with number of platforms

## Troubleshooting

### Common Issues

**Platform variants not created**
- Check that platforms are enabled in upload configuration
- Verify `output_profile` is set correctly
- Ensure sufficient disk space for master timeline

**Duration validation warnings**
- Video exceeds platform maximum duration
- Consider editing content or using different platform
- Warnings don't prevent rendering

**FFmpeg filter errors**
- Invalid source resolution
- Corrupted master timeline
- Check FFmpeg installation and codec support

**Metadata file missing**
- Rendering failed for all platforms
- Check permissions in output directory
- Verify master timeline creation succeeded

### Debug Information

Enable verbose logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

Check render metadata for detailed error information.

## Future Enhancements

### Planned Features
- Additional platform support (LinkedIn, Twitter, etc.)
- Adaptive bitrate streaming variants
- Custom profile creation
- Batch processing optimization
- GPU acceleration for platform rendering

### Extension Points
- Custom platform profiles via configuration
- Plugin system for platform-specific processing
- User-defined FFmpeg filter chains
- Integration with external transcoding services
# Background Cache Manager

This document describes the background cache feature implemented for the Reddit Video Maker Bot.

## Overview

The background cache manager stores metadata for trimmed background audio/video segments to avoid expensive MoviePy/ffmpeg operations on repeated runs. This can provide 3-5 second savings per video generation when the same background segments are reused.

## Features

- **Cache Storage**: Stores trimmed background segments with metadata
- **Source Validation**: Automatically invalidates cache when source files change
- **Size Management**: Enforces configurable maximum cache entries
- **Thread Safety**: Safe for concurrent operations
- **Windows Compatible**: Uses file copying instead of symlinks
- **Performance Logging**: Highlights cache hits/misses

## Configuration

Add the following to your `config.toml` file:

```toml
[settings.background.cache]
# Background cache settings (disabled by default to preserve current behavior)
enabled = true
directory = "assets/background_cache"
max_entries = 50
```

### Configuration Options

- `enabled` (boolean): Enable/disable background caching (default: false)
- `directory` (string): Directory to store cached files (default: "assets/background_cache")
- `max_entries` (integer): Maximum number of cache entries to keep (default: 50)

## How It Works

### Cache Key Generation
- Uses source file path hash + timing information
- Format: `{path_hash}_{start_time}_{end_time}`
- Ensures unique identification of each segment

### Cache Validation
- Checks source file modification time (mtime)
- Verifies source file content hash (SHA256)
- Automatically removes invalid entries

### Cache Operations
1. **Cache Check**: Before processing, checks if segment exists in cache
2. **Cache Hit**: If found, copies cached files to temp directory
3. **Cache Miss**: If not found, processes normally and caches results
4. **Cache Store**: Saves processed files with metadata for future use

## File Structure

```
assets/background_cache/
├── cache_metadata.json      # Cache metadata
├── {hash}_{start}_{end}_audio.mp3  # Cached audio segments
└── {hash}_{start}_{end}_video.mp4  # Cached video segments
```

## Cache Metadata Format

```json
{
  "cache_key": {
    "source_path": "/path/to/source/video.mp4",
    "source_mtime": 1234567890.123,
    "source_hash": "sha256_hash",
    "start_time": 10.0,
    "end_time": 20.0,
    "duration": 10.0,
    "cached_audio_path": "/path/to/cached/audio.mp3",
    "cached_video_path": "/path/to/cached/video.mp4",
    "created_at": 1234567890.123,
    "last_accessed": 1234567890.123
  }
}
```

## Performance Benefits

- **Cache Hit**: ~3-5 seconds faster (avoids ffmpeg/MoviePy processing)
- **Cache Miss**: Same performance as before
- **Memory**: Minimal memory overhead
- **Storage**: Configurable limit on cache size

## Integration Points

### Settings Integration
- Automatically loads cache configuration from TOML
- Provides sensible defaults when not configured
- Disabled by default to preserve existing behavior

### Background Processing Integration
- Integrated into `chop_background()` function
- Transparent to existing video creation pipeline
- Maintains all existing functionality

### Logging Integration
- Uses existing console printing infrastructure
- Highlights cache operations with colors
- Graceful fallback if logging fails

## Testing

### Unit Tests
```bash
python -m unittest test_background_cache -v
```

### Integration Tests
```bash
python -m unittest test_cache_config_integration -v
```

### Demonstration
```bash
python demo_background_cache.py
```

## Cache Management

### Manual Cache Clearing
```python
from utils.background_cache import get_cache_manager
cache_manager = get_cache_manager()
cache_manager.clear_cache()
```

### Cache Statistics
```python
from utils.background_cache import get_cache_manager
cache_manager = get_cache_manager()
stats = cache_manager.get_cache_stats()
print(f"Cache entries: {stats['current_entries']}")
print(f"Cache size: {stats['total_size_mb']:.2f} MB")
```

## Troubleshooting

### Cache Not Working
1. Check if `enabled = true` in configuration
2. Verify cache directory exists and is writable
3. Check console output for cache-related messages

### Performance Issues
1. Reduce `max_entries` if cache becomes too large
2. Consider cache directory on fast storage (SSD)
3. Monitor cache statistics regularly

### Invalid Cache Entries
- Cache automatically validates source files
- Invalid entries are removed on access
- Manual clearing available if needed

## Implementation Details

### Thread Safety
- Uses `threading.RLock()` for all cache operations
- Atomic file operations with temporary files
- Safe concurrent access to metadata

### Windows Compatibility
- Uses `shutil.copy2()` instead of symlinks
- Handles path separators correctly
- No platform-specific dependencies

### Error Handling
- Graceful degradation on cache failures
- Falls back to normal processing if cache fails
- Comprehensive error logging without breaking pipeline

## Future Enhancements

Potential improvements for future versions:
- Cache warming based on common video lengths
- Intelligent cache pruning based on usage patterns
- Background cache compression for long-term storage
- Cache statistics dashboard
- Integration with existing cleanup utilities
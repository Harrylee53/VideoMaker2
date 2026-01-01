# Music Service Duration Error Handling Implementation

## Task Overview
Implement robust error handling for duration extraction in backend/services/music_service.py around lines 59-61 to prevent crashes from corrupted files or ffprobe errors.

## Implementation Steps
- [x] Read and analyze current music_service.py implementation
- [x] Locate the problematic get_audio_duration(format_duration) call around lines 59-61
- [x] Wrap duration extraction and formatting in try/except block
- [x] Add logging for errors with file_path and exception details
- [x] Implement safe fallback ("unknown") for duration_str on failure
- [x] Ensure fallback value is stored in self._duration_cache
- [x] Apply same error handling to other methods (get_audio_details, download_audio) for consistency

## Key Changes Made
1. **Added logging import and logger setup**: Added `import logging` and `self.logger = logging.getLogger(__name__)` in __init__
2. **Wrapped duration extraction in try/except**: Added comprehensive error handling around `get_audio_duration()` and `format_duration()` calls
3. **Comprehensive error logging**: Logs file_path, exception type, and exception details for debugging
4. **Safe fallback implementation**: Sets duration_str to "unknown" on any exception
5. **Cache updates**: Ensures fallback values are stored in self._duration_cache to prevent repeated failed attempts
6. **Applied consistently**: Implemented the same error handling in list_background_audios, get_audio_details, and download_audio methods

## Expected Outcome
✅ Music service listing will continue gracefully even when encountering corrupted audio files or ffprobe errors, with proper error logging for debugging.

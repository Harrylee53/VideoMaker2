# Background Video Handling Fix Plan

## Problem Summary

The Web version incorrectly handles background videos:
- **Scanning**: Checks `assets/backgrounds/` instead of `assets/backgrounds/video/`
- **Downloading**: Saves to `assets/backgrounds/` instead of `assets/backgrounds/video/`

The correct path (as used by video_creation/background.py) is `assets/backgrounds/video/`.

---

## Files Requiring Changes

### 1. backend/services/background_service.py

**Current Issue:**
- Line 18: `self.assets_dir = app_root() / "assets" / "backgrounds"` 
- This causes scanning to look in wrong directory

**Fix Required:**
```python
# Line 18 - Change from:
self.assets_dir = app_root() / "assets" / "backgrounds"

# To:
self.assets_dir = app_root() / "assets" / "backgrounds" / "video"
```

**Additional Changes Needed:**
- Line 58-59: File existence check uses `self.assets_dir / filename` - will work correctly after above fix
- Line 69-71: Fallback check for video subdirectory can be removed as redundant
- Line 143-144: Update path check
- Line 181-182: Update path check
- Line 191-193: Remove redundant fallback check
- Line 252-257: Download path uses `str(self.assets_dir)` - will work correctly after fix

---

### 2. utils/background_downloader.py

**Current Issue:**
- Line 369-370: Default library_path is `"assets/backgrounds/library/raw/"`
- This is incorrect and unused by the video creation pipeline

**Fix Required:**
```python
# Line 369-370 - Change from:
if library_path is None:
    library_path = "assets/backgrounds/library/raw/"

# To:
if library_path is None:
    library_path = "assets/backgrounds/video/"
```

---

### 3. backend/api/routes/backgrounds.py

**Current Issue:**
- Lines 48-51: Count downloaded videos by checking `self.assets_dir / filename`
- This depends on BackgroundService's assets_dir which is wrong

**Fix Required:**
- No direct changes needed - will be fixed automatically when BackgroundService is fixed

---

## Summary of Changes

| File | Line(s) | Current Value | Correct Value |
|------|---------|---------------|---------------|
| `backend/services/background_service.py` | 18 | `assets/backgrounds` | `assets/backgrounds/video` |
| `utils/background_downloader.py` | 370 | `assets/backgrounds/library/raw/` | `assets/backgrounds/video/` |

---

## Verification Steps

After making changes:

1. **Test Scanning**: 
   - Place a test video in `assets/backgrounds/video/test.mp4`
   - Add entry to `utils/background_videos.json` with filename `test.mp4`
   - Call `GET /api/backgrounds` endpoint
   - Verify video shows as `downloaded: true`

2. **Test Downloading**:
   - Add a new background video entry via API
   - Trigger download via `POST /api/backgrounds/{key}/download`
   - Verify file appears in `assets/backgrounds/video/` directory

3. **Test Video Generation**:
   - Generate a video using the web interface
   - Verify it can find and use the background video

---

## Code Flow Diagram

```mermaid
flowchart TD
    A[Frontend: BackgroundVideos.js] --> B[API: GET /backgrounds]
    B --> C[BackgroundService.list_backgrounds]
    C --> D{Check file exists}
    D --> E[assets_dir / filename]
    E --> F{Current: assets/backgrounds/filename}
    E --> G{Fixed: assets/backgrounds/video/filename}
    
    H[Frontend: Download Button] --> I[API: POST /backgrounds/key/download]
    I --> J[BackgroundService.download_background]
    J --> K[download_background_asset]
    K --> L{library_path parameter}
    L --> M[Current: assets/backgrounds/library/raw/]
    L --> N[Fixed: assets/backgrounds/video/]
```

---

## Implementation Order

1. Fix `backend/services/background_service.py` line 18
2. Fix `utils/background_downloader.py` lines 369-370
3. Remove redundant debug logging and fallback checks in background_service.py
4. Test scanning functionality
5. Test download functionality
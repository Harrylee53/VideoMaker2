# RedditVideoMakerBotV0.4 - Project Reference

## Project Overview

**What it does:** Automatically converts Reddit threads into narrated, vertical short-form videos for TikTok, YouTube Shorts, Instagram Reels, and Facebook.

**Version:** 3.3.0

---

## Architecture

- **3 Interfaces:** 
  - CLI (`main.py`) - Direct command-line video generation pipeline
  - Desktop GUI (`GUInew_optimized.py` - 8600+ lines, Tkinter)
  - Web Interface (FastAPI backend + React frontend)

- **Backend:** FastAPI with 18 route modules and 18 service classes
- **Frontend:** React 18 SPA with 18 pages and 39 components
- **Config:** Modular TOML system with dual-mode support (legacy single config.toml OR modular config/ directory)

### Key Directory Structure

| Directory | Purpose |
|---|---|
| `main.py` | CLI entry point, orchestrates the 4-step video pipeline |
| `GUInew_optimized.py` | Tkinter GUI (8600+ lines) |
| `launcher.py` | Unified launcher (pick GUI or Web mode) |
| `backend/` | FastAPI REST API + WebSocket server |
| `backend/api/routes/` | 18 route modules (videos, upload, config, diagnostics, logs, changelog, system, ws, backgrounds, tts, compilation, music, subreddit, results, llm, materials, ffmpeg) |
| `backend/services/` | 18 service classes (video, config, upload, TTS, diagnostics, logs, changelog, background, compilation, music, subreddit, LLM, material, ffmpeg, API test, upload history) |
| `frontend/src/` | React 18 SPA with 18 pages and 39 components |
| `config/` | Modular TOML config system (App, VideoGenerator, TTS, Reddit, Background, Compilations, Upload) |
| `video_creation/` | Core pipeline: background processing, final video composition, screenshot capture, TTS coordination, platform rendering |
| `TTS/` | 7 TTS engine implementations (AWS Polly, Edge TTS, ElevenLabs, gTTS, Piper, pyttsx3, Streamlabs Polly, TikTok) |
| `uploads/` | Multi-platform upload system (YouTube, TikTok, Instagram, Facebook) |
| `reddit/` | PRAW-based Reddit API integration |
| `utils/` | 31 utility modules (settings, diagnostics, FFmpeg install, Playwright sessions, debug logger, etc.) |

---

## Video Generation Pipeline

The pipeline in `main.py` follows 4 steps with progress reporting:

1. **GET_THREADS** (10%) - Fetch Reddit post via PRAW
2. **TTS** (30%) - Convert text to speech audio
3. **SCREENSHOTS** (50%) - Capture Reddit post screenshots via Playwright
4. **BACKGROUND** (70%) - Download/process background video and audio
5. **COMPOSITE** - Combine screenshots + audio + background into final MP4 using MoviePy/FFmpeg
6. **UPLOAD** (optional) - Queue for platform uploads

**Key architectural pattern:** Lazy-loaded imports via `_ensure_video_dependencies_loaded()` to keep CLI startup fast (~2-5 second savings).

---

## Key Features

### TTS Engines (7 options)
- **Edge TTS** - 100+ free voices, no API key
- **gTTS** - Google Translate TTS (free, online)
- **Piper TTS** - Offline, high-quality neural voices
- **ElevenLabs** - Premium AI voices (paid API)
- **AWS Polly** - Professional cloud TTS
- **pyttsx3** - System-native offline voices
- **TikTok TTS** - Platform-native ghostface voice

### Multi-Platform Upload
- YouTube (Data API v3 with OAuth2)
- TikTok (browser automation with cookie capture)
- Instagram (Facebook Graph API)
- Facebook (Graph API with automated app credential retrieval)

### Free-Only Enhanced Features
- **OpenRouter LLM** - 15+ free AI models for script generation
- **Pexels/Pixabay** - Free stock video and image sourcing
- **FFmpeg hardware acceleration** - NVIDIA NVENC, AMD VCE, Intel QSV

### Compilation System
- Combines multiple generated videos into compilation clips
- TV-style transition effects (noise bars, beep)
- GPU-accelerated encoding options

### Configuration System
- **Dual-mode**: Legacy single `config.toml` OR modular TOML files in `config/`
- Automatic migration with interactive prompts
- Module-level backup/restore

---

## Technical Stack

- **Backend:** Python 3.8+, FastAPI, PRAW, MoviePy, FFmpeg, Playwright, 34+ packages
- **Frontend:** React 18, react-router-dom, axios, react-scripts (CRA)
- **Build:** PyInstaller for standalone .exe, Docker support

---

## Key Commands

### Web Interface (React Frontend)
```bash
cd frontend/
npm install
npm start
npm run build
npm test
npm test -- --watchAll=false
npm test -- filename.test.js
```

### Python Backend
```bash
python -m pytest
python -m pytest tests/
python -m pytest tests/config/
python -m pytest tests/test_paths.py
python -m pytest tests/test_paths.py::test_function_name
python -m pytest -m "not slow"
python -m pytest -m integration
```

### Build Executable
```bash
python build.py
python build_executable.py
```

### Linting
```bash
python -m pylint src/
cd frontend && npm run lint
```

---

## Known Issues (from CODE_REVIEW.md)

### CRITICAL
1. **God Class** - `GUInew_optimized.py` is 8600+ lines with 200+ methods, violating single responsibility. Contains massive code duplication (three ~100-line sorting methods).

### HIGH Severity
1. Multiple route files instantiate services at module level instead of using shared `ConfigService` (compilation.py, tts.py, backgrounds.py, music.py, subreddit.py)
2. `config_service.py` has a singleton without thread safety
3. `video_service.py` is 1047 lines and should be split
4. CORS allows all origins in some configurations
5. Bare `except:` clauses in GUI code catch `KeyboardInterrupt`

### MEDIUM Severity
1. Debug logging statements left in production code (background_service.py)
2. Path validation uses string `startswith` instead of `resolve()` (results.py)
3. Auth placeholder code checks `request.state.user` but never sets it
4. No rate limiting or authentication middleware on the API
5. Class-level module cache in `ConfigManager` shared across instances

### Other Issues
1. **Duplicate package.json files**: Root `package.json` has minimal Vite deps, while `frontend/package.json` has the actual React app dependencies
2. **Exposed credentials in config.toml**: Contains what appear to be real Reddit API credentials and TikTok session IDs
3. **Heavy optional dependencies**: AI/ML stack (torch, transformers, spacy, sentence-transformers) adds ~3GB. Can be omitted for random post selection mode.

---

## Entry Points

- `python launcher.py` - Recommended unified launcher (pick GUI or Web)
- `python main.py` - CLI video generation
- `python GUInew_optimized.py` - Desktop GUI directly
- `python -m backend.main` or `python backend/main.py` - FastAPI server directly

---

## Key Files

| File | Description |
|------|-------------|
| `main.py` | CLI entry point |
| `GUInew_optimized.py` | Tkinter GUI |
| `backend/app.py` | FastAPI application |
| `frontend/src/App.js` | React main component |
| `config/manager.py` | ConfigManager for TOML |
| `config.toml` | Main configuration |
| `build.py` / `build_executable.py` | Build standalone .exe |

---

## Code Style Guidelines

### Python Style
- Follow PEP 8 with 100 character line limit
- Use type hints where beneficial (from typing import)
- snake_case for functions/variables, PascalCase for classes
- Use docstrings for all public functions/classes
- Import order: stdlib, third-party, local modules
- Use f-strings for string formatting
- Handle exceptions with specific exception types, avoid bare except

### JavaScript/React Style
- Use functional components with hooks (useState, useEffect, etc.)
- Use const/let instead of var
- Use ES6+ syntax: arrow functions, destructuring, spread operator
- camelCase for variables/functions, PascalCase for component names
- Use PropTypes or TypeScript for prop validation
- Use CSS modules or styled-components approach
- Follow existing patterns in src/components/ and src/pages/

---

## Error Handling Patterns

### Python
```python
import logging
logger = logging.getLogger(__name__)

try:
    result = some_function()
except FileNotFoundError as e:
    logger.error(f"Required file not found: {e}")
    raise
except ValueError as e:
    logger.warning(f"Invalid value: {e}")
    raise
```

### JavaScript
```javascript
try {
  const data = await fetchData();
  setData(data);
} catch (error) {
  console.error('Failed to fetch data:', error);
  setError('Failed to load data. Please try again.');
}
```

---

## Testing Guidelines

- Python tests: tests/ directory, test_*.py naming
- Use pytest fixtures for setup/teardown
- Mark slow tests with @pytest.mark.slow
- Mark integration tests with @pytest.mark.integration
- React tests: frontend/src/__tests__/, *.test.js or *.test.jsx
- Use React Testing Library for component testing

---

Last updated: Monday 6 April 2026

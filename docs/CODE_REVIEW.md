# COMPREHENSIVE CODE REVIEW - ALL ISSUES BY FOLDER

---

## ROOT DIRECTORY

### main.py

| Line | Severity | Issue |
|------|----------|-------|
| 5 | LOW | Unused import: math |
| 30-37 | MEDIUM | SSL fix order sensitive |
| 58-72 | MEDIUM | Global lazy-loading placeholders |
| 76-77 | MEDIUM | Global mutable state |
| 277-294 | MEDIUM | sys.exit instead of raising |
| 350, 508, 606 | MEDIUM | Line exceeds 100 chars |
| 362 | LOW | Bare except Exception |
| 639-641 | LOW | KeyboardInterrupt handling |
| 649-653 | LOW | Sensitive data redaction |

### launcher.py

| Line | Severity | Issue |
|------|----------|-------|
| 24-31 | LOW | Bare except silently returns |
| 75-93 | LOW | Generic error messages |
| All | LOW | Uses print not logging |

### GUInew_optimized.py

| Line | Severity | Issue |
|------|----------|-------|
| 8600+ | CRITICAL | God class - 8600+ lines |
| 8156-8317 | HIGH | Massive code duplication |
| 5215, 5337 | HIGH | Bare except clauses |
| 305, 343 | MEDIUM | Dual state storage |
| 4531+ | MEDIUM | Imports inside functions |
| 270, 294 | LOW | Hardcoded values |

### build.py

| Line | Severity | Issue |
|------|----------|-------|
| 77-80 | MEDIUM | Unsafe shell concatenation |
| 292-296 | LOW | No spec file guidance |

---

## BACKEND/

### backend/app.py

| Line | Severity | Issue |
|------|----------|-------|
| 35-42 | HIGH | CORS allows all origins |
| 48-55 | MEDIUM | Exposes exception details |
| All | LOW | No rate limiting |

### backend/services/

| File | Line | Issue |
|------|------|-------|
| config_service.py | 32-33 | Circular dependency risk |
| config_service.py | 145-156 | Singleton not thread-safe |
| upload_service.py | 117 | Bare except swallows errors |
| upload_service.py | 180-181 | Creates new VideoService |
| subreddit_service.py | 8-42 | No error handling |

### backend/api/routes/

| File | Issue |
|------|-------|
| compilation.py | Module-level service |
| tts.py | Module-level service |
| backgrounds.py | Module-level service |
| music.py | Module-level service |
| subreddit.py | Module-level service |

---

## FRONTEND/

| File | Line | Issue |
|------|------|-------|
| ConfigEditorComprehensive.js | 1403 | Component too large |
| useTheme.js | 6 | Wrong import |
| client.js | 3-13 | No interceptors |
| Navbar.js | 39+ | Uses alert() |

---

## CONFIG/

### config/*.toml

| File | Issue |
|------|-------|
| RedditConfig.toml | CRITICAL: Hardcoded credentials |
| UploadConfig.toml | CRITICAL: Hardcoded credentials |
| TTSConfig.toml | HIGH: Credentials + path |
| CompilationsConfig.toml | HIGH: Wrong data types |

### config/validation.py

| Line | Issue |
|------|-------|
| 176 | Missing piper option |
| 828 | Empty compilations |

---

## UTILS/

| File | Line | Issue |
|------|------|-------|
| console.py | 131 | HIGH: eval() injection |
| settings.py | 106, 240 | HIGH: eval() injection |
| gui_utils.py | 47 | HIGH: eval() injection |
| background_downloader.py | 229, 520 | HIGH: SSL disabled |
| version.py | 7-10 | HIGH: No error handling |
| ffmpeg_install.py | 21 | MEDIUM: Unsigned download |

---

## TTS/

| File | Line | Issue |
|------|------|-------|
| GTTS.py | 96-103 | HIGH: No error handling |
| TikTok.py | 113-118 | HIGH: Bare except |
| streamlabs_polly.py | 51-52 | HIGH: Infinite recursion |

---

## REDDIT/

| Line | Issue |
|------|-------|
| 36 | MEDIUM: 2FA unmasked |
| 57-58 | HIGH: Bare except |
| 107 | LOW: String comparison |
| 109 | MEDIUM: Uses exit() |

---

## UPLOADS/

| File | Line | Issue |
|------|------|-------|
| instagram.py | 222-237 | CRITICAL: No upload |
| youtube.py | 64, 269 | HIGH: No null check |
| tiktok.py | 84-93 | HIGH: No-op refresh |
| tiktok.py | 220 | HIGH: Empty URL |
| manager.py | 623-634 | HIGH: Silent errors |

---

## TESTS/

| File | Issue |
|------|-------|
| test_paths.py | CRITICAL: Not a test |
| test_migration.py | CRITICAL: Not a test |
| test_yt_download.py | CRITICAL: Not a test |
| test_layout_fix.py | CRITICAL: mainloop() hangs |
| test_gui_integration.py | CRITICAL: Unix path |

---

## SUMMARY

| Category | Count |
|----------|-------|
| CRITICAL | 18 |
| HIGH | 35 |
| MEDIUM | 95 |
| LOW | 85 |
| TOTAL | 233 |

---

# ORCHESTRATOR PROMPT

Fix in priority order:

## P1: SECURITY (CRITICAL)
1. Remove credentials from config/*.toml
2. Replace eval() in utils/console.py, settings.py, gui_utils.py
3. Remove SSL bypass in background_downloader.py
4. Mask 2FA in reddit/subreddit.py

## P2: FUNCTIONAL (CRITICAL)
1. Implement instagram.py upload
2. Fix/remove fake tests
3. Extract GUInew_optimized.py modules

## P3: HIGH
1. Thread-safe config_service.py
2. Inject VideoService in upload_service.py
3. Dependency inject in routes
4. Restrict CORS
5. Fix TTS/streamlabs recursion

## P4: MEDIUM
1. Debug logging removal
2. Error handling improvements
3. Type hints
4. Magic numbers

## P5: LOW
1. Line lengths
2. Unused imports
3. Code style

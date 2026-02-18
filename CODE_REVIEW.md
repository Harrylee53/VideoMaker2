# COMPREHENSIVE CODE REVIEW - ALL ISSUES BY FOLDER

---

## ROOT DIRECTORY

### main.py

| Line | Severity | Issue |
|------|----------|-------|
| 5 | LOW | Unused import: `math` (used at line 260) |
| 30-37 | MEDIUM | SSL fix order sensitive - must be before other SSL imports |
| 58-72 | MEDIUM | Global lazy-loading placeholders (module_cache variables) |
| 76-77 | MEDIUM | Global mutable state (redditid, reddit_object) |
| 250, 261, 268, 296 | LOW | Magic numbers ("10", "30", "50", "70") instead of constants |
| 277-294 | MEDIUM | BackgroundVideoDownloadError uses sys.exit(1) instead of raising |
| 350 | MEDIUM | Line exceeds 100 chars - complex ordinal logic |
| 362 | LOW | Bare `except Exception:` in run_many |
| 508 | MEDIUM | Line exceeds 100 chars - long welcome message |
| 606 | MEDIUM | Line exceeds 100 chars - complex ordinal logic |
| 639-641 | LOW | KeyboardInterrupt handling - uses sys.exit instead of raise |
| 649-653 | LOW | Sensitive data redaction could be bypassed |
| 642-669 | MEDIUM | ResponseException uses generic Exception handling |

### launcher.py

| Line | Severity | Issue |
|------|----------|-------|
| 24-31 | LOW | Bare `except Exception:` silently returns |
| 75-80 | LOW | ModuleNotFoundError - no helpful error message |
| 84-93 | LOW | ImportError - generic message without specific instructions |
| All | LOW | Uses print() instead of logging module |
| 1 | LOW | Missing return type hint on main() |

### GUInew_optimized.py

| Line | Severity | Issue |
|------|----------|-------|
| 39-106 | MEDIUM | TkinterLogHandler class in module - should be separate file |
| 270 | LOW | Hardcoded UPLOAD_PLATFORM_ORDER list |
| 294 | LOW | Hardcoded window size "1920x1080" |
| 305 | MEDIUM | module_cache used for unsaved changes tracking |
| 339 | LOW | diagnostic_buttons list populated but never used |
| 343 | MEDIUM | Dual state storage (self.config, self.input_widgets, module_cache, upload_queue_state) |
| 409 | LOW | Uses deprecated Notebook.bind pattern |
| 4531, 5077, 5113, 5209, 5214 | MEDIUM | Import side effects inside functions |
| 5215, 5337, 5459, 5462 | HIGH | Bare `except:` clauses - catches everything including KeyboardInterrupt |
| 5599 | LOW | root.after with lambda - potential late binding in loops |
| 6059, 6167, 6309 | LOW | Three similar sorting methods - code duplication |
| 6535 | MEDIUM | Complex save_config with try/except - difficult to debug |
| 7183, 7228, 7263, 7328 | LOW | Debug print statements in production |
| 8156-8317 | HIGH | Three ~100-line sorting methods - massive duplication |
| 8600+ | CRITICAL | God class - 8600+ lines, 200+ methods violates single responsibility |
| 8671 | LOW | Silent except (KeyError, AttributeError): pass |
| Various | MEDIUM | Mixed pack() and grid() in same containers |
| Various | MEDIUM | Lambda capture issues in loops (lines 2752, 6938) |

### build.py

| Line | Severity | Issue |
|------|----------|-------|
| 77-80 | MEDIUM | Unsafe shell command concatenation with shell=True on Windows |
| 292-296 | LOW | Exits on missing spec file with no creation guidance |
| 505-508 | LOW | No frontend build verification when --exe specified |

### build_executable.py

| Line | Severity | Issue |
|------|----------|-------|
| 47-71 | MEDIUM | No build output verification - doesn't check if exe was created |
| 89-93 | LOW | Silent failure on build errors - generic exception |

---

## BACKEND/

### backend/app.py

| Line | Severity | Issue |
|------|----------|-------|
| 1-10 | MEDIUM | Deferred imports for when FastAPI unavailable - makes debugging harder |
| 35-42 | HIGH | CORS allows all origins with allow_origins=["*"] - security risk |
| 48-55 | MEDIUM | Global exception handler exposes str(exc) - potential info leak |
| 48-55 | MEDIUM | No custom handler for Pydantic validation errors |
| All | LOW | No rate limiting middleware |
| All | LOW | No authentication/authorization middleware |

### backend/main.py

| Line | Severity | Issue |
|------|----------|-------|
| All | LOW | Minimal file - just imports and runs uvicorn |

### backend/api/routes/videos.py

| Line | Severity | Issue |
|------|----------|-------|
| 70-107 | MEDIUM | 37 lines of duplicate timestamp parsing - should be utility |
| 239 | LOW | TODO comment not addressed: "Integrate with actual upload queue/service" |
| All | MEDIUM | Auth placeholder code checks request.state.user but never sets it |
| All | LOW | Inconsistent logging formats |

### backend/api/routes/config.py

| Line | Severity | Issue |
|------|----------|-------|
| All | MEDIUM | No route prefix - routes under /config conflict with /config/{section} |
| 117 | LOW | Missing return type hint |

### backend/api/routes/compilation.py

| Line | Severity | Issue |
|------|----------|-------|
| 6 | HIGH | Service instantiated at module level - doesn't get shared ConfigService |

### backend/api/routes/tts.py

| Line | Severity | Issue |
|------|----------|-------|
| 6 | HIGH | Service instantiated at module level - doesn't get shared ConfigService |

### backend/api/routes/backgrounds.py

| Line | Severity | Issue |
|------|----------|-------|
| 6 | HIGH | Service instantiated at module level - doesn't get shared ConfigService |

### backend/api/routes/music.py

| Line | Severity | Issue |
|------|----------|-------|
| 6 | HIGH | Service instantiated at module level - doesn't get shared ConfigService |

### backend/api/routes/subreddit.py

| Line | Severity | Issue |
|------|----------|-------|
| 6 | HIGH | Service instantiated at module level - doesn't get shared ConfigService |

### backend/api/routes/results.py

| Line | Severity | Issue |
|------|----------|-------|
| All | MEDIUM | Path validation uses string startswith instead of resolve() - fragile |
| All | LOW | Hardcoded Path("results").resolve() instead of config/env |

### backend/api/models/video.py

| Line | Severity | Issue |
|------|----------|-------|
| All | LOW | Some response models use dict instead of proper schemas |

### backend/api/models/compilation.py

| Line | Severity | Issue |
|------|----------|-------|
| All | MEDIUM | Missing Field() wrappers on model fields |

### backend/services/video_service.py

| Line | Severity | Issue |
|------|----------|-------|
| 87 | MEDIUM | Magic number: SUBPROCESS_TIMEOUT = 3600 |
| 89 | MEDIUM | Magic number: DEFAULT_MAX_HISTORY_SIZE = 500 |
| 1047 | HIGH | 1047 lines - service too large, should be split |
| All | MEDIUM | Inconsistent logging format |

### backend/services/config_service.py

| Line | Severity | Issue |
|------|----------|-------|
| 32-33 | HIGH | Imports BackgroundService and MusicService at module level - circular dependency risk |
| 145-156 | HIGH | Singleton without thread safety - _lock = None not used |
| 56-57 | MEDIUM | Class-level cache shared across instances |
| 202-233 | LOW | No cache invalidation on external file changes |
| 250-266 | MEDIUM | Legacy save only backs up if file exists |
| 351-354 | MEDIUM | Modular save doesn't backup new files |
| 284-333 | LOW | Bitwise AND (&=) can mask failures |

### backend/services/background_service.py

| Line | Severity | Issue |
|------|----------|-------|
| 62-66 | MEDIUM | Debug logging left in production: logger.warning(f"[DEBUG]...") |
| 184-193 | MEDIUM | Debug logging left in production |
| 290 | MEDIUM | Service too large - 290 lines |

### backend/services/music_service.py

| Line | Severity | Issue |
|------|----------|-------|
| All | MEDIUM | Duplicate file stat logic between list_background_audios() and get_audio_details() |
| 414 | MEDIUM | Service moderately sized |

### backend/services/subreddit_service.py

| Line | Severity | Issue |
|------|----------|-------|
| 8-42 | HIGH | No error handling at all - bare method |
| 14 | LOW | Hardcoded subreddit list |
| 34-38 | LOW | Hardcoded search results instead of real API |

### backend/services/tts_service.py

| Line | Severity | Issue |
|------|----------|-------|
| 68 | MEDIUM | asyncio.run_coroutine_threadsafe called from sync callback - can fail if loop not running |
| 137 | LOW | Service small but minimal error handling |

### backend/services/co

#!/usr/bin/env python
import argparse
import json
import logging
import math
import sys
import os
from os import name
from pathlib import Path
from subprocess import Popen
from typing import NoReturn, Optional, List
import re
import threading
import ssl
import traceback
import warnings
import time


def _configure_console_encoding() -> None:
    """Use UTF-8 for redirected output and legacy Windows consoles.

    The web service captures this process's output and status messages may
    contain emoji.  A Windows process launched with a legacy ANSI code page
    otherwise raises ``UnicodeEncodeError`` before the real error can be
    reported.
    """
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            # Some embedded/frozen launchers expose immutable or closed streams.
            # In that case, leave the launcher-provided stream unchanged.
            continue


_configure_console_encoding()


class _ThreadTaggedOutput:
    """Prefix worker output so parallel progress stays attached to its video."""

    def __init__(self, stream, total: int) -> None:
        self._stream = stream
        self._total = total
        self._local = threading.local()
        self._lock = threading.RLock()

    def set_video(self, index: int) -> None:
        self._local.index = index
        self._local.buffer = ""

    def clear_video(self) -> None:
        self.flush()
        self._local.index = None
        self._local.buffer = ""

    def write(self, text: str) -> int:
        index = getattr(self._local, "index", None)
        if index is None:
            with self._lock:
                return self._stream.write(text)

        pending = getattr(self._local, "buffer", "") + text
        lines = pending.splitlines(keepends=True)
        self._local.buffer = ""
        with self._lock:
            for line in lines:
                if line.endswith(("\n", "\r")):
                    content = line.rstrip("\r\n")
                    self._stream.write(f"[VIDEO:{index}/{self._total}] {content}\n")
                else:
                    self._local.buffer = line
        return len(text)

    def flush(self) -> None:
        index = getattr(self._local, "index", None)
        pending = getattr(self._local, "buffer", "")
        with self._lock:
            if index is not None and pending:
                self._stream.write(f"[VIDEO:{index}/{self._total}] {pending}\n")
                self._local.buffer = ""
            self._stream.flush()

    def __getattr__(self, name):
        return getattr(self._stream, name)

# =============================================================================
# SSL CERTIFICATE FIX FOR WINDOWS PYTHON
# =============================================================================
# This fixes the "SSL: CERTIFICATE_VERIFY_FAILED" error that occurs on Windows
# with the Microsoft Store version of Python, which doesn't have access to the
# system's root certificates by default.
# 
# Error: "certificate verify failed: unable to get local issuer certificate"
# 
# This must be done BEFORE any imports that use SSL (like requests, yt_dlp, etc.)
# =============================================================================

# Use certifi for proper SSL verification with trusted CA certificates
try:
    import certifi
    os.environ['SSL_CERT_FILE'] = certifi.where()
    os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()
except ImportError:
    # Fallback: If certifi is not available, log a warning
    print("Warning: certifi not installed. SSL verification may fail on Windows.")
    print("Install with: pip install certifi")

# =============================================================================
# PIL Compatibility Patch for Pillow 10.0.0+
# moviepy 1.0.3 uses PIL.Image.ANTIALIAS which was removed in Pillow 10.0.0
# This patch adds ANTIALIAS as an alias for Resampling.LANCZOS
# =============================================================================
try:
    from PIL import Image
    if not hasattr(Image, 'ANTIALIAS'):
        Image.ANTIALIAS = Image.Resampling.LANCZOS
except ImportError:
    pass

from config.migrate import migrate_config, check_needs_migration

__VERSION__ = "3.3.0"

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Debug logger for video generation failures
from utils.debug_logger import DebugLogger
debug_logger = DebugLogger()

# Progress step percentages
PROGRESS_SCREENSHOT = 10
PROGRESS_COMMENT = 30
PROGRESS_VOICE = 50
PROGRESS_BACKGROUND = 70

# Print simple welcome message instead of ASCII art
print("Reddit Video Maker Bot")

# =============================================================================
# LAZY-LOADED PIPELINE MODULES (Module Cache Pattern)
# =============================================================================
# These module-level variables implement a lazy-loading pattern for heavy
# dependencies. This architecture is required because:
#
# 1. STARTUP PERFORMANCE: Importing video processing libraries (PIL, moviepy,
#    ffmpeg, etc.) takes 2-5 seconds. By deferring these imports, the CLI
#    can parse arguments and validate config before loading heavy modules.
#
# 2. OPTIONAL DEPENDENCIES: Some modules are only needed for specific features
#    (e.g., upload workflow). Users who don't use uploads won't load those deps.
#
# 3. THREAD SAFETY: The _PIPELINE_IMPORT_LOCK ensures thread-safe initialization
#    when the GUI preloads modules while CLI validates settings.
#
# This pattern is a deliberate trade-off: global state for significant startup
# performance gains. The alternative (dependency injection) would require
# restructuring the entire pipeline and GUI integration.
# =============================================================================
ResponseException = None
get_subreddit_threads = None
save_text_to_mp3 = None
get_screenshots_of_reddit_posts = None
get_background_config = None
download_background_video = None
download_background_audio = None
chop_background = None
make_final_video = None
make_final_video_with_platforms = None
BackgroundVideoDownloadError = None

UploadWorkflow = None

_PIPELINE_IMPORT_LOCK = threading.Lock()

# =============================================================================
# GLOBAL RUNTIME STATE
# =============================================================================
# These variables hold runtime state during video generation. They are used
# for cleanup operations in shutdown(). Initialized to None to make the
# uninitialized state explicit and catch access-before-assignment bugs.
#
# Note: These cannot be easily passed as parameters because shutdown() is
# called from signal handlers and atexit callbacks where parameter passing
# is not feasible.
# =============================================================================
redditid: Optional[int] = None
reddit_object: Optional[dict] = None

upload_workflow = None
upload_worker_thread = None


def _ensure_video_dependencies_loaded():
    """Lazy load heavy video generation dependencies on demand."""
    global ResponseException, get_subreddit_threads
    global save_text_to_mp3, get_screenshots_of_reddit_posts
    global get_background_config, download_background_video
    global download_background_audio, chop_background, make_final_video, make_final_video_with_platforms
    global BackgroundVideoDownloadError

    with _PIPELINE_IMPORT_LOCK:
        if get_subreddit_threads is not None:
            return

        print("STATUS: Loading Reddit API...")
        from prawcore import ResponseException as _ResponseException
        from reddit.subreddit import get_subreddit_threads as _get_subreddit_threads
        ResponseException = _ResponseException
        get_subreddit_threads = _get_subreddit_threads

        print("STATUS: Loading TTS engine...")
        from video_creation.voices import save_text_to_mp3 as _save_text_to_mp3
        save_text_to_mp3 = _save_text_to_mp3

        print("STATUS: Loading screenshot tools...")
        from video_creation.screenshot_downloader import get_screenshots_of_reddit_posts as _get_screenshots
        get_screenshots_of_reddit_posts = _get_screenshots

        print("STATUS: Loading background processor...")
        from video_creation.background import (
            get_background_config as _get_background_config,
            download_background_video as _download_background_video,
            download_background_audio as _download_background_audio,
            chop_background as _chop_background,
            BackgroundVideoDownloadError as _BackgroundVideoDownloadError,
        )
        get_background_config = _get_background_config
        download_background_video = _download_background_video
        download_background_audio = _download_background_audio
        chop_background = _chop_background
        BackgroundVideoDownloadError = _BackgroundVideoDownloadError

        print("STATUS: Loading video composer...")
        from video_creation.final_video import make_final_video as _make_final_video, make_final_video_with_platforms as _make_final_video_with_platforms
        make_final_video = _make_final_video
        make_final_video_with_platforms = _make_final_video_with_platforms
        
        print("STATUS: Video pipeline ready")


def _ensure_upload_workflow_loaded():
    """Lazy load upload workflow dependencies on demand."""
    global UploadWorkflow, upload_workflow
    
    with _PIPELINE_IMPORT_LOCK:
        if UploadWorkflow is not None:
            return
        
        print("STATUS: Loading upload workflow...")
        from uploads.workflow import UploadWorkflow as _UploadWorkflow
        UploadWorkflow = _UploadWorkflow


def _initialize_upload_workflow(settings):
    """Initialize upload workflow with config."""
    global upload_workflow
    
    if upload_workflow is not None:
        return upload_workflow
    
    try:
        _ensure_upload_workflow_loaded()
        upload_config = settings.get_upload_settings()
        
        upload_workflow = UploadWorkflow(upload_config)
        
        # Setup event callback for logging
        def on_upload_event(event):
            event_type = event.event_type
            platform = event.platform
            job_id = event.job_id
            
            if event_type == "job_queued":
                logger.info(f"Upload queued: {platform} ({job_id})")
            elif event_type == "job_completed":
                logger.info(f"Upload completed: {platform} ({job_id})")
            elif event_type == "job_failed":
                error = event.data.get('error', 'Unknown error')
                logger.error(f"Upload failed: {platform} ({job_id}): {error}")
            elif event_type == "progress":
                percentage = event.data.get('percentage', 0)
                logger.debug(f"Upload progress: {platform} {percentage:.1f}%")
        
        upload_workflow.add_event_callback(on_upload_event)
        
        return upload_workflow
    
    except Exception as e:
        logger.error(f"Failed to initialize upload workflow: {e}")
        return None


_SENSITIVE_FIELDS = frozenset([
    "tiktok_sessionid",
    "elevenlabs_api_key", 
    "api_key",
    "access_token",
    "refresh_token",
    "client_secret",
    "client_id",
    "password",
    "secret",
])


def _redact_sensitive_data(app_settings: dict, tts_settings: dict, reddit_settings: dict) -> dict:
    """
    Create a redacted copy of settings for safe error reporting.
    
    Recursively redacts all known sensitive field names to prevent
    accidental exposure of API keys, tokens, and credentials in logs
    and error reports.
    """
    def redact_dict(d: dict) -> dict:
        result = {}
        for key, value in d.items():
            if key.lower() in _SENSITIVE_FIELDS or any(
                sensitive in key.lower() for sensitive in ["key", "token", "secret", "password", "credential"]
            ):
                result[key] = "***REDACTED***"
            elif isinstance(value, dict):
                result[key] = redact_dict(value)
            else:
                result[key] = value
        return result
    
    return {
        "app": redact_dict(app_settings) if app_settings else {},
        "tts": redact_dict(tts_settings) if tts_settings else {},
        "reddit": redact_dict(reddit_settings) if reddit_settings else {},
    }


def _queue_video_uploads(
    reddit_object,
    upload_workflow,
    target_platforms: Optional[List[str]] = None,
    disable_uploads: bool = False
) -> bool:
    """
    Queue a video for uploads to enabled platforms.
    
    Args:
        reddit_object: Reddit object from get_subreddit_threads
        upload_workflow: UploadWorkflow instance
        target_platforms: Override target platforms
        disable_uploads: Skip upload workflow entirely
        
    Returns:
        True if uploads were queued successfully
    """
    if disable_uploads or upload_workflow is None:
        return False
    
    try:
        # Find the latest video in results directory
        subreddit = reddit_object.get('subreddit', 'askreddit')
        results_dir = Path(f"results/{subreddit}")
        
        if not results_dir.exists():
            logger.warning(f"Results directory not found: {results_dir}")
            return False
        
        # Find most recent MP4 file(s)
        mp4_files = list(results_dir.glob("*.mp4"))
        if not mp4_files:
            logger.warning(f"No MP4 files found in {results_dir}")
            return False
        
        # Sort by modification time, get most recent
        latest_video = max(mp4_files, key=lambda p: p.stat().st_mtime)
        
        logger.info(f"Queueing video for upload: {latest_video}")
        
        # Queue for platforms
        jobs = upload_workflow.queue_video_for_platforms(
            video_path=str(latest_video),
            reddit_obj=reddit_object,
            force_platforms=target_platforms
        )
        
        if jobs:
            logger.info(f"Queued {len(jobs)} upload job(s)")
            return True
        else:
            logger.warning("No upload jobs were created")
            return False
    
    except Exception as e:
        logger.error(f"Error queueing video uploads: {e}")
        return False


def main(POST_ID=None, upload_workflow=None, target_platforms: Optional[List[str]] = None, 
         disable_uploads: bool = False) -> None:
    """
    Main video generation pipeline.
    
    Args:
        POST_ID: Optional specific post ID to process
        upload_workflow: Optional UploadWorkflow instance for queuing uploads
        target_platforms: Override target platforms for upload
        disable_uploads: Completely disable upload workflow
    """
    global redditid, reddit_object
    # Ensure modules are loaded (may have been preloaded already)
    _ensure_video_dependencies_loaded()
    stage_started = time.perf_counter()
    print("STAGE_START: reddit", flush=True)
    print("STATUS: Getting subreddit threads...", flush=True)
    reddit_object = get_subreddit_threads(POST_ID)
    print(f"STEP_COMPLETE: GET_THREADS {PROGRESS_SCREENSHOT}", flush=True)
    print(f"STAGE_TIMING: reddit {int((time.perf_counter() - stage_started) * 1000)}", flush=True)
    redditid = id(reddit_object)
    
    # TTS generation - this can take a while, so emit progress during it
    stage_started = time.perf_counter()
    print("STAGE_START: tts", flush=True)
    print("STATUS: Generating TTS (voice)...", flush=True)
    print("PROGRESS: TTS starting...", flush=True)
    length, number_of_comments = save_text_to_mp3(reddit_object)
    length = math.ceil(length)
    print("PROGRESS: TTS voice generation complete", flush=True)
    print(f"STEP_COMPLETE: TTS {PROGRESS_COMMENT}", flush=True)
    print(f"STAGE_TIMING: tts {int((time.perf_counter() - stage_started) * 1000)}", flush=True)

    # Get the actual number of screenshots/images created
    # This will be different in story mode due to the "End of Post" frame
    stage_started = time.perf_counter()
    print("STAGE_START: screenshots", flush=True)
    print("STATUS: Downloading screenshots...", flush=True)
    print("PROGRESS: SCREENSHOTS starting - fetching Reddit post...", flush=True)
    actual_screenshot_count = get_screenshots_of_reddit_posts(reddit_object, number_of_comments)
    print(f"DEBUG: actual_screenshot_count = {actual_screenshot_count}", flush=True)
    print("PROGRESS: SCREENSHOTS download complete", flush=True)
    print(f"STEP_COMPLETE: SCREENSHOTS {PROGRESS_VOICE}", flush=True)
    print(f"STAGE_TIMING: screenshots {int((time.perf_counter() - stage_started) * 1000)}", flush=True)

    stage_started = time.perf_counter()
    print("STAGE_START: background", flush=True)
    print("STATUS: Preparing background...", flush=True)
    print("PROGRESS: BACKGROUND getting config...", flush=True)
    bg_config = {
        "video": get_background_config("video"),
        "audio": get_background_config("audio"),
    }
    print("PROGRESS: BACKGROUND downloading video...", flush=True)
    try:
        download_background_video(bg_config["video"])
    except BackgroundVideoDownloadError as e:
        error_msg = f"Background video missing: {str(e)}"
        print(f"ERROR: {error_msg}", flush=True)
        print("ERROR: The background video could not be downloaded because it was not found (404). "
              "Please check the video URL or select a different background.", flush=True)
        log_path = debug_logger.save_failure_log(error_msg=error_msg, exception_obj=e)
        print(f"[INFO] Debug log saved to: {log_path}", flush=True)
        raise
    print("PROGRESS: BACKGROUND downloading audio...", flush=True)
    try:
        download_background_audio(bg_config["audio"])
    except BackgroundVideoDownloadError as e:
        error_msg = f"Background audio missing: {str(e)}"
        print(f"ERROR: {error_msg}", flush=True)
        print("ERROR: The background audio could not be downloaded because it was not found (404). "
              "Please check the audio URL or select a different background.", flush=True)
        log_path = debug_logger.save_failure_log(error_msg=error_msg, exception_obj=e)
        print(f"[INFO] Debug log saved to: {log_path}", flush=True)
        raise
    print("PROGRESS: BACKGROUND processing video...", flush=True)
    chop_background(bg_config, length, reddit_object)
    print("PROGRESS: BACKGROUND processing complete", flush=True)
    print(f"STEP_COMPLETE: BACKGROUND {PROGRESS_BACKGROUND}", flush=True)
    print(f"STAGE_TIMING: background {int((time.perf_counter() - stage_started) * 1000)}", flush=True)

    # Platform-specific variants are only useful when this generation run is
    # explicitly coupled to an upload workflow.  The web API queues publishing
    # separately, so rendering every enabled platform here wastes several
    # minutes and hundreds of megabytes for an ordinary Create request.
    upload_settings = None
    platform_configs = []

    if upload_workflow is not None and not disable_uploads:
        try:
            from utils import settings
            upload_settings = settings.get_upload_settings()

            requested_platforms = set(target_platforms or [])
            for platform, config in upload_settings.items():
                if config.get('enabled', False) and (
                    not requested_platforms or platform in requested_platforms
                ):
                    platform_configs.append({
                        'platform': platform,
                        'output_profile': config.get('output_profile', '')
                    })
        except Exception as e:
            print(f"Warning: Could not load upload settings for platform rendering: {e}")
            platform_configs = []
    
    stage_started = time.perf_counter()
    print("STAGE_START: render", flush=True)
    if platform_configs:
        # Use platform-aware rendering
        print(f"STATUS: Creating platform variants for {len(platform_configs)} platforms...")
        make_final_video_with_platforms(actual_screenshot_count, length, reddit_object, bg_config, platform_configs)
    else:
        # Use standard rendering
        make_final_video(actual_screenshot_count, length, reddit_object, bg_config)
    print(f"STAGE_TIMING: render {int((time.perf_counter() - stage_started) * 1000)}", flush=True)
    
    # Queue uploads if enabled
    if upload_workflow and not disable_uploads:
        _queue_video_uploads(reddit_object, upload_workflow, target_platforms, disable_uploads)

def run_many(times, upload_workflow=None, target_platforms: Optional[List[str]] = None, 
             disable_uploads: bool = False, max_parallel: int = 1) -> None:
    """
    Run video generation multiple times.
    
    Args:
        times: Number of videos to generate
        upload_workflow: Optional UploadWorkflow instance
        target_platforms: Override target platforms for upload
        disable_uploads: Disable upload workflow
        max_parallel: Maximum number of videos to generate in parallel (default: 1 for sequential)
    """
    try:
        from utils.subreddit import clear_session_tracking
        clear_session_tracking()
    except ImportError:
        pass

    print(f"BATCH_START: {times}", flush=True)
    
    # For parallel execution, use ThreadPoolExecutor
    if max_parallel > 1:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        # Enable parallel mode for thread-safe Rich progress
        try:
            from utils.console import set_parallel_mode
            set_parallel_mode(True)
        except ImportError:
            pass
        
        original_stdout = sys.stdout
        tagged_output = _ThreadTaggedOutput(original_stdout, times)
        sys.stdout = tagged_output
        
        def run_single_video(x):
            """Run a single video generation in a thread."""
            tagged_output.set_video(x)
            thread_id = threading.current_thread().name
            if sys.platform == "win32":
                print(f"[Thread-{thread_id}] Starting video {x}/{times}")
            else:
                print_step(f"[Thread-{thread_id}] Starting video {x}/{times}")
            
            try:
                main(upload_workflow=upload_workflow, target_platforms=target_platforms, 
                     disable_uploads=disable_uploads)
                print(f"VIDEO_COMPLETE: {x}", flush=True)
                return (x, True, None)
            except Exception as e:
                print_step(f"[Thread-{thread_id}] Iteration {x} failed: {e}")
                logger.exception(f"Iteration {x} failed with traceback:")
                log_path = debug_logger.save_failure_log(
                    error_msg=f"Iteration {x} failed: {e}",
                    exception_obj=e
                )
                print(f"[INFO] Debug log saved to: {log_path}")
                return (x, False, str(e))
            finally:
                tagged_output.clear_video()
        
        # Run videos in parallel using ThreadPoolExecutor
        try:
            with ThreadPoolExecutor(max_workers=max_parallel) as executor:
                futures = {executor.submit(run_single_video, x): x for x in range(1, times + 1)}
                
                completed = 0
                for future in as_completed(futures):
                    future.result()
                    completed += 1
                    print(f"Batch Progress: {completed}/{times} videos completed")
        finally:
            sys.stdout = original_stdout
        
        print("All videos completed!")
        return
    
    # Original sequential execution
    for x in range(1, times + 1):
        if sys.platform == "win32":
            print(f"On the {x}{'th' if x % 10 not in [1, 2, 3] or x % 100 in [11, 12, 13] else ('st' if x % 10 == 1 else ('nd' if x % 10 == 2 else 'rd'))} iteration of {times}")
        else:
            try:
                print_step(
                    f'on the {x}{("th", "st", "nd", "rd", "th", "th", "th", "th", "th", "th")[x % 10]} iteration of {times}'
                )
            except UnicodeEncodeError:
                print(f"On the {x}{'th' if x % 10 not in [1, 2, 3] or x % 100 in [11, 12, 13] else ('st' if x % 10 == 1 else ('nd' if x % 10 == 2 else 'rd'))} iteration of {times}")

        try:
            main(upload_workflow=upload_workflow, target_platforms=target_platforms, 
                 disable_uploads=disable_uploads)
        except Exception as e:
            print_step(f"Iteration {x} failed: {e}")
            logger.exception("Iteration failed with traceback:")
            log_path = debug_logger.save_failure_log(
                error_msg=f"Iteration {x} failed: {e}",
                exception_obj=e
            )
            print(f"[INFO] Debug log saved to: {log_path}")
            continue

        print(f"VIDEO_COMPLETE: {x}", flush=True)
        Popen("cls" if name == "nt" else "clear", shell=True).wait()

def shutdown() -> NoReturn:
    """Gracefully shuts down the application, performing cleanup if necessary."""
    print("Initiating shutdown...")
    if "redditid" in globals():
        print("Cleaning up temporary files...")
        try:
            cleanup(redditid)
            print("Temporary files cleaned up.")
        except Exception as e:
            print(f"Warning: Error during cleanup: {e}")
    else:
        print("No active Reddit ID found, skipping cleanup.")

    print("Exiting...")
    sys.exit()

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Reddit Video Maker Bot")
    parser.add_argument("--config", default="config.toml", help="Path to config.toml or config directory")
    parser.add_argument("--times-to-run", type=int, help="Number of videos to generate")
    parser.add_argument("--max-parallel", type=int, default=1, help="Maximum number of videos to generate in parallel (default: 1 for sequential)")
    parser.add_argument("--migrate-config", action="store_true", help="Migrate legacy config.toml to modular format")
    parser.add_argument("--no-migration-prompt", action="store_true", help="Skip migration prompt and use existing config")
    
    # Upload workflow flags
    parser.add_argument("--enable-uploads", action="store_true", default=False, 
                        help="Enable upload workflow (uploads videos after generation)")
    parser.add_argument("--disable-uploads", action="store_true", default=False, 
                        help="Disable upload workflow even if enabled in config")
    parser.add_argument("--target-platforms", type=str, 
                        help="Comma-separated list of platforms to upload to (e.g., youtube,tiktok)")
    parser.add_argument("--force-rerender", action="store_true", default=False,
                        help="Force re-render of platform variants")
    parser.add_argument("--upload-only", action="store_true", default=False,
                        help="Run upload worker without video generation (headless mode)")
    parser.add_argument("--upload-history", action="store_true", default=False,
                        help="Display upload history and exit")
    parser.add_argument("--upload-wait", action="store_true", default=False,
                        help="Wait for all queued uploads to complete before exiting")
    parser.add_argument("--upload-workers", type=int, default=1,
                        help="Number of parallel upload worker threads (default: 1)")
    
    args = parser.parse_args()
    
    # Resolve configuration paths
    directory = Path().absolute()
    config_input = args.config if args.config else "config.toml"
    config_path_obj = Path(config_input)
    if not config_path_obj.is_absolute():
        config_path_obj = directory / config_path_obj
    config_dir_obj = (
        config_path_obj.parent / "config"
        if config_path_obj.suffix == ".toml"
        else config_path_obj
    )
    
    # Handle migration flag
    if args.migrate_config:
        success = migrate_config(
            legacy_path=str(config_path_obj),
            config_dir=str(config_dir_obj),
            interactive=True,
            verbose=True
        )
        sys.exit(0 if success else 1)
    
    # Check if migration is needed and prompt user (unless disabled)
    if not args.no_migration_prompt and config_path_obj.suffix == ".toml":
        if check_needs_migration(str(config_path_obj), str(config_dir_obj)):
            try:
                from rich.console import Console
                from rich.prompt import Confirm
                console = Console()
                
                console.print("\n[bold yellow]⚠ Migration Available[/bold yellow]")
                console.print("You're using the legacy [cyan]config.toml[/cyan] file.")
                console.print("A new modular config system is available that offers better organization.\n")
                
                if Confirm.ask("Would you like to migrate to the modular config system now?", default=False):
                    console.print()
                    success = migrate_config(
                        legacy_path=str(config_path_obj),
                        config_dir=str(config_dir_obj),
                        interactive=False,
                        verbose=False
                    )
                    if success:
                        console.print("\n[green]Continue running with modular config? (Otherwise uses legacy config)[/green]")
                        if Confirm.ask("Use modular config now?", default=True):
                            config_path_obj = config_dir_obj
                            args.config = str(config_path_obj)
                else:
                    console.print("[dim]Tip: You can migrate later with: [cyan]python main.py --migrate-config[/cyan][/dim]")
            except KeyboardInterrupt:
                print("\nSkipping migration prompt...")
            except Exception as e:
                print(f"Migration prompt error (continuing with legacy config): {e}")
    
    # Recompute config directory in case selection changed
    if config_path_obj.is_dir():
        config_dir_obj = config_path_obj
    else:
        config_dir_obj = config_path_obj.parent / "config"
    
    # Import critical modules first for fast startup
    print("STATUS: Initializing core modules...")
    global save_data, settings, cleanup
    global print_markdown, print_step, print_substep, ffmpeg_install, id
    global checkversion

    # Import settings first (needed by console)
    from utils import settings
    from utils.id import id
    from utils.version import checkversion
    from utils.ffmpeg_install import ffmpeg_install
    from utils.cleanup import cleanup
    from utils.videos import save_data
    
    # Now import console after settings is loaded (console depends on settings)
    from utils.console import print_markdown, print_step, print_substep
    
    print("STATUS: Core modules loaded (heavy modules will load on-demand)")
    
    # Safe printing functions to handle encoding errors
    def safe_print_markdown(text):
        try:
            print_markdown(text)
        except UnicodeEncodeError:
            print(text.replace("#", "").strip())

    def safe_print_substep(text, style=""):
        try:
            print_substep(text, style=style)
        except UnicodeEncodeError:
            clean_text = re.sub(r':\w+:', '', text)
            print(clean_text)

    safe_print_markdown(
        "### Thanks for using this tool! Feel free to contribute to this project on GitHub! If you have any questions, feel free to join my Discord server or submit a GitHub issue. You can find solutions to many common problems in the documentation: https://reddit-video-maker-bot.netlify.app/        "
    )
    checkversion(__VERSION__)

    if sys.version_info < (3, 10):
        print(
            "VideoMaker requires Python 3.10 or newer. Please upgrade Python and try again."
        )
        sys.exit(1)

    ffmpeg_install()

    # Use the resolved config path from earlier
    config_path = str(config_path_obj)

    config_loaded = settings.check_toml(
        f"{directory}/utils/.config.template.toml", config_path
    )
    if not config_loaded:
        sys.exit()

    tts_settings = settings.get_tts_settings()
    tiktok_tts_session = os.getenv("VIDEOMAKER2_TTS_TIKTOK_SESSIONID", "").strip()
    if tiktok_tts_session:
        tts_settings["tiktok_sessionid"] = tiktok_tts_session
    app_settings = settings.get_app_settings()
    reddit_settings = settings.get_reddit_settings()

    # Preload heavy modules in parallel while we validate settings
    module_loader_thread = threading.Thread(target=_ensure_video_dependencies_loaded, daemon=True)
    module_loader_thread.start()

    if (
        not tts_settings.get("tiktok_sessionid")
        or tts_settings.get("tiktok_sessionid") == ""
    ) and tts_settings.get("voice_choice") == "tiktok":
        safe_print_substep(
            "TikTok voice requires a sessionid! Check our documentation on how to obtain one.",
            "bold red",
        )
        sys.exit()
    
    # Initialize upload workflow if needed
    local_upload_workflow = None
    enable_uploads = args.enable_uploads or args.upload_only
    target_platforms = None
    
    if not args.disable_uploads and (enable_uploads or args.upload_wait or args.upload_history):
        logger.info("Initializing upload workflow...")
        local_upload_workflow = _initialize_upload_workflow(settings)
        
        if args.target_platforms:
            target_platforms = [p.strip().lower() for p in args.target_platforms.split(',')]
            logger.info(f"Target platforms override: {target_platforms}")
    
    # Handle upload-only (headless) mode
    if args.upload_only:
        if not local_upload_workflow:
            print("ERROR: Upload workflow not initialized. Check configuration.")
            sys.exit(1)
        
        print("STATUS: Upload worker mode (no video generation)")
        
        # Start upload workers
        local_upload_workflow.start_upload_workers(args.upload_workers)
        
        try:
            # Wait indefinitely for uploads to complete
            if args.upload_wait:
                logger.info(f"Waiting for uploads with {args.upload_workers} worker(s)...")
                local_upload_workflow.wait_for_completion()
                logger.info("All uploads completed")
        except KeyboardInterrupt:
            print("\nShutdown signal received")
        finally:
            local_upload_workflow.stop_upload_workers()
        
        sys.exit(0)
    
    # Handle upload-history display
    if args.upload_history:
        if not local_upload_workflow:
            print("ERROR: Upload workflow not initialized. Check configuration.")
            sys.exit(1)
        
        history = local_upload_workflow.get_upload_history()
        print("\n=== UPLOAD HISTORY ===\n")
        print(json.dumps(history, indent=2))
        sys.exit(0)

    try:
        times_to_run = args.times_to_run if args.times_to_run is not None else app_settings.get("times_to_run", 0)

        thread_settings = reddit_settings.get("thread", {})
        post_id_override = os.getenv("VIDEOMAKER2_POST_ID_OVERRIDE", "").strip()
        configured_post_ids = post_id_override or thread_settings.get("post_id")
        if configured_post_ids:
            post_ids = configured_post_ids.split("+")
            num_posts = len(post_ids)
            print(f"BATCH_START: {num_posts}", flush=True)
            for index, post_id in enumerate(post_ids):
                index += 1
                if sys.platform == "win32":
                    print(f"On the {index}{'th' if index % 10 not in [1, 2, 3] or index % 100 in [11, 12, 13] else ('st' if index % 10 == 1 else ('nd' if index % 10 == 2 else 'rd'))} post of {num_posts}")
                else:
                    try:
                        print_step(
                            f'on the {index}{("st" if index % 10 == 1 else ("nd" if index % 10 == 2 else ("rd" if index % 10 == 3 else "th")))} post of {num_posts}'
                        )
                    except UnicodeEncodeError:
                        print(f"On the {index}{'th' if index % 10 not in [1, 2, 3] or index % 100 in [11, 12, 13] else ('st' if index % 10 == 1 else ('nd' if index % 10 == 2 else 'rd'))} post of {num_posts}")
                try:
                    main(post_id, upload_workflow=local_upload_workflow, 
                         target_platforms=target_platforms, disable_uploads=args.disable_uploads)
                    print(f"VIDEO_COMPLETE: {index}", flush=True)
                except Exception as e:
                    print_step(f"Error processing post {post_id}: {e}")
                    continue
                Popen("cls" if name == "nt" else "clear", shell=True).wait()
        elif times_to_run and times_to_run > 1:
            run_many(times_to_run, upload_workflow=local_upload_workflow, 
                    target_platforms=target_platforms, disable_uploads=args.disable_uploads,
                    max_parallel=args.max_parallel)
        else:
            print("BATCH_START: 1", flush=True)
            main(upload_workflow=local_upload_workflow, 
                 target_platforms=target_platforms, disable_uploads=args.disable_uploads)
            print("VIDEO_COMPLETE: 1", flush=True)
        
        # If uploads were queued, optionally wait for completion
        if enable_uploads and local_upload_workflow and args.upload_wait:
            logger.info("Waiting for queued uploads to complete...")
            local_upload_workflow.start_upload_workers(args.upload_workers)
            try:
                local_upload_workflow.wait_for_completion()
            finally:
                local_upload_workflow.stop_upload_workers()
    except KeyboardInterrupt:
        print("\nReceived interrupt signal (Ctrl+C).")
        raise KeyboardInterrupt()
    except Exception as err:
        if ResponseException and isinstance(err, ResponseException):
            safe_print_markdown("## Invalid credentials")
            safe_print_markdown("## Please check your credentials in the config.toml file")
            shutdown()
        else:
            redacted_config = _redact_sensitive_data(app_settings, tts_settings, reddit_settings)
            
            try:
                print_step(
                    f"Sorry, something went wrong with this version! Try again, and feel free to report this issue at GitHub or the Discord community.\n"
                    f"Version: {__VERSION__} \n"
                    f"Error: {err} \n"
                    f'Config: {redacted_config}'
                )
            except UnicodeEncodeError:
                print(
                    f"Sorry, something went wrong with this version! Try again, and feel free to report this issue at GitHub or the Discord community.\n"
                    f"Version: {__VERSION__}\n"
                    f"Error: {err}\n"
                    f"Config: {redacted_config}"
                )
            raise err

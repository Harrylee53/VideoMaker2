#!/usr/bin/env python
import argparse
import math
import sys
import os
from os import name
from pathlib import Path
from subprocess import Popen
from typing import NoReturn
import re
import threading

from config.migrate import migrate_config, check_needs_migration

__VERSION__ = "3.3.0"

# Print simple welcome message instead of ASCII art
print("Reddit Video Maker Bot")

# Lazy-loaded pipeline modules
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

_PIPELINE_IMPORT_LOCK = threading.Lock()


def _ensure_video_dependencies_loaded():
    """Lazy load heavy video generation dependencies on demand."""
    global ResponseException, get_subreddit_threads
    global save_text_to_mp3, get_screenshots_of_reddit_posts
    global get_background_config, download_background_video
    global download_background_audio, chop_background, make_final_video, make_final_video_with_platforms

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
        )
        get_background_config = _get_background_config
        download_background_video = _download_background_video
        download_background_audio = _download_background_audio
        chop_background = _chop_background

        print("STATUS: Loading video composer...")
        from video_creation.final_video import make_final_video as _make_final_video, make_final_video_with_platforms as _make_final_video_with_platforms
        make_final_video = _make_final_video
        make_final_video_with_platforms = _make_final_video_with_platforms
        
        print("STATUS: Video pipeline ready")


def main(POST_ID=None) -> None:
    global redditid, reddit_object
    # Ensure modules are loaded (may have been preloaded already)
    _ensure_video_dependencies_loaded()
    print("STATUS: Getting subreddit threads...")
    reddit_object = get_subreddit_threads(POST_ID)
    print("STEP_COMPLETE: GET_THREADS 10")
    redditid = id(reddit_object)
    print("STATUS: Generating TTS...")
    length, number_of_comments = save_text_to_mp3(reddit_object)
    length = math.ceil(length)
    print("STEP_COMPLETE: TTS 30")

    # Get the actual number of screenshots/images created
    # This will be different in story mode due to the "End of Post" frame
    print("STATUS: Downloading screenshots...")
    actual_screenshot_count = get_screenshots_of_reddit_posts(reddit_object, number_of_comments)
    print(f"DEBUG: actual_screenshot_count = {actual_screenshot_count}")
    print("STEP_COMPLETE: SCREENSHOTS 50")

    print("STATUS: Preparing background...")
    bg_config = {
        "video": get_background_config("video"),
        "audio": get_background_config("audio"),
    }
    download_background_video(bg_config["video"])
    download_background_audio(bg_config["audio"])
    chop_background(bg_config, length, reddit_object)
    print("STEP_COMPLETE: BACKGROUND 70")

    # Use the actual screenshot count for final video creation
    # Check if platform rendering is enabled
    upload_settings = None
    platform_configs = []
    
    try:
        from utils import settings
        upload_settings = settings.get_upload_settings()
        
        # Build platform configs for enabled platforms
        for platform, config in upload_settings.items():
            if config.get('enabled', False):
                platform_configs.append({
                    'platform': platform,
                    'output_profile': config.get('output_profile', '')
                })
    except Exception as e:
        print(f"Warning: Could not load upload settings for platform rendering: {e}")
        platform_configs = []
    
    if platform_configs:
        # Use platform-aware rendering
        print(f"STATUS: Creating platform variants for {len(platform_configs)} platforms...")
        make_final_video_with_platforms(actual_screenshot_count, length, reddit_object, bg_config, platform_configs)
    else:
        # Use standard rendering
        make_final_video(actual_screenshot_count, length, reddit_object, bg_config)

def run_many(times) -> None:
    try:
        from utils.subreddit import clear_session_tracking
        clear_session_tracking()
    except ImportError:
        pass

    print(f"BATCH_START: {times}")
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
            main()
        except Exception as e:
            print_step(f"Iteration {x} failed: {e}")
            continue

        print(f"VIDEO_COMPLETE: {x}")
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
    parser.add_argument("--migrate-config", action="store_true", help="Migrate legacy config.toml to modular format")
    parser.add_argument("--no-migration-prompt", action="store_true", help="Skip migration prompt and use existing config")
    args = parser.parse_args()
    
    # Resolve configuration paths
    directory = Path().absolute()
    config_input = args.config if args.config else "config.toml"
    config_path_obj = Path(config_input)
    if not config_path_obj.is_absolute():
        config_path_obj = directory / config_path_obj
    config_dir_obj = config_path_obj.parent / "config" if config_path_obj.suffix == ".toml" else config_path_obj
    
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

    if sys.version_info.major != 3 or sys.version_info.minor not in [10, 11]:
        print(
            "Hey! Congratulations, you've made it so far (which is pretty rare with no Python 3.10). Unfortunately, this program only works on Python 3.10. Please install Python 3.10 and try again."
        )
        sys.exit()

    ffmpeg_install()

    # Use the resolved config path from earlier
    config_path = str(config_path_obj)

    config_loaded = settings.check_toml(
        f"{directory}/utils/.config.template.toml", config_path
    )
    if not config_loaded:
        sys.exit()

    tts_settings = settings.get_tts_settings()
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

    try:
        times_to_run = args.times_to_run if args.times_to_run is not None else app_settings.get("times_to_run", 0)

        thread_settings = reddit_settings.get("thread", {})
        if thread_settings.get("post_id"):
            post_ids = thread_settings.get("post_id").split("+")
            num_posts = len(post_ids)
            print(f"BATCH_START: {num_posts}")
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
                    main(post_id)
                    print(f"VIDEO_COMPLETE: {index}")
                except Exception as e:
                    print_step(f"Error processing post {post_id}: {e}")
                    continue
                Popen("cls" if name == "nt" else "clear", shell=True).wait()
        elif times_to_run and times_to_run > 1:
            run_many(times_to_run)
        else:
            print("BATCH_START: 1")
            main()
            print("VIDEO_COMPLETE: 1")
    except KeyboardInterrupt:
        print("\nReceived interrupt signal (Ctrl+C).")
        shutdown()
    except Exception as err:
        if ResponseException and isinstance(err, ResponseException):
            safe_print_markdown("## Invalid credentials")
            safe_print_markdown("## Please check your credentials in the config.toml file")
            shutdown()
        else:
            # Redact sensitive information for error reporting
            tts_settings_copy = tts_settings.copy()
            tts_settings_copy["tiktok_sessionid"] = "REDACTED"
            tts_settings_copy["elevenlabs_api_key"] = "REDACTED"
            app_settings_copy = app_settings.copy()
            app_settings_copy["tts"] = tts_settings_copy
            
            try:
                print_step(
                    f"Sorry, something went wrong with this version! Try again, and feel free to report this issue at GitHub or the Discord community.\n"
                    f"Version: {__VERSION__} \n"
                    f"Error: {err} \n"
                    f'Config: {app_settings_copy}'
                )
            except UnicodeEncodeError:
                print(
                    f"Sorry, something went wrong with this version! Try again, and feel free to report this issue at GitHub or the Discord community.\n"
                    f"Version: {__VERSION__}\n"
                    f"Error: {err}\n"
                    f"Config: {app_settings_copy}"
                )
            raise err

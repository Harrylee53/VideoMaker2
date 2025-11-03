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

from prawcore import ResponseException
from utils.videos import save_data

from reddit.subreddit import get_subreddit_threads
from utils import settings
from utils.cleanup import cleanup
from utils.console import print_markdown, print_step, print_substep
from utils.ffmpeg_install import ffmpeg_install
from utils.id import id
from utils.version import checkversion
from video_creation.background import (
    chop_background,
    download_background_audio,
    download_background_video,
    get_background_config,
)
from video_creation.final_video import make_final_video
from video_creation.screenshot_downloader import get_screenshots_of_reddit_posts
from video_creation.voices import save_text_to_mp3

__VERSION__ = "3.3.0"

# Print simple welcome message instead of ASCII art
print("Reddit Video Maker Bot")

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

def main(POST_ID=None) -> None:
    global redditid, reddit_object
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
    parser.add_argument("--config", default="config.toml", help="Path to config.toml")
    parser.add_argument("--times-to-run", type=int, help="Number of videos to generate")
    args = parser.parse_args()

    if sys.version_info.major != 3 or sys.version_info.minor not in [10, 11]:
        print(
            "Hey! Congratulations, you've made it so far (which is pretty rare with no Python 3.10). Unfortunately, this program only works on Python 3.10. Please install Python 3.10 and try again."
        )
        sys.exit()

    ffmpeg_install()

    directory = Path().absolute()
    config_path = args.config if args.config else "config.toml"

    config_file_path = Path(config_path)
    if not config_file_path.is_absolute():
        config_file_path = directory / config_path

    config_loaded = settings.check_toml(
        f"{directory}/utils/.config.template.toml", str(config_file_path)
    )
    if not config_loaded:
        sys.exit()

    tts_settings = settings.get_tts_settings()
    app_settings = settings.get_app_settings()
    reddit_settings = settings.get_reddit_settings()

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
    except ResponseException:
        safe_print_markdown("## Invalid credentials")
        safe_print_markdown("## Please check your credentials in the config.toml file")
        shutdown()
    except Exception as err:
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

# video_creation/data/videos.py
import json
import time
import datetime  # Import datetime for timedelta formatting

from praw.models import Submission

from utils import settings
from utils.console import print_step


def check_done(
    redditobj: Submission,
) -> Submission:
    # don't set this to be run anyplace that isn't subreddit.py bc of inspect stack
    """Checks if the chosen post has already been generated

    Args:
        redditobj (Submission): Reddit object gotten from reddit/subreddit.py

    Returns:
        Submission|None: Reddit object in args
    """
    try:
        # Use the standard path relative to the project root or where this function is called
        # Adjust path if necessary based on your project structure
        with open("./video_creation/data/videos.json", "r", encoding="utf-8") as done_vids_raw:
            done_videos = json.load(done_vids_raw)
    except FileNotFoundError:
        print_step("videos.json not found, assuming no videos have been done yet.")
        done_videos = []
    except json.JSONDecodeError:
        print_step("videos.json is corrupted or empty, resetting.")
        done_videos = []

    for video in done_videos:
        if video["id"] == str(redditobj):
            if settings.config["reddit"]["thread"]["post_id"]:
                print_step(
                    "You already have done this video but since it was declared specifically in the config file the program will continue"
                )
                return redditobj
            print_step("Getting new post as the current one has already been done")
            return None
    return redditobj


def save_data(subreddit: str, filename: str, reddit_title: str, reddit_id: str, credit: str, render_duration: float = None):
    """Saves the videos that have already been generated to a JSON file in video_creation/data/videos.json

    Args:
        subreddit (str): The subreddit name.
        filename (str): The finished video title name.
        reddit_title (str): The title of the Reddit post.
        reddit_id (str): The ID of the Reddit post.
        credit (str): Credit for the background.
        render_duration (float, optional): The time taken to render the video in seconds. Defaults to None.
    """
    # --- NEW: Format render duration ---
    formatted_duration = "N/A"
    if render_duration is not None and render_duration > 0:
        try:
            # Convert seconds to a timedelta and then format as HH:MM:SS
            # int() ensures we work with whole seconds for strftime
            td = datetime.timedelta(seconds=int(render_duration))
            # Format the timedelta. This handles durations >= 24h correctly.
            hours, remainder = divmod(td.total_seconds(), 3600)
            minutes, seconds = divmod(remainder, 60)
            formatted_duration = f"{int(hours):02d}:{int(minutes):02d}:{int(seconds):02d}"
        except Exception as e:
            print_step(f"Error formatting render duration: {e}")
            formatted_duration = "Error"
    # --- END NEW ---

    video_data_file = "./video_creation/data/videos.json"
    try:
        # --- Ensure file exists or create empty list ---
        try:
            with open(video_data_file, "r+", encoding="utf-8") as raw_vids:
                try:
                    done_vids = json.load(raw_vids)
                except json.JSONDecodeError:
                    # File is empty or corrupted, start fresh
                    done_vids = []
        except FileNotFoundError:
            # Create file with empty array if it doesn't exist
            with open(video_data_file, "w", encoding="utf-8") as f:
                json.dump([], f)
            done_vids = []

        # Check if video already exists (prevent duplicates if forced run)
        if reddit_id in [video["id"] for video in done_vids]:
            print_step(f"Video ID {reddit_id} already exists in videos.json. Skipping save.")
            return

        # --- NEW: Add render_time to payload ---
        payload = {
            "subreddit": subreddit,
            "id": reddit_id,
            "time": str(int(time.time())), # Keep existing timestamp
            "background_credit": credit,
            "reddit_title": reddit_title,
            "filename": filename,
            "render_time": formatted_duration # Add formatted duration
        }
        # --- END NEW ---
        done_vids.append(payload)

        # Write updated list back to file
        with open(video_data_file, "w", encoding="utf-8") as raw_vids:
            json.dump(done_vids, raw_vids, ensure_ascii=False, indent=4)

        print_step(f"Saved video data for ID {reddit_id} with render time {formatted_duration}")

    except Exception as e:
        print_step(f"Failed to save video data to videos.json: {e}")


# Ensure the data directory exists
import os
os.makedirs(os.path.dirname("./video_creation/data/"), exist_ok=True)

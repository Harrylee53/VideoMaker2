import json
import random
import re
from pathlib import Path
from random import randrange
from typing import Any, Dict, Tuple

import yt_dlp
from moviepy.editor import AudioFileClip, VideoFileClip
from moviepy.video.io.ffmpeg_tools import ffmpeg_extract_subclip

from utils import settings
from utils.console import print_step, print_substep
from utils.video_validator import validate_video_integrity, VideoValidator
from utils.background_cache import get_cache_manager


def load_background_options():
    background_options = {}
    # Load background videos
    with open("./utils/background_videos.json") as json_file:
        background_options["video"] = json.load(json_file)

    # Load background audios
    with open("./utils/background_audios.json") as json_file:
        background_options["audio"] = json.load(json_file)

    # Remove "__comment" from backgrounds
    del background_options["video"]["__comment"]
    del background_options["audio"]["__comment"]

    for name in list(background_options["video"].keys()):
        pos = background_options["video"][name][3]

        if pos != "center":
            background_options["video"][name][3] = lambda t: ("center", pos + t)

    return background_options


def get_start_and_end_times(video_length: int, length_of_clip: int) -> Tuple[int, int]:
    """Generates a random interval of time to be used as the background of the video.

    Args:
        video_length (int): Length of the video
        length_of_clip (int): Length of the video to be used as the background

    Returns:
        tuple[int,int]: Start and end time of the randomized interval
    """
    initialValue = 180
    # Issue #1649 - Ensures that will be a valid interval in the video
    while int(length_of_clip) <= int(video_length + initialValue):
        if initialValue == initialValue // 2:
            raise Exception("Your background is too short for this video length")
        else:
            initialValue //= 2  # Divides the initial value by 2 until reach 0
    random_time = randrange(initialValue, int(length_of_clip) - int(video_length))
    return random_time, random_time + video_length


def get_background_config(mode: str):
    """Fetch the background/s configuration"""
    try:
        choice = str(settings.config["settings"]["background"][f"background_{mode}"]).casefold()
    except AttributeError:
        print_substep("No background selected. Picking random background'")
        choice = None

    # Handle default / not supported background using default option.
    # Default : pick random from supported background.
    if not choice or choice not in background_options[mode]:
        choice = random.choice(list(background_options[mode].keys()))

    return background_options[mode][choice]


def download_background_video(background_config: Tuple[str, str, str, Any]):
    """Downloads the background/s video from YouTube."""
    Path("./assets/backgrounds/video/").mkdir(parents=True, exist_ok=True)
    # note: make sure the file name doesn't include an - in it
    uri, filename, credit, _ = background_config
    if Path(f"assets/backgrounds/video/{credit}-{filename}").is_file():
        return
    print_step(
        "We need to download the backgrounds videos. they are fairly large but it's only done once. 😎"
    )
    print_substep("Downloading the backgrounds video... please be patient 🙏 ")
    print_substep(f"Downloading {filename} from {uri}")
    ydl_opts = {
        "outtmpl": f"./assets/backgrounds/video/{credit}-{filename}",
        "quiet": settings.config["settings"]["theme"] == "debug",
        "format": "bestvideo",
        "continuedl": False,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([uri])

    print_substep("Background video downloaded successfully! 🎉", style="bold green")


def download_background_audio(background_config: Tuple[str, str, str]):
    """Downloads the background/s audio from YouTube."""
    Path("./assets/backgrounds/audio/").mkdir(parents=True, exist_ok=True)
    uri, filename, credit = background_config
    if Path(f"assets/backgrounds/audio/{credit}-{filename}").is_file():
        return
    print_step(
        "We need to download the backgrounds audio. they are fairly large but it's only done once. 😎"
    )
    print_substep("Downloading the backgrounds audio... please be patient 🙏 ")
    print_substep(f"Downloading {filename} from {uri}")
    ydl_opts = {
        "outtmpl": f"./assets/backgrounds/audio/{credit}-{filename}",
        "format": "bestaudio/best",
        "extract_audio": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([uri])

    print_substep("Background audio downloaded successfully! 🎉", style="bold green")


def chop_background(background_config: Dict[str, Tuple], video_length: int, reddit_object: dict):
    """Generates the background audio and footage to be used in the video and writes it to assets/temp/background.mp3 and assets/temp/background.mp4

    Args:
        background_config (Dict[str,Tuple]]) : Current background configuration
        video_length (int): Length of the clip where the background footage is to be taken out of
    """
    id = re.sub(r"[^\w\s-]", "", reddit_object["thread_id"])
    cache_manager = get_cache_manager()
    temp_dir = f"assets/temp/{id}"
    
    # Initialize variables for caching
    audio_source_path = None
    video_source_path = None
    start_time_audio = end_time_audio = None
    start_time_video = end_time_video = None
    
    # Process audio if needed
    if settings.config["settings"]["background"][f"background_audio_volume"] != 0:
        text = "Finding a spot in the backgrounds audio to chop..." + ("" if settings.config["settings"]["tts"]["no_emojis"] else "\u2702\ufe0f")
        print_step(text)
        audio_choice = f"{background_config['audio'][2]}-{background_config['audio'][1]}"
        audio_source_path = f"assets/backgrounds/audio/{audio_choice}"
        background_audio = AudioFileClip(audio_source_path)
        start_time_audio, end_time_audio = get_start_and_end_times(
            video_length, background_audio.duration
        )
        background_audio.close()
    else:
        print_step("Volume was set to 0. Skipping background audio creation . . .")

    # Process video
    print_step("Finding a spot in the backgrounds video to chop...\u2702\ufe0f")
    video_choice = f"{background_config['video'][2]}-{background_config['video'][1]}"
    video_source_path = f"assets/backgrounds/video/{video_choice}"

    # Validate background video file before processing
    if not Path(video_source_path).exists():
        raise FileNotFoundError(f"Background video file not found: {video_source_path}")

    # Validate video integrity before attempting to process
    print_substep("Validating background video integrity...")
    if not validate_video_integrity(video_source_path):
        print_substep(f"Background video {video_choice} appears corrupted.", style="yellow")

        # Try to repair the video
        validator = VideoValidator()
        print_substep("Attempting to repair the corrupted video...")
        repair_result = validator.repair_video_file(video_source_path, backup=True)

        if repair_result["success"]:
            print_substep(f"Video repaired successfully using {repair_result['method_used']}!", style="bold green")
        else:
            print_substep(f"Video repair failed: {repair_result['error']}", style="red")
            raise RuntimeError(f"Background video {video_choice} is corrupted and could not be repaired")

        # Validate again after repair
        if not validate_video_integrity(video_source_path):
            raise RuntimeError(f"Background video {video_choice} remains corrupted after repair attempt")

    # Get video timing
    try:
        print_substep(f"Loading background video: {video_choice}")
        background_video = VideoFileClip(video_source_path)

        # Validate video duration
        if not hasattr(background_video, 'duration') or background_video.duration <= 0:
            raise ValueError(f"Invalid video duration for {video_choice}")

        start_time_video, end_time_video = get_start_and_end_times(
            video_length, background_video.duration
        )
        background_video.close()
    except Exception as e:
        print_substep(f"Error getting video timing: {str(e)}", style="red")
        raise RuntimeError(f"Failed to process background video {video_choice}: {str(e)}") from e

    # Check cache for existing segments
    cache_hit = False
    if cache_manager.enabled:
        # We can only use cache if we have both audio and video segments
        if (start_time_audio is not None and start_time_video is not None and
            abs((end_time_audio - start_time_audio) - (end_time_video - start_time_video)) < 0.1):
            
            cached_files = cache_manager.get_cached_segment(video_source_path, start_time_video, end_time_video)
            if cached_files:
                cached_audio_path, cached_video_path = cached_files
                try:
                    # Copy cached files to temp directory
                    target_audio_path, target_video_path = cache_manager.copy_cached_files(
                        cached_audio_path, cached_video_path, temp_dir
                    )
                    print_substep(f"Used cached background files for {id}", style="bold green")
                    cache_hit = True
                except Exception as e:
                    print_substep(f"Failed to copy cached files: {e}", style="yellow")
                    cache_hit = False

    # Generate new files if cache miss or cache disabled
    if not cache_hit:
        # Ensure temp directory exists
        Path(temp_dir).mkdir(parents=True, exist_ok=True)
        
        # Generate audio if needed
        if start_time_audio is not None:
            print_substep("Processing background audio...")
            background_audio = AudioFileClip(audio_source_path)
            audio_segment = background_audio.subclip(start_time_audio, end_time_audio)
            audio_segment.write_audiofile(f"{temp_dir}/background.mp3")
            background_audio.close()
            audio_segment.close()

        # Generate video
        try:
            print_substep(f"Extracting video from {start_time_video:.2f}s to {end_time_video:.2f}s")

            # Try FFmpeg extraction first with improved error handling
            extraction_attempts = 0
            max_attempts = 3
            video_generated = False

            while extraction_attempts < max_attempts:
                try:
                    # Add additional FFmpeg parameters to handle DTS issues
                    ffmpeg_extract_subclip(
                        video_source_path,
                        start_time_video,
                        end_time_video,
                        targetname=f"{temp_dir}/background.mp4"
                    )
                    print_substep("Background video chopped successfully via FFmpeg!", style="bold green")
                    video_generated = True
                    break

                except (OSError, IOError, ValueError) as e:
                    extraction_attempts += 1
                    error_msg = str(e).lower()

                    # Check for specific error types
                    if "dts" in error_msg:
                        print_substep(f"FFmpeg DTS error (attempt {extraction_attempts}/{max_attempts}). "
                                    "This is common with some video formats.")
                    elif "corrupt" in error_msg:
                        print_substep(f"Corrupt video data detected (attempt {extraction_attempts}/{max_attempts}).")
                    else:
                        print_substep(f"FFmpeg extraction failed (attempt {extraction_attempts}/{max_attempts}): {str(e)}")

                    # Try moviepy fallback on last attempt or if FFmpeg keeps failing
                    if extraction_attempts >= max_attempts:
                        print_substep("All FFmpeg attempts failed. Falling back to MoviePy...")
                        break

                    # Wait briefly before retry
                    import time
                    time.sleep(1)

            # Fallback to MoviePy with its own error handling
            if not video_generated:
                try:
                    print_substep("Using MoviePy as fallback...")
                    with VideoFileClip(video_source_path) as video:
                        new_clip = video.subclip(start_time_video, end_time_video)

                        # Validate the subclip before writing
                        if hasattr(new_clip, 'duration') and new_clip.duration > 0:
                            new_clip.write_videofile(f"{temp_dir}/background.mp4")
                            print_substep("Background video chopped successfully via MoviePy!", style="bold green")
                            video_generated = True
                        else:
                            raise ValueError("Generated subclip has invalid duration")

                except Exception as fallback_error:
                    print_substep(f"MoviePy fallback also failed: {str(fallback_error)}", style="red")
                    raise RuntimeError(f"Failed to extract background video clip after all attempts. "
                                     f"Video: {video_choice}, Error: {str(fallback_error)}") from fallback_error

            # Cache the generated files if cache is enabled and both audio/video were generated
            if cache_manager.enabled and video_generated:
                try:
                    audio_path = f"{temp_dir}/background.mp3" if start_time_audio is not None else None
                    video_path = f"{temp_dir}/background.mp4"
                    
                    if audio_path and Path(audio_path).exists() and Path(video_path).exists():
                        cache_manager.cache_segment(
                            video_source_path, start_time_video, end_time_video,
                            audio_path, video_path
                        )
                except Exception as e:
                    print_substep(f"Failed to cache generated files: {e}", style="yellow")

        except Exception as e:
            print_substep(f"Error processing background video: {str(e)}", style="red")
            raise RuntimeError(f"Failed to process background video {video_choice}: {str(e)}") from e

    return background_config["video"][2]


# Create a tuple for downloads background (background_audio_options, background_video_options)
background_options = load_background_options()

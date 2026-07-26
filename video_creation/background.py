import json
import random
import re
from pathlib import Path
from random import randrange
from typing import Any, Dict, List, Tuple, Union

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

import yt_dlp
from moviepy.editor import AudioFileClip, VideoFileClip
from moviepy.video.io.ffmpeg_tools import ffmpeg_extract_subclip

from utils import settings
from utils.console import print_step, print_substep
from utils.video_validator import validate_video_integrity, VideoValidator
from utils.background_downloader import (
    download_background_asset,
    InvalidURLError,
    UnsupportedMimeTypeError,
    DownloadFailedError,
    BackgroundDownloadError,
)

# Alias for backward compatibility
BackgroundVideoDownloadError = BackgroundDownloadError


def _validate_video_file(filepath: str) -> bool:
    """
    Validate a video file can be read properly.
    
    Args:
        filepath: Path to the video file
        
    Returns:
        True if valid, False otherwise
    """
    import subprocess
    import json
    
    try:
        # Use ffprobe to get detailed info
        cmd = [
            'ffprobe', '-v', 'error',
            '-show_format', '-show_streams',
            '-print_format', 'json',
            filepath
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        
        if result.returncode != 0:
            print_substep(f"Video validation failed: {result.stderr}", style="yellow")
            return False
        
        info = json.loads(result.stdout)
        
        # Find video stream
        video_stream = None
        for stream in info.get('streams', []):
            if stream.get('codec_type') == 'video':
                video_stream = stream
                break
        
        if not video_stream:
            print_substep("Video validation failed: No video stream found", style="yellow")
            return False
        
        duration = float(info.get('format', {}).get('duration', 0))
        if duration <= 0:
            print_substep("Video validation failed: Invalid duration", style="yellow")
            return False
        
        print_substep(f"Video validated: {video_stream.get('codec_name')} {duration}s", style="green")
        return True
        
    except subprocess.TimeoutExpired:
        print_substep("Video validation failed: ffprobe timeout", style="yellow")
        return False
    except Exception as e:
        print_substep(f"Video validation failed: {str(e)}", style="yellow")
        return False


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
        # Ensure the video entry has the required properties (url, filename, credit, position)
        video_entry = background_options["video"][name]
        
        # Handle missing position value - default to "center"
        if "position" not in video_entry:
            video_entry["position"] = "center"
        
        pos = video_entry["position"]

        if pos != "center":
            # Capture pos by value using default parameter to avoid late-binding bug
            video_entry["position"] = lambda t, pos=pos: ("center", pos)

    return background_options


_pool_bags = {"video": [], "audio": []}
_pool_signatures = {"video": (), "audio": ()}


def _choose_from_pool(mode: str, choices: List[str]) -> str:
    """Choose without replacement, reshuffling after every pool cycle."""
    signature = tuple(sorted(choices))
    if _pool_signatures[mode] != signature or not _pool_bags[mode]:
        bag = list(choices)
        random.shuffle(bag)
        _pool_bags[mode] = bag
        _pool_signatures[mode] = signature
    return _pool_bags[mode].pop()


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
        bg_config = settings.get_background_settings()
        selection_mode = str(bg_config.get(f"background_{mode}_mode", "single")).casefold()
        configured_pool = bg_config.get(f"background_{mode}_pool", [])
        valid_pool = [
            str(item).casefold()
            for item in configured_pool
            if str(item).casefold() in background_options[mode]
        ] if isinstance(configured_pool, list) else []
        if selection_mode == "random_pool":
            choices = valid_pool or list(background_options[mode].keys())
            choice = _choose_from_pool(mode, choices)
        else:
            choice = str(bg_config.get(f"background_{mode}", "")).casefold()
    except AttributeError:
        print_substep("No background selected. Picking random background'")
        choice = None

    # Handle default / not supported background using default option.
    # Default : pick random from supported background.
    if not choice or choice not in background_options[mode]:
        choice = random.choice(list(background_options[mode].keys()))

    return background_options[mode][choice]


def download_background_video(background_config: Union[Dict[str, Any], Tuple[str, str, str, Any]]):
    """Downloads the background/s video from YouTube."""
    Path("./assets/backgrounds/video/").mkdir(parents=True, exist_ok=True)
    # note: make sure the file name doesn't include an - in it
    # Support both object and tuple formats for backward compatibility
    if isinstance(background_config, dict):
        uri = background_config.get("url")
        filename = background_config.get("filename")
        credit = background_config.get("credit")
    else:
        uri, filename, credit, _ = background_config
    
    if Path(f"assets/backgrounds/video/{credit}-{filename}").is_file():
        return
    print_step(
        "We need to download the backgrounds videos. they are fairly large but it's only done once. 😎"
    )
    print_substep("Downloading the backgrounds video... please be patient 🙏 ")
    print_substep(f"Downloading {filename} from {uri}")
    app_settings = settings.get_app_settings()
    skip_ssl = app_settings.get("skip_ssl_verify", False)
    
    # Import certifi for SSL certificate verification
    try:
        import certifi
        ca_cert = certifi.where()
    except ImportError:
        ca_cert = None
    
    ydl_opts = {
        "outtmpl": f"./assets/backgrounds/video/{credit}-{filename}",
        "quiet": app_settings.get("theme") == "debug",
        # Robust format selection with fallbacks:
        # 1. Try best video + best audio (separate streams, merged)
        # 2. Fall back to best combined format if separate streams not available
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best[ext=mp4]/best",
        "continuedl": False,
        "no_warnings": True,
        # Use certifi for SSL certificate verification
        **({} if ca_cert is None else {"ca_certificate": ca_cert}),
    }
    
    # WARNING: Disabling SSL verification is insecure and should only be used
    # in development/testing environments or when corporate proxies require it.
    # This exposes the connection to man-in-the-middle attacks.
    if skip_ssl:
        ydl_opts["nocheckcertificate"] = True

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([uri])
        print_substep("Background video downloaded successfully! 🎉", style="bold green")
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        # Check for 404 by inspecting exception object before falling back to message text
        http_status = None
        if hasattr(e, 'response') and hasattr(e.response, 'status'):
            http_status = e.response.status
        elif hasattr(e, 'status_code'):
            http_status = e.status_code
        
        # Check for specific error types
        if http_status == 404 or "404" in error_msg or "Not Found" in error_msg:
            raise BackgroundDownloadError(
                f"Background video not found (404): The video at '{uri}' does not exist or has been removed."
            )
        else:
            raise BackgroundDownloadError(
                f"Failed to download background video from '{uri}': {error_msg}"
            )
    except yt_dlp.utils.ExtractorError as e:
        raise BackgroundDownloadError(
            f"Failed to extract video info from '{uri}': {str(e)}"
        )
    except Exception as e:
        raise BackgroundDownloadError(
            f"Unexpected error downloading background video from '{uri}': {str(e)}"
        )


def download_background_asset_from_url(url: str, library_path: str = None, force_overwrite: bool = False):
    """
    Download background asset from arbitrary URL using the new background downloader.
    
    This function provides an alternative to download_background_video for arbitrary HTTPS URLs,
    while maintaining backward compatibility with existing YouTube-based backgrounds.
    
    Args:
        url: URL to download from
        library_path: Optional library path (defaults to assets/backgrounds/library/raw/)
        force_overwrite: Whether to overwrite existing files
        
    Returns:
        Path to the downloaded file
        
    Raises:
        BackgroundDownloadError: If download fails
    """
    # Lazy import to avoid circular import issues
    try:
        from utils.console import print_step, print_substep
    except ImportError:
        def print_step(msg, style=None):
            print(f"\n{msg}")
        def print_substep(msg, style=None):
            print(f"  {msg}")
            
    try:
        # Import the downloader function directly to avoid circular imports
        from utils.background_downloader import download_background_asset
        
        print_step(f"Downloading background asset from URL: {url}")
        
        # Use the new background downloader
        final_path, content_type = download_background_asset(
            url=url,
            library_path=library_path,
            force_overwrite=force_overwrite
        )
        
        print_substep(f"Background asset downloaded successfully: {final_path.name}", style="bold green")
        return final_path
        
    except BackgroundDownloadError as e:
        print_substep(f"Background download failed: {str(e)}", style="red")
        raise
    except Exception as e:
        print_substep(f"Unexpected error during background download: {str(e)}", style="red")
        raise BackgroundDownloadError(f"Unexpected error: {str(e)}") from e


def download_background_audio(background_config: Union[Dict[str, Any], Tuple[str, str, str, Any]]):
    """Downloads the background/s audio from YouTube."""
    Path("./assets/backgrounds/audio/").mkdir(parents=True, exist_ok=True)
    # Support both object and tuple formats for backward compatibility
    if isinstance(background_config, dict):
        uri = background_config.get("url")
        filename = background_config.get("filename")
        credit = background_config.get("credit")
    else:
        uri, filename, credit = background_config[0], background_config[1], background_config[2]
    if Path(f"assets/backgrounds/audio/{credit}-{filename}").is_file():
        return
    print_step(
        "We need to download the backgrounds audio. they are fairly large but it's only done once. 😎"
    )
    print_substep("Downloading the backgrounds audio... please be patient 🙏 ")
    print_substep(f"Downloading {filename} from {uri}")
    app_settings = settings.get_app_settings()
    skip_ssl = app_settings.get("skip_ssl_verify", False)
    
    # Import certifi for SSL certificate verification
    try:
        import certifi
        ca_cert = certifi.where()
    except ImportError:
        ca_cert = None
    
    ydl_opts = {
        "outtmpl": f"./assets/backgrounds/audio/{credit}-{filename}",
        "format": "bestaudio/best",
        "extract_audio": True,
    }
    
    # Use certifi for SSL certificate verification when not skipping SSL
    if not skip_ssl and ca_cert:
        ydl_opts["ca_certificate"] = ca_cert
    
    # WARNING: Disabling SSL verification is insecure and should only be used
    # in development/testing environments or when corporate proxies require it.
    # This exposes the connection to man-in-the-middle attacks.
    if skip_ssl:
        ydl_opts["nocheckcertificate"] = True

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([uri])
        print_substep("Background audio downloaded successfully! 🎉", style="bold green")
    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        # Check for specific error types
        if "404" in error_msg or "Not Found" in error_msg:
            raise BackgroundDownloadError(
                f"Background audio not found (404): The audio at '{uri}' does not exist or has been removed."
            )
        else:
            raise BackgroundDownloadError(
                f"Failed to download background audio from '{uri}': {error_msg}"
            )
    except yt_dlp.utils.ExtractorError as e:
        raise BackgroundDownloadError(
            f"Failed to extract audio info from '{uri}': {str(e)}"
        )
    except Exception as e:
        raise BackgroundDownloadError(
            f"Unexpected error downloading background audio from '{uri}': {str(e)}"
        )


def chop_background(background_config: Dict[str, Tuple], video_length: int, reddit_object: dict):
    """Generates the background audio and footage to be used in the video and writes it to assets/temp/background.mp3 and assets/temp/background.mp4

    Args:
        background_config (Dict[str,Tuple]]) : Current background configuration
        video_length (int): Length of the clip where the background footage is to be taken out of
    """
    id = re.sub(r"[^\w\s-]", "", reddit_object["thread_id"])

    bg_config = settings.get_background_settings()
    tts_config = settings.get_tts_settings()
    
    if bg_config.get("background_audio_volume", 0) == 0:
        print_step("Volume was set to 0. Skipping background audio creation . . .")
    else:
        text = "Finding a spot in the backgrounds audio to chop..." + ("" if tts_config.get("no_emojis", False) else "\u2702\ufe0f")
        print_step(text)
        # Support both dict and tuple formats for audio config
        audio_config = background_config['audio']
        if isinstance(audio_config, dict):
            audio_credit = audio_config.get('credit', '')
            audio_filename = audio_config.get('filename', '')
        else:
            # Tuple/list format: [url, filename, credit]
            audio_credit = audio_config[2]
            audio_filename = audio_config[1]
        audio_choice = f"{audio_credit}-{audio_filename}"
        background_audio = AudioFileClip(f"assets/backgrounds/audio/{audio_choice}")
        start_time_audio, end_time_audio = get_start_and_end_times(
            video_length, background_audio.duration
        )
        background_audio = background_audio.subclip(start_time_audio, end_time_audio)
        # Write audio with proper encoding to avoid DTS errors
        background_audio.write_audiofile(
            f"assets/temp/{id}/background.mp3",
            codec="libmp3lame",
            bitrate="192k",
            verbose=False,
            logger=None
        )

    print_step("Finding a spot in the backgrounds video to chop...\u2702\ufe0f")
    # Support both dict and tuple formats for video config
    video_config = background_config['video']
    if isinstance(video_config, dict):
        video_credit = video_config.get('credit', '')
        video_filename = video_config.get('filename', '')
    else:
        # Tuple format: (url, filename, credit, position)
        video_credit = video_config[2]
        video_filename = video_config[1]
    video_choice = f"{video_credit}-{video_filename}"
    video_path = f"assets/backgrounds/video/{video_choice}"

    # Validate background video file before processing
    if not Path(video_path).exists():
        raise FileNotFoundError(f"Background video file not found: {video_path}")

    # Validate video integrity before attempting to process
    print_substep("Validating background video integrity...")
    if not validate_video_integrity(video_path):
        print_substep(f"Background video {video_choice} appears corrupted.", style="yellow")

        # Try to repair the video
        validator = VideoValidator()
        print_substep("Attempting to repair the corrupted video...")
        repair_result = validator.repair_video_file(video_path, backup=True)

        if repair_result["success"]:
            print_substep(f"Video repaired successfully using {repair_result['method_used']}!", style="bold green")
        else:
            print_substep(f"Video repair failed: {repair_result['error']}", style="red")
            raise RuntimeError(f"Background video {video_choice} is corrupted and could not be repaired")

        # Validate again after repair
        if not validate_video_integrity(video_path):
            raise RuntimeError(f"Background video {video_choice} remains corrupted after repair attempt")

    try:
        print_substep(f"Loading background video: {video_choice}")
        background_video = VideoFileClip(video_path)

        # Validate video duration
        if not hasattr(background_video, 'duration') or background_video.duration <= 0:
            raise ValueError(f"Invalid video duration for {video_choice}")

        start_time_video, end_time_video = get_start_and_end_times(
            video_length, background_video.duration
        )

        print_substep(f"Extracting video from {start_time_video:.2f}s to {end_time_video:.2f}s")

        # Try FFmpeg extraction first with improved error handling
        extraction_attempts = 0
        max_attempts = 3

        while extraction_attempts < max_attempts:
            try:
                # Add additional FFmpeg parameters to handle DTS issues
                ffmpeg_extract_subclip(
                    video_path,
                    start_time_video,
                    end_time_video,
                    targetname=f"assets/temp/{id}/background.mp4"
                )
                print_substep("Background video chopped successfully via FFmpeg!", style="bold green")
                background_video.close()
                return video_credit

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
        try:
            print_substep("Using MoviePy as fallback...")
            with VideoFileClip(video_path) as video:
                new_clip = video.subclip(start_time_video, end_time_video)

                # Validate the subclip before writing
                if hasattr(new_clip, 'duration') and new_clip.duration > 0:
                    new_clip.write_videofile(f"assets/temp/{id}/background.mp4")
                    print_substep("Background video chopped successfully via MoviePy!", style="bold green")
                    
                    # Validate the output file to ensure it's not corrupted
                    output_path = f"assets/temp/{id}/background.mp4"
                    if not _validate_video_file(output_path):
                        raise RuntimeError(f"Background video file validation failed: {output_path}")
                else:
                    raise ValueError("Generated subclip has invalid duration")

        except Exception as fallback_error:
            print_substep(f"MoviePy fallback also failed: {str(fallback_error)}", style="red")
            raise RuntimeError(f"Failed to extract background video clip after all attempts. "
                             f"Video: {video_choice}, Error: {str(fallback_error)}") from fallback_error

    except Exception as e:
        print_substep(f"Error processing background video: {str(e)}", style="red")
        raise RuntimeError(f"Failed to process background video {video_choice}: {str(e)}") from e
    finally:
        # Ensure video clip is properly closed
        try:
            background_video.close()
        except Exception:
            pass

    return video_credit


# Create a tuple for downloads background (background_audio_options, background_video_options)
background_options = load_background_options()

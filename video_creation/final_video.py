import multiprocessing
import os
import re
import subprocess
import tempfile
import textwrap
import threading
import time
from functools import lru_cache
from os.path import exists  # Needs to be imported specifically
from pathlib import Path
from typing import Dict, Final, Tuple, Optional, List

import ffmpeg
from PIL import Image, ImageDraw, ImageFont

from utils import settings
from utils.cleanup import cleanup
from utils.console import console, thread_safe_track as track, print_step, print_substep
from utils.fonts import getheight
from utils.thumbnail import create_thumbnail
from utils.videos import save_data
from .platform_profiles import get_master_profile
from .platform_renderer import render_platform_videos


DEFAULT_VIDEO_BITRATE: Final[str] = "8M"

ENCODING_PROFILES: Final[Dict[str, Dict[str, str]]] = {
    "fast": {"bitrate": "4M", "x264_preset": "veryfast", "nvenc_preset": "p2", "amf_quality": "speed"},
    "balanced": {"bitrate": "6M", "x264_preset": "fast", "nvenc_preset": "p4", "amf_quality": "balanced"},
    "quality": {"bitrate": DEFAULT_VIDEO_BITRATE, "x264_preset": "medium", "nvenc_preset": "p5", "amf_quality": "quality"},
}


def get_ffmpeg_threads() -> int:
    """Return the per-render CPU budget supplied by the generation manager."""
    cpu_count = max(1, multiprocessing.cpu_count())
    try:
        requested = int(os.getenv("VIDEOMAKER2_FFMPEG_THREADS", str(cpu_count)))
    except (TypeError, ValueError):
        requested = cpu_count
    return max(1, min(cpu_count, requested))


def _wait_for_file_ready(filepath: str, max_wait: int = 30) -> bool:
    """
    Wait for a file to be fully written and readable.
    This helps prevent "moov atom not found" errors when the file
    isn't fully flushed to disk before being read.
    
    Args:
        filepath: Path to the file to wait for
        max_wait: Maximum seconds to wait
        
    Returns:
        True if file is ready, False if timeout
    """
    start_time = time.time()
    last_size = -1
    
    while time.time() - start_time < max_wait:
        if not os.path.exists(filepath):
            time.sleep(0.1)
            continue
        
        try:
            # Check file size is stable (not growing)
            current_size = os.path.getsize(filepath)
            
            if current_size == last_size and current_size > 0:
                # File size stable, try to open for read
                with open(filepath, 'rb') as f:
                    f.seek(0, 2)  # Seek to end
                    
                # Also check we can probe it
                probe = ffmpeg.probe(filepath)
                if 'format' in probe:
                    return True
            
            last_size = current_size
            time.sleep(0.2)
        except (IOError, OSError, Exception):
            # File not ready yet
            time.sleep(0.2)
            continue
    
    return False


def get_background_credit(background_config: dict) -> str:
    """Extract the credit from a background video config.
    
    Supports both dict format (with 'credit' key) and tuple format (index 2).
    """
    video_config = background_config.get('video', {})
    if isinstance(video_config, dict):
        return video_config.get('credit', '')
    else:
        # Tuple format: (url, filename, credit, position)
        return video_config[2] if len(video_config) > 2 else ''


class ProgressFfmpeg(threading.Thread):
    def __init__(self, vid_duration_seconds, progress_update_callback):
        threading.Thread.__init__(self, name="ProgressFfmpeg")
        self.stop_event = threading.Event()
        self.output_file = tempfile.NamedTemporaryFile(mode="w+", delete=False)
        self.vid_duration_seconds = vid_duration_seconds
        self.progress_update_callback = progress_update_callback

    def run(self):
        while not self.stop_event.is_set():
            latest_progress = self.get_latest_ms_progress()
            if latest_progress is not None:
                completed_percent = latest_progress / self.vid_duration_seconds
                self.progress_update_callback(completed_percent)
            time.sleep(1)

    def get_latest_ms_progress(self):
        lines = self.output_file.readlines()

        if lines:
            for line in lines:
                if "out_time_ms" in line:
                    out_time_ms_str = line.split("=")[1].strip()
                    if out_time_ms_str.isnumeric():
                        return float(out_time_ms_str) / 1000000.0
                    else:
                        # Handle the case when "N/A" is encountered
                        return None
        return None

    def stop(self):
        self.stop_event.set()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args, **kwargs):
        self.stop()


def name_normalize(name: str) -> str:
    name = re.sub(r'[?\\"%*:|<>]', "", name)
    name = re.sub(r"( [w,W]\s?\/\s?[o,O,0])", r" without", name)
    name = re.sub(r"( [w,W]\s?\/)", r" with", name)
    name = re.sub(r"(\d+)\s?\/\s?(\d+)", r"\1 of \2", name)
    name = re.sub(r"(\w+)\s?\/\s?(\w+)", r"\1 or \2", name)
    name = re.sub(r"\/", r"", name)

    reddit_settings = settings.get_reddit_settings()
    raw_lang = reddit_settings.get("thread", {}).get("post_lang", "en")

    # Language mapping for filename translation - maps to translator library language names
    lang_map = {
        "English": "en",
        "English (United States)": "en",
        "English (United Kingdom)": "en",
        "Spanish": "es",
        "French": "fr",
        "French (Canada)": "fr",
        "German": "de",
        "Italian": "it",
        "Portuguese": "pt",
        "Portuguese (Portugal)": "pt",
        "Russian": "ru",
        "Japanese": "ja",
        "Korean": "ko",
        "Chinese (Simplified)": "zh-CN",
        "Chinese (Traditional)": "zh-TW",
        "Arabic": "ar",
        "Dutch": "nl",
        "Polish": "pl",
        "Turkish": "tr",
        "Swedish": "sv",
        "Danish": "da",
        "Norwegian": "no",
        "Finnish": "fi",
        "Greek": "el",
        "Czech": "cs",
        "Hungarian": "hu",
        "Romanian": "ro",
        "Bulgarian": "bg",
        "Croatian": "hr",
        "Slovak": "sk",
        "Slovenian": "sl",
        "Estonian": "et",
        "Latvian": "lv",
        "Lithuanian": "lt",
        "Maltese": "mt",
        "Irish": "ga",
        "Welsh": "cy",
        "Basque": "eu",
        "Catalan": "ca",
        "Galician": "gl",
        "Icelandic": "is",
    }

    # Map to appropriate language name for translation service
    lang = lang_map.get(raw_lang, raw_lang)
    # If still not a valid language, default to English
    if lang not in lang_map.values() and lang not in ["en", "auto", "zh-CN"]:
        lang = "en"

    if lang:
        print_substep(f"Translating filename to {lang}...")
        import translators
        translated_name = translators.translate_text(name, translator="google", to_language=lang)
        return translated_name
    else:
        return name

@lru_cache(maxsize=1)
def _available_video_encoders() -> Tuple[str, ...]:
    """Detect encoders once per generation process instead of before every render step."""
    available_encoders = []
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if "h264_nvenc" in result.stdout:
            available_encoders.append("nvidia")
        if "h264_amf" in result.stdout:
            available_encoders.append("amd")
        available_encoders.append("cpu")
    except Exception:
        # If we can't check, assume CPU is available
        available_encoders = ["cpu"]

    return tuple(available_encoders)


@lru_cache(maxsize=4)
def _encoder_is_usable(encoder: str) -> bool:
    """Run a tiny in-memory encode so compiled-but-unavailable GPU drivers are rejected."""
    if encoder == "libx264":
        return True
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=size=64x64:rate=1",
                "-frames:v",
                "1",
                "-c:v",
                encoder,
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            timeout=12,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


# Helper function to get the video encoder based on settings
def get_video_encoder():
    encoder_setting = os.getenv("VIDEOMAKER2_GPU_ENCODER", "").strip().lower() or settings.config.get("settings", {}).get("gpu", {}).get("encoder", "auto")
    available_encoders = _available_video_encoders()

    if (
        encoder_setting in {"auto", "nvidia"}
        and "nvidia" in available_encoders
        and _encoder_is_usable("h264_nvenc")
    ):
        return "h264_nvenc"
    elif (
        encoder_setting in {"auto", "amd"}
        and "amd" in available_encoders
        and _encoder_is_usable("h264_amf")
    ):
        return "h264_amf"
    else:
        # Default to CPU/libx264 if GPU encoder not available or setting is invalid
        print(f"[INFO] Using CPU encoder (libx264). Available encoders: {available_encoders}")
        return "libx264"


def get_encoding_options(encoder: str) -> Tuple[str, Dict[str, str]]:
    """Return the selected profile name and encoder-specific FFmpeg options."""
    profile_name = os.getenv("VIDEOMAKER2_ENCODING_PROFILE", "balanced").strip().lower()
    if profile_name not in ENCODING_PROFILES:
        profile_name = "balanced"
    profile = ENCODING_PROFILES[profile_name]
    options = {"b:v": profile["bitrate"]}
    if encoder == "h264_nvenc":
        options["preset"] = profile["nvenc_preset"]
    elif encoder == "h264_amf":
        options["quality"] = profile["amf_quality"]
    else:
        options["preset"] = profile["x264_preset"]
    return profile_name, options


def prepared_background_stream(reddit_id: str, width: int, height: int):
    """Scale/pad the chopped background inside the final encode.

    The old path rendered ``background_noaudio.mp4`` first and then encoded it
    again with overlays. Keeping the transform in one FFmpeg graph removes an
    entire full-length encode and its validation/probe cycle.
    """
    input_path = f"assets/temp/{reddit_id}/background.mp4"
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Background video file not found: {input_path}")

    probe = ffmpeg.probe(input_path)
    video_info = next(
        (stream for stream in probe.get("streams", []) if stream.get("codec_type") == "video"),
        None,
    )
    if not video_info:
        raise RuntimeError(f"No video stream found in background: {input_path}")

    input_width = int(video_info["width"])
    input_height = int(video_info["height"])
    source = ffmpeg.input(input_path)["v"]
    if input_width == width and input_height == height:
        print("[PERF] Background already matches output; using single-pass input")
        return source

    input_aspect = input_width / input_height
    target_aspect = width / height
    scale_width, scale_height = (width, -1) if input_aspect > target_aspect else (-1, height)
    print(
        f"[PERF] Background {input_width}x{input_height} will be scaled and padded "
        f"to {width}x{height} during the final encode"
    )
    return (
        source
        .filter("scale", scale_width, scale_height)
        .filter("pad", width, height, "(ow-iw)/2", "(oh-ih)/2")
    )


def prepare_background(reddit_id: str, W: int, H: int) -> str:
    """Prepare background video by cropping and removing audio"""
    output_path = f"assets/temp/{reddit_id}/background_noaudio.mp4"
    input_path = f"assets/temp/{reddit_id}/background.mp4"

    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Background video file not found: {input_path}")

    max_retries = 3
    retry_delay = 1

    for attempt in range(max_retries):
        try:
            # Check input video dimensions and codec first
            import sys
            probe = ffmpeg.probe(input_path)
            video_info = probe['streams'][0]
            input_width = int(video_info['width'])
            input_height = int(video_info['height'])
            input_codec = video_info.get('codec_name', 'unknown')
            sys.stderr.write(f"[DEBUG] Input video: {input_width}x{input_height}, codec={input_codec}\n")
            sys.stderr.write(f"[DEBUG] Target dimensions: {W}x{H}\n")
            
            # Build the ffmpeg command
            # Use copy mode when possible to avoid AV1 decoding issues
            if input_width == W and input_height == H:
                sys.stderr.write(f"[DEBUG] Dimensions match - using copy mode (avoids AV1 decode issues)\n")
                output = (
                    ffmpeg.input(input_path)
                    .output(
                        output_path,
                        an=None,
                        **{'c:v': 'copy'},
                    )
                    .overwrite_output()
                )
            else:
                sys.stderr.write(f"[DEBUG] Dimensions don't match - using scale+pad filter\n")
                # Determine scaling direction based on aspect ratios
                input_aspect = input_width / input_height
                target_aspect = W / H
                
                if input_aspect > target_aspect:
                    # Input is wider - scale to target width, then pad height
                    scale_w = W
                    scale_h = -1
                else:
                    # Input is taller - scale to target height, then pad width
                    scale_w = -1
                    scale_h = H
                
                sys.stderr.write(f"[DEBUG] Input aspect: {input_aspect:.3f}, Target aspect: {target_aspect:.3f}, Scale: {scale_w}x{scale_h}\n")
                
                # Scale to fit within target, then pad to exact dimensions
                output = (
                    ffmpeg.input(input_path)
                    .filter('scale', scale_w, scale_h)
                    .filter('pad', W, H, '(ow-iw)/2', '(oh-ih)/2')
                    .output(
                        output_path,
                        an=None,
                        **{
                            'c:v': get_video_encoder(),
                            'b:v': DEFAULT_VIDEO_BITRATE,
                            'b:a': '192k',
                            'threads': get_ffmpeg_threads(),
                        },
                    )
                    .overwrite_output()
                )
                
            # Print the command for debugging
            try:
                cmd = output.compile()
                sys.stderr.write(f"[DEBUG] prepare_background FFmpeg command: {cmd}\n")
            except Exception as ce:
                sys.stderr.write(f"[DEBUG] Could not compile command: {ce}\n")
            
            output.run(quiet=True)
            
            # Validate output file is fully written and readable
            # This prevents "moov atom not found" errors when file isn't fully flushed
            sys.stderr.write(f"[DEBUG] Validating output file: {output_path}\n")
            
            # Wait for file to be fully flushed to disk
            if not _wait_for_file_ready(output_path, max_wait=30):
                raise RuntimeError(f"Output file not ready after 30 seconds: {output_path}")
            
            # Verify file can be probed (valid MP4 with moov atom)
            try:
                probe = ffmpeg.probe(output_path)
                duration = float(probe['format']['duration'])
                sys.stderr.write(f"[DEBUG] Output file validated: duration={duration}s\n")
            except Exception as ve:
                sys.stderr.write(f"[ERROR] Output file validation failed: {ve}\n")
                raise RuntimeError(f"Output file validation failed: {output_path} - {ve}")
                raise RuntimeError(f"Output file validation failed: {output_path} - {ve}")
            
            return output_path
        except ffmpeg.Error as e:
            import sys
            stderr_output = e.stderr.decode("utf8") if e.stderr else "No stderr available"
            sys.stderr.write(f"[ERROR] FFmpeg error in prepare_background (attempt {attempt + 1}/{max_retries}): {stderr_output}\n")

            # Check for specific errors and retry
            if ("dts" in stderr_output.lower() or "corrupt" in stderr_output.lower()) and attempt < max_retries - 1:
                error_type = "DTS" if "dts" in stderr_output.lower() else "corruption"
                sys.stderr.write(f"[INFO] Retrying in {retry_delay} seconds due to {error_type} issues...\n")
                time.sleep(retry_delay)
                retry_delay *= 2
                continue
            else:
                sys.stderr.write(f"[ERROR] Raising error after {attempt + 1} attempts\n")
                raise e

    # If we get here, all retries failed
    raise RuntimeError(f"Failed to prepare background video after {max_retries} attempts")


def create_fancy_thumbnail(image, text, text_color, padding, wrap=35):
    print_step(f"Creating fancy thumbnail for: {text}")
    font_title_size = 47
    font = ImageFont.truetype(os.path.join("fonts", "Roboto-Bold.ttf"), font_title_size)
    image_width, image_height = image.size
    lines = textwrap.wrap(text, width=wrap)
    y = (
        (image_height / 2)
        - (((getheight(font, text) + (len(lines) * padding) / len(lines)) * len(lines)) / 2)
        + 30
    )
    draw = ImageDraw.Draw(image)

    username_font = ImageFont.truetype(os.path.join("fonts", "Roboto-Bold.ttf"), 30)
    channel_name = settings.get_app_settings().get("channel_name", "")
    draw.text(
        (205, 825),
        channel_name,
        font=username_font,
        fill=text_color,
        align="left",
    )

    if len(lines) == 3:
        lines = textwrap.wrap(text, width=wrap + 10)
        font_title_size = 40
        font = ImageFont.truetype(os.path.join("fonts", "Roboto-Bold.ttf"), font_title_size)
        y = (
            (image_height / 2)
            - (((getheight(font, text) + (len(lines) * padding) / len(lines)) * len(lines)) / 2)
            + 35
        )
    elif len(lines) == 4:
        lines = textwrap.wrap(text, width=wrap + 10)
        font_title_size = 35
        font = ImageFont.truetype(os.path.join("fonts", "Roboto-Bold.ttf"), font_title_size)
        y = (
            (image_height / 2)
            - (((getheight(font, text) + (len(lines) * padding) / len(lines)) * len(lines)) / 2)
            + 40
        )
    elif len(lines) > 4:
        lines = textwrap.wrap(text, width=wrap + 10)
        font_title_size = 30
        font = ImageFont.truetype(os.path.join("fonts", "Roboto-Bold.ttf"), font_title_size)
        y = (
            (image_height / 2)
            - (((getheight(font, text) + (len(lines) * padding) / len(lines)) * len(lines)) / 2)
            + 30
        )

    for line in lines:
        draw.text((120, y), line, font=font, fill=text_color, align="left")
        y += getheight(font, line) + padding

    return image


def merge_background_audio(audio: ffmpeg, reddit_id: str):
    """Gather an audio and merge with assets/backgrounds/background.mp3
    Args:
        audio (ffmpeg): The TTS final audio but without background.
        reddit_id (str): The ID of subreddit
    """
    background_settings = settings.get_background_settings()
    background_audio_volume = background_settings.get("background_audio_volume", 0)
    
    # Check if background audio file exists
    background_mp3_path = f"assets/temp/{reddit_id}/background.mp3"
    if background_audio_volume > 0 and not os.path.exists(background_mp3_path):
        print(f"[WARNING] Background audio file not found: {background_mp3_path}")
        print(f"[WARNING] Returning original audio without background audio")
        return audio
    
    if background_audio_volume == 0:
        return audio  # Return the original audio
    else:
        # sets volume to config
        bg_audio = ffmpeg.input(background_mp3_path).filter(
            "volume",
            background_audio_volume,
        )
        # Merges audio and background_audio - use amix filter to avoid DTS issues
        # Use 'aformat' with correct syntax to avoid escaping issues
        audio_formatted = audio.filter("aformat", sample_fmts="fltp")
        bg_audio_formatted = bg_audio.filter("aformat", sample_fmts="fltp")
        merged_audio = ffmpeg.filter(
            [audio_formatted, bg_audio_formatted], 
            "amix", 
            duration="longest",
            dropout_transition=0
        )
        return merged_audio


def make_final_video_with_platforms(
    number_of_clips: int,
    length: int,
    reddit_obj: dict,
    background_config: Dict[str, Tuple],
    platform_configs: Optional[List[dict]] = None,
):
    """
    Create final video with platform-specific variants.
    
    This function creates a master timeline and then renders platform-specific
    variants according to the provided platform configurations.
    
    Args:
        number_of_clips (int): Number of clips/images to process
        length (int): Length of the video in seconds
        reddit_obj (dict): The reddit object containing the posts
        background_config (Dict[str, Tuple]): Background configuration
        platform_configs (List[dict], optional): List of platform configurations.
            If None, renders only the default video.
            
    Returns:
        dict: Results from platform rendering (if platforms specified)
    """
    # Always create the default video first
    make_final_video(number_of_clips, length, reddit_obj, background_config)
    
    # If no platform configs specified, we're done
    if not platform_configs:
        return None
    
    print_step("Creating platform-specific variants 🎬")
    
    # Get upload settings to filter enabled platforms
    upload_settings = settings.get_upload_settings()
    enabled_platforms = []
    
    for config in platform_configs:
        platform = config.get('platform', '').lower()
        if platform and upload_settings.get(platform, {}).get('enabled', False):
            # Use the output_profile from upload settings if not specified in config
            if 'output_profile' not in config:
                config['output_profile'] = upload_settings[platform].get('output_profile', '')
            enabled_platforms.append(config)
        elif platform:
            print_substep(f"Skipping disabled platform: {platform}", "yellow")
    
    if not enabled_platforms:
        print_substep("No enabled platforms found for rendering", "yellow")
        return None
    
    # Prepare paths for master files
    reddit_id = re.sub(r"[^\w\s-]", "", reddit_obj["thread_id"])
    master_video_path = f"assets/temp/{reddit_id}/master_video.mp4"
    master_audio_path = f"assets/temp/{reddit_id}/audio.mp3"
    
    # Create master timeline if it doesn't exist
    if not os.path.exists(master_video_path):
        _create_master_timeline(reddit_id, background_config, reddit_obj, length, number_of_clips)
    
    # Generate base filename
    title = name_normalize(reddit_obj["thread_title"])
    base_filename = f"{title[:251]}"
    
    try:
        # Render platform variants
        results = render_platform_videos(
            master_video_path=master_video_path,
            master_audio_path=master_audio_path,
            reddit_obj=reddit_obj,
            platform_configs=enabled_platforms,
            base_filename=base_filename
        )
        
        # Copy successful renders to results directory
        subreddit = settings.get_reddit_settings().get("thread", {}).get("subreddit", "askreddit")
        results_dir = f"results/{subreddit}"
        Path(results_dir).mkdir(parents=True, exist_ok=True)
        
        successful_renders = 0
        for platform, metadata in results['results'].items():
            if metadata.get('output_path') and os.path.exists(metadata['output_path']):
                # Copy to results directory with platform suffix
                src_path = metadata['output_path']
                profile_name = metadata.get('profile_name', platform)
                dst_filename = f"{base_filename}_{platform}.mp4"
                dst_path = os.path.join(results_dir, dst_filename)
                
                import shutil
                shutil.copy2(src_path, dst_path)
                
                # Update metadata with final path
                metadata['final_path'] = dst_path
                successful_renders += 1
                
                print_substep(f"✓ {platform} variant saved to {dst_filename}")
        
        print_step(f"Platform rendering complete: {successful_renders}/{len(enabled_platforms)} successful")
        
        # Save summary metadata
        summary_path = os.path.join(results_dir, f"{base_filename}_platforms.json")
        with open(summary_path, 'w', encoding='utf-8') as f:
            import json
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        return results
        
    except Exception as e:
        console.print(f"[red]Platform rendering failed: {e}[/red]")
        return None


def _create_master_timeline(reddit_id: str, background_config: Dict[str, Tuple], reddit_obj: dict, length: int, number_of_clips: int):
    """
    Create the master timeline for platform rendering.
    
    This creates a high-quality square master video that can be used
    as the source for platform-specific variants.
    
    Args:
        reddit_id: Reddit thread ID
        background_config: Background configuration
        reddit_obj: Reddit object with metadata
        length: Video length in seconds
        number_of_clips: Number of clips/images to process
    """
    print_substep("Creating master timeline...")
    
    # Use master profile for highest quality
    master_profile = get_master_profile()
    
    # Get settings
    app_settings = settings.get_app_settings()
    background_settings = settings.get_background_settings()
    
    # Use master profile dimensions
    W = master_profile.width
    H = master_profile.height
    opacity = app_settings.get("opacity", 0.8)
    
    # Prepare background at master resolution
    background_clip = prepared_background_stream(reddit_id, W, H)
    
    # Use existing audio
    audio = ffmpeg.input(f"assets/temp/{reddit_id}/audio.mp3")
    final_audio = merge_background_audio(audio, reddit_id)
    
    # Process images (same logic as original function)
    screenshot_width = int((W * 75) // 100)
    image_clips = []
    
    # Load title image
    title_img_path = f"assets/temp/{reddit_id}/png/title.png"
    if os.path.exists(title_img_path):
        image_clips.insert(
            0,
            ffmpeg.input(title_img_path)["v"].filter("scale", screenshot_width, -1),
        )
    
    # Load content images based on story mode
    storymode = app_settings.get("storymode", False)
    storymodemethod = app_settings.get("storymodemethod", 0)
    
    current_time = 0
    if storymode and storymodemethod == 1:
        # Story mode method 1
        for i in range(0, number_of_clips):
            img_path = f"assets/temp/{reddit_id}/png/img{i}.png"
            if os.path.exists(img_path):
                image_clips.append(
                    ffmpeg.input(img_path)["v"].filter("scale", screenshot_width, -1)
                )
                # We'll need audio durations here - for now, use estimated timing
                # This is a simplified version - full implementation would need audio duration calculation
                background_clip = background_clip.overlay(
                    image_clips[-1],
                    enable=f"between(t,{current_time},{current_time + 3})",  # 3 second estimate
                    x="(main_w-overlay_w)/2",
                    y="(main_h-overlay_h)/2",
                )
                current_time += 3
    elif not storymode:
        # Regular mode
        i = 0
        while True:
            img_path = f"assets/temp/{reddit_id}/png/comment_{i}.png"
            if not os.path.exists(img_path):
                break
            image_clips.append(
                ffmpeg.input(img_path)["v"].filter("scale", screenshot_width, -1)
            )
            image_overlay = image_clips[-1].filter("colorchannelmixer", aa=opacity)
            background_clip = background_clip.overlay(
                image_overlay,
                enable=f"between(t,{current_time},{current_time + 3})",  # 3 second estimate
                x="(main_w-overlay_w)/2",
                y="(main_h-overlay_h)/2",
            )
            current_time += 3
            i += 1
    
    # Add background credit text
    text = f"Background by {get_background_credit(background_config)}"
    background_clip = ffmpeg.drawtext(
        background_clip,
        text=text,
        x=f"(w-text_w)",
        y=f"(h-text_h)",
        fontsize=5,
        fontcolor="White",
        fontfile=os.path.join("fonts", "Roboto-Regular.ttf"),
    )
    
    # Scale to master resolution
    background_clip = background_clip.filter("scale", W, H)
    
    # Render master video
    master_video_path = f"assets/temp/{reddit_id}/master_video.mp4"
    
    try:
        ffmpeg.output(
            background_clip,
            final_audio,
            master_video_path,
            f="mp4",
            **{
                "c:v": master_profile.codec,
                "b:v": master_profile.video_bitrate,
                "b:a": master_profile.audio_bitrate,
                "preset": master_profile.preset,
                "crf": str(master_profile.crf),
                "threads": get_ffmpeg_threads(),
                "pix_fmt": master_profile.pixel_format,
            }
        ).overwrite_output().run(quiet=True)
        
        print_substep("✓ Master timeline created")
        
    except ffmpeg.Error as e:
        console.print(f"[red]Error creating master timeline: {e.stderr.decode()}[/red]")
        raise


def make_final_video(
    number_of_clips: int,
    length: int,
    reddit_obj: dict,
    background_config: Dict[str, Tuple],
):
    """Gathers audio clips, gathers all screenshots, stitches them together and saves the final video to assets/temp
    Args:
        number_of_clips (int): Number of clips/images to process (includes "End of Post" frame for story mode)
        length (int): Length of the video
        reddit_obj (dict): The reddit object that contains the posts to read.
        background_config (Tuple[str, str, str, Any]): The background config to use.
    """
    # settings values
    app_settings = settings.get_app_settings()
    background_settings = settings.get_background_settings()
    reddit_settings = settings.get_reddit_settings()
    video_quality_settings = settings.get_video_quality_settings()
    output_quality = video_quality_settings.get("output", {})
    try:
        target_fps = max(24, min(60, int(output_quality.get("fps", 30))))
    except (TypeError, ValueError):
        target_fps = 30
    
    W: Final[int] = int(app_settings.get("resolution_w", 1080))
    H: Final[int] = int(app_settings.get("resolution_h", 1920))

    import sys
    sys.stderr.write(f"[DEBUG] make_final_video: resolution_w={W}, resolution_h={H} (from app_settings)\n")

    opacity = app_settings.get("opacity", 0.8)

    reddit_id = re.sub(r"[^\w\s-]", "", reddit_obj["thread_id"])

    allowOnlyTTSFolder: bool = (
        background_settings.get("enable_extra_audio", False)
        and background_settings.get("background_audio_volume", 0) != 0
    )

    print_step("Creating the final video 🎥")

    background_clip = prepared_background_stream(reddit_id, W, H)

    # Gather all audio clips
    audio_clips = list()
    storymode = app_settings.get("storymode", False)
    storymodemethod = app_settings.get("storymodemethod", 0)
    if number_of_clips == 0 and not storymode:
        print(
            "No audio clips to gather. Please use a different TTS or post."
        )  # This is to fix the TypeError: unsupported operand type(s) for +: 'int' and 'NoneType'
        exit()
    if storymode:
        if storymodemethod == 0:
            audio_clips = [ffmpeg.input(f"assets/temp/{reddit_id}/mp3/title.mp3")]
            audio_clips.insert(1, ffmpeg.input(f"assets/temp/{reddit_id}/mp3/postaudio.mp3"))
        elif storymodemethod == 1:
            # For story mode method 1, number_of_clips already includes the "End of Post" frame
            # We need to collect audio files for the actual content (number_of_clips - 1) plus title
            content_clips = number_of_clips - 1  # Subtract 1 for the "End of Post" frame
            audio_clips = [
                ffmpeg.input(f"assets/temp/{reddit_id}/mp3/postaudio_{i}.mp3") # <-- CHANGED '-' to '_'
                for i in track(range(content_clips), "Collecting the audio files...")
            ]
            audio_clips.insert(0, ffmpeg.input(f"assets/temp/{reddit_id}/mp3/title.mp3"))

            # Add the "End of Post" audio if it exists
            end_audio_path = f"assets/temp/{reddit_id}/mp3/postaudio_{content_clips}.mp3" # <-- CHANGED '-' to '_'
            if os.path.exists(end_audio_path):
                audio_clips.append(ffmpeg.input(end_audio_path))


    else:
        audio_clips = [
            ffmpeg.input(f"assets/temp/{reddit_id}/mp3/{i}.mp3") for i in range(number_of_clips)
        ]
        audio_clips.insert(0, ffmpeg.input(f"assets/temp/{reddit_id}/mp3/title.mp3"))

        # Moved audio duration calculation here for non-storymode
        audio_clips_durations = [
            float(ffmpeg.probe(f"assets/temp/{reddit_id}/mp3/{i}.mp3")["format"]["duration"])
            for i in range(number_of_clips)
        ]
        audio_clips_durations.insert(
            0,
            float(ffmpeg.probe(f"assets/temp/{reddit_id}/mp3/title.mp3")["format"]["duration"]),
        )
    # Normalize audio clips to prevent DTS timestamp issues during concatenation
    # Use aformat filter to ensure consistent sample format, sample rate, and channel layout
    normalized_audio_clips = []
    for clip in audio_clips:
        normalized_clip = clip.filter('aformat', 
                                       sample_fmts='s16',  # Use signed 16-bit PCM
                                       sample_rates='44100',  # Standard sample rate
                                       channel_layouts='stereo')  # Stereo output
        normalized_audio_clips.append(normalized_clip)
    
    audio_concat = ffmpeg.concat(*normalized_audio_clips, a=1, v=0)
    
    # Verify all audio input files exist before concatenation
    audio_dir = f"assets/temp/{reddit_id}/mp3"
    mp3_files = os.listdir(audio_dir)
    print(f"[DEBUG] Found {len(mp3_files)} files in {audio_dir}: {mp3_files}")
    
    audio_output_path = f"assets/temp/{reddit_id}/audio.mp3"
    try:
        ffmpeg.output(
            audio_concat, audio_output_path,
            **{"c:a": "libmp3lame", "b:a": "192k", "write_xing": "0", "ar": "44100"}
        ).overwrite_output().run(quiet=True)
    except ffmpeg.Error as e:
        stderr = e.stderr.decode("utf8") if e.stderr else "No stderr"
        print(f"[ERROR] Failed to create audio.mp3: {stderr}")
        raise

    console.log(f"[bold green] Video Will Be: {length} Seconds Long")

    screenshot_width = int((W * 75) // 100)
    audio = ffmpeg.input(f"assets/temp/{reddit_id}/audio.mp3")
    final_audio = merge_background_audio(audio, reddit_id)

    image_clips = list()

    Path(f"assets/temp/{reddit_id}/png").mkdir(parents=True, exist_ok=True)

    # Credits to tim (beingbored)
    # get the title_template image and draw a text in the middle part of it with the title of the thread
    title_template = Image.open("assets/title_template.png")

    title = reddit_obj["thread_title"]

    title = name_normalize(title)

    font_color = "#000000"
    padding = 5

    # create_fancy_thumbnail(image, text, text_color, padding
    title_img = create_fancy_thumbnail(title_template, title, font_color, padding)

    title_img.save(f"assets/temp/{reddit_id}/png/title.png")
    image_clips.insert(
        0,
        ffmpeg.input(f"assets/temp/{reddit_id}/png/title.png")["v"].filter(
            "scale", screenshot_width, -1
        ),
    )

    current_time = 0
    if storymode:
        # Get audio durations for story mode
        if storymodemethod == 1:
            # For story mode method 1, collect durations for all generated audio files
            audio_clips_durations = []
            # Title audio duration
            audio_clips_durations.append(
                float(ffmpeg.probe(f"assets/temp/{reddit_id}/mp3/title.mp3")["format"]["duration"])
            )

            # Content audio durations (number_of_clips - 1 because last one is "End of Post")
            content_clips = number_of_clips - 1
            for i in range(content_clips):
                audio_file = f"assets/temp/{reddit_id}/mp3/postaudio_{i}.mp3"
                if os.path.exists(audio_file):
                    audio_clips_durations.append(
                        float(ffmpeg.probe(audio_file)["format"]["duration"])
                    )

            # "End of Post" audio duration
            end_audio_file = f"assets/temp/{reddit_id}/mp3/postaudio_{content_clips}.mp3"
            if os.path.exists(end_audio_file):
                audio_clips_durations.append(
                    float(ffmpeg.probe(end_audio_file)["format"]["duration"])
                )
        else:
            audio_clips_durations = [
                float(
                    ffmpeg.probe(f"assets/temp/{reddit_id}/mp3/postaudio_{i}.mp3")["format"]["duration"]
                )
                for i in range(number_of_clips)
            ]
            audio_clips_durations.insert(
                0,
                float(ffmpeg.probe(f"assets/temp/{reddit_id}/mp3/title.mp3")["format"]["duration"]),
            )

        if storymodemethod == 0:
            image_clips.insert(
                1,
                ffmpeg.input(f"assets/temp/{reddit_id}/png/story_content.png").filter(
                    "scale", screenshot_width, -1
                ),
            )
            background_clip = background_clip.overlay(
                image_clips[0],
                enable=f"between(t,{current_time},{current_time + audio_clips_durations[0]})",
                x="(main_w-overlay_w)/2",
                y="(main_h-overlay_h)/2",
            )
            current_time += audio_clips_durations[0]
        elif storymodemethod == 1:
            # Process all images including the "End of Post" frame
            # number_of_clips already includes the "End of Post" frame count
            for i in track(range(0, number_of_clips), "Collecting the image files..."):
                image_clips.append(
                    ffmpeg.input(f"assets/temp/{reddit_id}/png/img{i}.png")["v"].filter(
                        "scale", screenshot_width, -1
                    )
                )
                # Make sure we have a corresponding audio duration
                if i < len(audio_clips_durations):
                    background_clip = background_clip.overlay(
                        image_clips[i],
                        enable=f"between(t,{current_time},{current_time + audio_clips_durations[i]})",
                        x="(main_w-overlay_w)/2",
                        y="(main_h-overlay_h)/2",
                    )
                    current_time += audio_clips_durations[i]
    else:
        # audio_clips_durations is already calculated above for non-storymode
        for i in range(0, number_of_clips + 1):
            image_clips.append(
                ffmpeg.input(f"assets/temp/{reddit_id}/png/comment_{i}.png")["v"].filter(
                    "scale", screenshot_width, -1
                )
            )
            image_overlay = image_clips[i].filter("colorchannelmixer", aa=opacity)
            # assert removed as it's not needed with the restructuring
            background_clip = background_clip.overlay(
                image_overlay,
                enable=f"between(t,{current_time},{current_time + audio_clips_durations[i]})",
                x="(main_w-overlay_w)/2",
                y="(main_h-overlay_h)/2",
            )
            current_time += audio_clips_durations[i]

    title = re.sub(r"[^\w\s-]", "", reddit_obj["thread_title"])
    idx = re.sub(r"[^\w\s-]", "", reddit_obj["thread_id"])
    title_thumb = reddit_obj["thread_title"]

    filename = f"{name_normalize(title)[:251]}"
    subreddit = reddit_settings.get("thread", {}).get("subreddit", "askreddit")

    if not exists(f"./results/{subreddit}"):
        print_substep("The 'results' folder could not be found so it was automatically created.")
        os.makedirs(f"./results/{subreddit}")

    if not exists(f"./results/{subreddit}/OnlyTTS") and allowOnlyTTSFolder:
        print_substep("The 'OnlyTTS' folder could not be found so it was automatically created.")
        os.makedirs(f"./results/{subreddit}/OnlyTTS")

    # create a thumbnail for the video
    if background_settings.get("background_thumbnail", False):
        if not exists(f"./results/{subreddit}/thumbnails"):
            print_substep(
                "The 'results/thumbnails' folder could not be found so it was automatically created."
            )
            os.makedirs(f"./results/{subreddit}/thumbnails")
        # get the first file with the .png extension from assets/backgrounds and use it as a background for the thumbnail
        first_image = next(
            (file for file in os.listdir("assets/backgrounds") if file.endswith(".png")),
            None,
        )
        if first_image is None:
            print_substep("No png files found in assets/backgrounds", "red")

        else:
            font_family = background_settings.get("background_thumbnail_font_family")
            font_size = background_settings.get("background_thumbnail_font_size")
            font_color = background_settings.get("background_thumbnail_font_color")
            thumbnail = Image.open(f"assets/backgrounds/{first_image}")
            width, height = thumbnail.size
            thumbnailSave = create_thumbnail(
                thumbnail,
                font_family,
                font_size,
                font_color,
                width,
                height,
                title_thumb,
            )
            thumbnailSave.save(f"./assets/temp/{reddit_id}/thumbnail.png")
            print_substep(f"Thumbnail - Building Thumbnail in assets/temp/{reddit_id}/thumbnail.png")

    text = f"Background by {get_background_credit(background_config)}"
    background_clip = ffmpeg.drawtext(
        background_clip,
        text=text,
        x=f"(w-text_w)",
        y=f"(h-text_h)",
        fontsize=5,
        fontcolor="White",
        fontfile=os.path.join("fonts", "Roboto-Regular.ttf"),
    )
    background_clip = background_clip.filter("scale", W, H)
    print_step("Rendering the video 🎥")
    from tqdm import tqdm

    pbar = tqdm(total=100, desc="Progress: ", bar_format="{l_bar}{bar}", unit=" %")

    def on_update_example(progress) -> None:
        status = round(progress * 100, 2)
        old_percentage = pbar.n
        pbar.update(status - old_percentage)
        # --- NEW: Print for GUI Progress ---
        print(f"RENDER_PROGRESS: {status}")
        # --- END NEW ---

    defaultPath = f"results/{subreddit}"

    # --- NEW: Time the main rendering ---
    start_time = time.time()
    render_duration = None
    
    # --- NEW: Verify required files exist before rendering ---
    background_video_path = f"assets/temp/{reddit_id}/background.mp4"
    final_audio_path = f"assets/temp/{reddit_id}/audio.mp3"
    
    if not os.path.exists(background_video_path):
        raise FileNotFoundError(
            f"Background video not found: {background_video_path}. "
            f"Please ensure background video was downloaded successfully."
        )
    
    if not os.path.exists(final_audio_path):
        raise FileNotFoundError(
            f"Final audio file not found: {final_audio_path}. "
            f"Please ensure TTS audio was generated successfully."
        )
    
    # --- DEBUG: Log video and audio durations to diagnose mismatches ---
    background_settings = settings.get_background_settings()
    background_audio_volume = background_settings.get("background_audio_volume", 0)
    
    # Check if background.mp3 exists when background audio is enabled
    background_mp3_path = f"assets/temp/{reddit_id}/background.mp3"
    if background_audio_volume > 0 and not os.path.exists(background_mp3_path):
        print(f"[WARNING] Background audio file not found: {background_mp3_path}")
        print(f"[WARNING] Disabling background audio since file is missing")
        background_audio_volume = 0
    
    # Probe each input once; reuse the result for duration and stream diagnostics.
    bg_video_info = {}
    audio_info = {}
    try:
        bg_video_info = ffmpeg.probe(background_video_path)
        bg_video_duration = float(bg_video_info.get('format', {}).get('duration', 0))
        print(f"[DEBUG] Background video duration: {bg_video_duration:.2f} seconds")
    except ffmpeg.Error as e:
        print(f"[ERROR] Failed to probe background video: {e.stderr.decode('utf8') if e.stderr else str(e)}")
        bg_video_duration = 0
    
    try:
        audio_info = ffmpeg.probe(final_audio_path)
        audio_duration = float(audio_info.get('format', {}).get('duration', 0))
        print(f"[DEBUG] Audio duration: {audio_duration:.2f} seconds")
    except ffmpeg.Error as e:
        print(f"[ERROR] Failed to probe audio file: {e.stderr.decode('utf8') if e.stderr else str(e)}")
        audio_duration = 0
    
    # Check for duration mismatch
    if bg_video_duration > 0 and audio_duration > 0:
        duration_diff = abs(bg_video_duration - audio_duration)
        if duration_diff > 1.0:  # More than 1 second difference
            print(f"[WARNING] Duration mismatch detected!")
            print(f"[WARNING] Video: {bg_video_duration:.2f}s, Audio: {audio_duration:.2f}s, Diff: {duration_diff:.2f}s")
            # Adjust audio duration to match video (shorten if needed)
            if bg_video_duration < audio_duration:
                print(f"[INFO] Trimming audio to match video duration ({bg_video_duration:.2f}s)")
    
    # Log encoder being used
    encoder = get_video_encoder()
    encoding_profile, encoding_options = get_encoding_options(encoder)
    print(f"[DEBUG] Using video encoder: {encoder}")
    print(
        f"[PERF] Encoding profile: {encoding_profile} "
        f"({encoding_options.get('preset') or encoding_options.get('quality')}, "
        f"{encoding_options['b:v']})"
    )
    print(f"[DEBUG] Using {get_ffmpeg_threads()} FFmpeg CPU threads")
    
    # Debug: Log types of streams being passed to ffmpeg.output
    print(f"[DEBUG] background_clip type: {type(background_clip)}")
    print(f"[DEBUG] final_audio type: {type(final_audio)}")
    
    # --- NEW: Additional debugging for ffmpeg error diagnosis ---
    # Verify font file exists for drawtext filter
    font_path = os.path.join("fonts", "Roboto-Regular.ttf")
    if not os.path.exists(font_path):
        print(f"[ERROR] Font file not found: {font_path}")
        raise FileNotFoundError(f"Required font file not found: {font_path}")
    print(f"[DEBUG] Font file exists: {font_path}")
    
    bg_streams = bg_video_info.get("streams", [])
    print(f"[DEBUG] Background video streams count: {len(bg_streams)}")
    for i, stream in enumerate(bg_streams):
        print(f"[DEBUG] Stream {i}: codec_type={stream.get('codec_type')}, codec_name={stream.get('codec_name')}")

    audio_streams = audio_info.get("streams", [])
    print(f"[DEBUG] Final audio streams count: {len(audio_streams)}")
    for i, stream in enumerate(audio_streams):
        print(f"[DEBUG] Stream {i}: codec_type={stream.get('codec_type')}, codec_name={stream.get('codec_name')}")
    # --- END NEW ---
    
    try:
        with ProgressFfmpeg(length, on_update_example) as progress:
            path = defaultPath + f"/{filename}"
            path = (
                path[:251] + ".mp4"
            )  # Prevent a error by limiting the path length, do not change this.
            print(f"[DEBUG] path: {path}")
            
            # --- NEW: Ensure output directory exists ---
            output_dir = os.path.dirname(path)
            if not os.path.exists(output_dir):
                print(f"[DEBUG] Creating output directory: {output_dir}")
                os.makedirs(output_dir, exist_ok=True)
            # --- END NEW ---
            
            # Get the ffmpeg command for debugging
            print("[DEBUG] Building ffmpeg command...")
            
            # --- NEW: Explicitly select video and audio streams ---
            # This ensures ffmpeg knows which streams to use from complex filter chains
            # NOTE: Don't use stream selectors ['v'] and ['a'] with filter outputs as they 
            # add incorrect suffixes to the labels. Use the streams directly.
            try:
                video_input = background_clip
                audio_input = final_audio
                print(f"[DEBUG] Using filter output streams directly - video_input type: {type(video_input)}")
                print(f"[DEBUG] Using filter output streams directly - audio_input type: {type(audio_input)}")
            except Exception as e:
                print(f"[WARNING] Stream selection failed: {e}")
                print(f"[DEBUG] Using original streams without explicit selection")
                video_input = background_clip
                audio_input = final_audio
            
            ffmpeg_command = ffmpeg.output(
                video_input,
                audio_input,
                path,
                f="mp4",
                **{  # Fixed: Use ** for keyword argument unpacking
                    "c:v": encoder,
                    **encoding_options,
                    "b:a": "192k",
                    # Honor the configured social output FPS instead of
                    # inheriting a potentially 60 fps background source.
                    "r": target_fps,
                    "threads": get_ffmpeg_threads(),
                    # ffmpeg-python represents flag-only options with ``None``.
                    # Passing True emits a literal "True" output filename and
                    # accidentally starts a second encoder.
                    "shortest": None,
                },
            ).overwrite_output().global_args("-nostdin", "-progress", progress.output_file.name)
            
            # --- DEBUG: Print the actual ffmpeg command for diagnosis ---
            import sys
            try:
                cmd_str = ffmpeg_command.compile()
                sys.stderr.write(f"[DEBUG] FFmpeg command: {cmd_str}\n")
            except Exception as ce:
                sys.stderr.write(f"[DEBUG] Could not compile command: {ce}\n")
            
            # --- DEBUG: Validate inputs before running ---
            sys.stderr.write(f"[DEBUG] Video input type: {type(video_input)}, Audio input type: {type(audio_input)}\n")
            sys.stderr.write(f"[DEBUG] Output path: {path}\n")
            sys.stderr.write(f"[DEBUG] Encoder: {encoder}, threads: {get_ffmpeg_threads()}\n")
            
            sys.stderr.write(f"[DEBUG] FFmpeg command prepared\n")
            
            # Run the command
            try:
                ffmpeg_command.run(
                    quiet=False,  # Changed to False to capture full ffmpeg output
                    overwrite_output=True,
                    capture_stdout=True,
                    capture_stderr=True,
                )
            except ffmpeg.Error as e_pre_run:
                # Print any pre-run errors (before the main error handler)
                pre_stderr = e_pre_run.stderr.decode("utf8") if e_pre_run.stderr else "No stderr"
                pre_stdout = e_pre_run.stdout.decode("utf8") if e_pre_run.stdout else "No stdout"
                import sys
                sys.stderr.write(f"[ERROR] Pre-run FFmpeg error:\n")
                sys.stderr.write(f"[ERROR] STDERR: {pre_stderr}\n")
                sys.stderr.write(f"[ERROR] STDOUT: {pre_stdout}\n")
                sys.stderr.write(f"[ERROR] Exception: {str(e_pre_run)}\n")
                raise
        end_time = time.time()
        render_duration = end_time - start_time
        print_substep(f"Main video rendered in {render_duration:.2f} seconds.")
    except ffmpeg.Error as e:
        import sys
        stderr_text = e.stderr.decode("utf8") if e.stderr else "No stderr available"
        stdout_text = e.stdout.decode("utf8") if e.stdout else "No stdout available"
        sys.stderr.write(f"[ERROR] FFmpeg error occurred:\n")
        sys.stderr.write(f"[ERROR] STDERR: {stderr_text}\n")
        sys.stderr.write(f"[ERROR] STDOUT: {stdout_text}\n")
        # Also write exception details
        sys.stderr.write(f"[ERROR] Exception message: {str(e)}\n")
        
        # --- NEW: Try alternative approach with simpler parameters ---
        print("[INFO] Attempting fallback with simpler parameters...")
        try:
            # Try with libx264 explicitly and simpler settings
            # --- DEBUG: Print fallback command ---
            import sys
            fallback_cmd = ffmpeg.output(
                background_clip,
                final_audio,
                path,
                vcodec='libx264',
                acodec='aac',
                bitrate='2000k',
                audio_bitrate='128k',
                **{'threads': get_ffmpeg_threads()},
            ).overwrite_output()
            
            try:
                fallback_cmd_str = fallback_cmd.compile()
                sys.stderr.write(f"[DEBUG] Fallback FFmpeg command: {fallback_cmd_str}\n")
            except Exception as ce:
                sys.stderr.write(f"[DEBUG] Could not compile fallback command: {ce}\n")
            
            sys.stderr.write(f"[DEBUG] Running fallback FFmpeg command...\n")
            fallback_cmd.run(
                quiet=False,
                overwrite_output=True,
                capture_stdout=True,
                capture_stderr=True,
            )
            print("[INFO] Fallback approach succeeded!")
            end_time = time.time()
            render_duration = end_time - start_time
            print_substep(f"Main video rendered in {render_duration:.2f} seconds (fallback).")
        except ffmpeg.Error as e2:
            import sys
            stderr_text2 = e2.stderr.decode("utf8") if e2.stderr else "No stderr available"
            stdout_text2 = e2.stdout.decode("utf8") if e2.stdout else "No stdout available"
            sys.stderr.write(f"[ERROR] Fallback also failed:\n")
            sys.stderr.write(f"[ERROR] STDERR: {stderr_text2}\n")
            sys.stderr.write(f"[ERROR] STDOUT: {stdout_text2}\n")
            sys.stderr.write(f"[ERROR] Exception: {str(e2)}\n")
            render_duration = None
            raise  # Re-raise original error
        # --- END NEW ---
    # --- END NEW ---

    old_percentage = pbar.n
    pbar.update(100 - old_percentage)

    # --- MODIFIED: Pass render_duration to save_data ---
    save_data(subreddit, filename + ".mp4", title, idx, get_background_credit(background_config), render_duration=render_duration)

    if allowOnlyTTSFolder:
        path = defaultPath + f"/OnlyTTS/{filename}"
        path = (
            path[:251] + ".mp4"
        )  # Prevent a error by limiting the path length, do not change this.
        print_step("Rendering the Only TTS Video 🎥")

        # --- NEW: Time the TTS rendering ---
        start_time = time.time()
        tts_render_duration = None
        
        # Debug: Log types for TTS rendering
        print(f"[DEBUG] TTS - background_clip type: {type(background_clip)}")
        print(f"[DEBUG] TTS - audio type: {type(audio)}")
        print(f"[DEBUG] TTS - path: {path}")
        
        try:
            with ProgressFfmpeg(length, on_update_example) as progress:
                ffmpeg.output(
                    background_clip,
                    audio,
                    path,
                    f="mp4",
                    **{
                        "c:v": get_video_encoder(), # Changed from "h264" to use the helper function
                        "b:v": DEFAULT_VIDEO_BITRATE,
                        "b:a": "192k",
                        "threads": get_ffmpeg_threads(),
                        "shortest": None,  # Emit the flag without a bogus value/output.
                    },
                ).overwrite_output().global_args("-nostdin", "-progress", progress.output_file.name).run(
                    quiet=False,  # Changed to False to capture full ffmpeg output for debugging
                    overwrite_output=True,
                    capture_stdout=True,
                    capture_stderr=True,
                )
            end_time = time.time()
            tts_render_duration = end_time - start_time
            print_substep(f"TTS video rendered in {tts_render_duration:.2f} seconds.")
        except ffmpeg.Error as e:
            stderr_text = e.stderr.decode("utf8") if e.stderr else "No stderr available"
            stdout_text = e.stdout.decode("utf8") if e.stdout else "No stdout available"
            print(f"[ERROR] FFmpeg TTS error occurred:")
            print(f"[ERROR] STDERR: {stderr_text}")
            print(f"[ERROR] STDOUT: {stdout_text}")
            tts_render_duration = None
            raise
        # --- END NEW ---

        old_percentage = pbar.n
        pbar.update(100 - old_percentage)

        # --- NEW: Save the TTS video with its own render time (modify filename to avoid dupes) ---
        tts_filename = filename + "_TTS.mp4"  # Or whatever naming convention you want
        save_data(subreddit, tts_filename, title + " (TTS Only)", idx, get_background_credit(background_config), render_duration=tts_render_duration)
        # --- END NEW ---

    pbar.close()
    print_step("Removing temporary files 🗑")
    cleanups = cleanup(reddit_id)
    print_substep(f"Removed {cleanups} temporary files 🗑")
    print_step("Done! 🎉 The video is in the results folder 📁")

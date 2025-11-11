import multiprocessing
import os
import re
import subprocess
import tempfile
import textwrap
import threading
import time
from os.path import exists  # Needs to be imported specifically
from pathlib import Path
from typing import Dict, Final, Tuple, Optional, List

import ffmpeg
import translators
from PIL import Image, ImageDraw, ImageFont
from rich.console import Console
from rich.progress import track

from utils import settings
from utils.cleanup import cleanup
from utils.console import print_step, print_substep
from utils.fonts import getheight
from utils.thumbnail import create_thumbnail
from utils.videos import save_data
from .platform_profiles import get_master_profile
from .platform_renderer import render_platform_videos

console = Console()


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
        translated_name = translators.translate_text(name, translator="google", to_language=lang)
        return translated_name
    else:
        return name

# Helper function to get the video encoder based on settings
def get_video_encoder():
    encoder_setting = settings.config.get("settings", {}).get("gpu", {}).get("encoder", "cpu")
    if encoder_setting == "nvidia":
        return "h264_nvenc"
    elif encoder_setting == "amd":
        return "h264_amf"
    else: # Default to CPU or if setting is invalid/missing
        return "libx264"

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
            output = (
                ffmpeg.input(input_path)
                .filter("crop", f"ih*({W}/{H})", "ih")
                .output(
                    output_path,
                    an=None,
                    **{
                    "c:v": get_video_encoder(),
                    "b:v": "20M",
                    "b:a": "192k",
                    "threads": multiprocessing.cpu_count(),
                    },
                )
                .overwrite_output()
            )
            output.run(quiet=True)
            return output_path
        except ffmpeg.Error as e:
            stderr_output = e.stderr.decode("utf8")
            print(f"FFmpeg error (attempt {attempt + 1}/{max_retries}): {stderr_output}")

            # Check for specific errors and retry
            if ("dts" in stderr_output.lower() or "corrupt" in stderr_output.lower()) and attempt < max_retries - 1:
                error_type = "DTS" if "dts" in stderr_output.lower() else "corruption"
                print(f"Retrying in {retry_delay} seconds due to {error_type} issues...")
                time.sleep(retry_delay)
                retry_delay *= 2
                continue
            else:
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
    if background_audio_volume == 0:
        return audio  # Return the original audio
    else:
        # sets volume to config
        bg_audio = ffmpeg.input(f"assets/temp/{reddit_id}/background.mp3").filter(
            "volume",
            background_audio_volume,
        )
        # Merges audio and background_audio
        merged_audio = ffmpeg.filter([audio, bg_audio], "amix", duration="longest")
        return merged_audio  # Return merged audio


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
        _create_master_timeline(reddit_id, background_config, reddit_obj, length)
    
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


def _create_master_timeline(reddit_id: str, background_config: Dict[str, Tuple], reddit_obj: dict, length: int):
    """
    Create the master timeline for platform rendering.
    
    This creates a high-quality square master video that can be used
    as the source for platform-specific variants.
    
    Args:
        reddit_id: Reddit thread ID
        background_config: Background configuration
        reddit_obj: Reddit object with metadata
        length: Video length in seconds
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
    background_clip = ffmpeg.input(prepare_background(reddit_id, W=W, H=H))
    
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
        for i in range(0, number_of_clips if 'number_of_clips' in locals() else len(image_clips)):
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
    text = f"Background by {background_config['video'][2]}"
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
                "threads": multiprocessing.cpu_count(),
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
    
    W: Final[int] = int(app_settings.get("resolution_w", 1080))
    H: Final[int] = int(app_settings.get("resolution_h", 1920))

    opacity = app_settings.get("opacity", 0.8)

    reddit_id = re.sub(r"[^\w\s-]", "", reddit_obj["thread_id"])

    allowOnlyTTSFolder: bool = (
        background_settings.get("enable_extra_audio", False)
        and background_settings.get("background_audio_volume", 0) != 0
    )

    print_step("Creating the final video 🎥")

    background_clip = ffmpeg.input(prepare_background(reddit_id, W=W, H=H))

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
    audio_concat = ffmpeg.concat(*audio_clips, a=1, v=0)
    ffmpeg.output(
        audio_concat, f"assets/temp/{reddit_id}/audio.mp3", **{"b:a": "192k"}
    ).overwrite_output().run(quiet=True)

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

    text = f"Background by {background_config['video'][2]}"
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
    try:
        with ProgressFfmpeg(length, on_update_example) as progress:
            path = defaultPath + f"/{filename}"
            path = (
                path[:251] + ".mp4"
            )  # Prevent a error by limiting the path length, do not change this.
            ffmpeg.output(
                background_clip,
                final_audio,
                path,
                f="mp4",
                **{
            "c:v": get_video_encoder(),
            "b:v": "20M",
            "b:a": "192k",
            "threads": multiprocessing.cpu_count(),
                },
            ).overwrite_output().global_args("-progress", progress.output_file.name).run(
                quiet=True,
                overwrite_output=True,
                capture_stdout=True,
                capture_stderr=True,
            )
        end_time = time.time()
        render_duration = end_time - start_time
        print_substep(f"Main video rendered in {render_duration:.2f} seconds.")
    except ffmpeg.Error as e:
        print(e.stderr.decode("utf8"))
        render_duration = None  # Or handle as "Error"
        raise  # Re-raise to propagate error
    # --- END NEW ---

    old_percentage = pbar.n
    pbar.update(100 - old_percentage)

    # --- MODIFIED: Pass render_duration to save_data ---
    save_data(subreddit, filename + ".mp4", title, idx, background_config["video"][2], render_duration=render_duration)

    if allowOnlyTTSFolder:
        path = defaultPath + f"/OnlyTTS/{filename}"
        path = (
            path[:251] + ".mp4"
        )  # Prevent a error by limiting the path length, do not change this.
        print_step("Rendering the Only TTS Video 🎥")

        # --- NEW: Time the TTS rendering ---
        start_time = time.time()
        tts_render_duration = None
        try:
            with ProgressFfmpeg(length, on_update_example) as progress:
                ffmpeg.output(
                    background_clip,
                    audio,
                    path,
                    f="mp4",
                    **{
                        "c:v": get_video_encoder(), # Changed from "h264" to use the helper function
                        "b:v": "20M",
                        "b:a": "192k",
                        "threads": multiprocessing.cpu_count(),
                    },
                ).overwrite_output().global_args("-progress", progress.output_file.name).run(
                    quiet=True,
                    overwrite_output=True,
                    capture_stdout=True,
                    capture_stderr=True,
                )
            end_time = time.time()
            tts_render_duration = end_time - start_time
            print_substep(f"TTS video rendered in {tts_render_duration:.2f} seconds.")
        except ffmpeg.Error as e:
            print(e.stderr.decode("utf8"))
            tts_render_duration = None
            raise
        # --- END NEW ---

        old_percentage = pbar.n
        pbar.update(100 - old_percentage)

        # --- NEW: Save the TTS video with its own render time (modify filename to avoid dupes) ---
        tts_filename = filename + "_TTS.mp4"  # Or whatever naming convention you want
        save_data(subreddit, tts_filename, title + " (TTS Only)", idx, background_config["video"][2], render_duration=tts_render_duration)
        # --- END NEW ---

    pbar.close()
    print_step("Removing temporary files 🗑")
    cleanups = cleanup(reddit_id)
    print_substep(f"Removed {cleanups} temporary files 🗑")
    print_step("Done! 🎉 The video is in the results folder 📁")

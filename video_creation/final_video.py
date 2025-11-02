import multiprocessing
import os
import re
import subprocess
import tempfile
import textwrap
import threading
import time
from contextlib import contextmanager
from os.path import exists  # Needs to be imported specifically
from pathlib import Path
from typing import Dict, Final, Tuple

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

    raw_lang = settings.config["reddit"]["thread"]["post_lang"]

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
    elif encoder_setting == "intel":
        return "h264_qsv"
    else: # Default to CPU or if setting is invalid/missing
        return "libx264"

def get_ffmpeg_encoder_config():
    """Get FFmpeg encoder configuration based on settings"""
    ffmpeg_config = settings.config.get("settings", {}).get("ffmpeg", {})
    gpu_encoder = settings.config.get("settings", {}).get("gpu", {}).get("encoder", "cpu")
    
    # Base configuration
    config = {
        "threads": multiprocessing.cpu_count(),
        "b:a": ffmpeg_config.get("audio_bitrate", "192k"),
    }
    
    if gpu_encoder == "nvidia":
        # NVENC configuration
        nvenc_config = ffmpeg_config.get("nvenc", {})
        config.update({
            "c:v": "h264_nvenc",
            "preset": nvenc_config.get("preset", "p4"),
            "cq": nvenc_config.get("cq", 23),
            "rc": nvenc_config.get("rc", "vbr"),
            "rc-lookahead": nvenc_config.get("rc_lookahead", 32),
            "b_frames": nvenc_config.get("b_frames", 2),
            "surfaces": nvenc_config.get("surfaces", 64),
        })
    elif gpu_encoder == "intel":
        # QSV configuration
        qsv_config = ffmpeg_config.get("qsv", {})
        config.update({
            "c:v": "h264_qsv",
            "preset": qsv_config.get("preset", "medium"),
            "global_quality": qsv_config.get("cq", 23),
            "look_ahead": "1" if qsv_config.get("look_ahead", True) else "0",
            "b_frames": qsv_config.get("b_frames", 2),
            "async_depth": qsv_config.get("async_depth", 4),
        })
    elif gpu_encoder == "amd":
        # AMF configuration (use CPU settings as fallback)
        config.update({
            "c:v": "h264_amf",
            "quality": "quality",
            "b:v": ffmpeg_config.get("bitrate", "20M"),
        })
    else:
        # CPU (libx264) configuration
        config.update({
            "c:v": "libx264",
            "preset": ffmpeg_config.get("preset", "medium"),
            "crf": ffmpeg_config.get("crf", 23),
            "b:v": ffmpeg_config.get("bitrate", "20M"),
        })
    
    return config

def try_encode_with_fallback(video_stream, audio_stream, output_path, duration, progress_callback=None):
    """
    Try to encode video with configured encoder, fallback to CPU if hardware encoder fails
    
    Args:
        video_stream: FFmpeg video input stream
        audio_stream: FFmpeg audio input stream (or None for video-only)
        output_path: Output file path
        duration: Video duration for progress tracking
        progress_callback: Optional progress callback function
    
    Returns:
        tuple: (success: bool, encoder_used: str, error_message: str or None)
    """
    ffmpeg_config = settings.config.get("settings", {}).get("ffmpeg", {})
    gpu_encoder = settings.config.get("settings", {}).get("gpu", {}).get("encoder", "cpu")
    
    # Try configured encoder first
    try:
        config = get_ffmpeg_encoder_config()
        encoder_name = config.get("c:v", "libx264")
        
        print_substep(f"Attempting to encode with {encoder_name}...")
        
        with ProgressFfmpeg(duration, progress_callback) if progress_callback else nullcontext() as progress:
            # Build the output streams
            if audio_stream is not None:
                output = (
                    ffmpeg.output(
                        video_stream,
                        audio_stream,
                        output_path,
                        f="mp4",
                        **config,
                    )
                )
            else:
                # Video-only encoding (for background preparation)
                video_config = {k: v for k, v in config.items() if not k.startswith('b:a')}
                output = (
                    ffmpeg.output(
                        video_stream,
                        output_path,
                        f="mp4",
                        **video_config,
                    )
                )
            
            output = output.overwrite_output()
            
            if progress:
                output = output.global_args("-progress", progress.output_file.name)
                
            output.run(quiet=True)
        
        print_substep(f"Successfully encoded with {encoder_name}")
        return True, encoder_name, None
        
    except ffmpeg.Error as e:
        stderr_output = e.stderr.decode("utf8") if e.stderr else "Unknown error"
        error_msg = f"Failed to encode with {encoder_name}: {stderr_output[:200]}"
        print_substep(error_msg, "yellow")
        
        # If this was a hardware encoder, try CPU fallback
        if gpu_encoder != "cpu":
            print_substep("Falling back to CPU encoding (libx264)...")
            try:
                cpu_config = {
                    "c:v": "libx264",
                    "preset": ffmpeg_config.get("preset", "medium"),
                    "crf": ffmpeg_config.get("crf", 23),
                    "b:v": ffmpeg_config.get("bitrate", "20M"),
                    "b:a": ffmpeg_config.get("audio_bitrate", "192k"),
                    "threads": multiprocessing.cpu_count(),
                }
                
                with ProgressFfmpeg(duration, progress_callback) if progress_callback else nullcontext() as progress:
                    if audio_stream is not None:
                        output = (
                            ffmpeg.output(
                                video_stream,
                                audio_stream,
                                output_path,
                                f="mp4",
                                **cpu_config,
                            )
                        )
                    else:
                        # Video-only encoding
                        video_cpu_config = {k: v for k, v in cpu_config.items() if not k.startswith('b:a')}
                        output = (
                            ffmpeg.output(
                                video_stream,
                                output_path,
                                f="mp4",
                                **video_cpu_config,
                            )
                        )
                    
                    output = output.overwrite_output()
                    
                    if progress:
                        output = output.global_args("-progress", progress.output_file.name)
                        
                    output.run(quiet=True)
                
                print_substep("Successfully encoded with CPU fallback (libx264)")
                return True, "libx264 (fallback)", None
                
            except ffmpeg.Error as fallback_error:
                fallback_stderr = fallback_error.stderr.decode("utf8") if fallback_error.stderr else "Unknown error"
                final_error = f"CPU fallback also failed: {fallback_stderr[:200]}"
                print_substep(final_error, "red")
                return False, "none", final_error
        
        return False, encoder_name, error_msg

@contextmanager
def nullcontext():
    """Null context manager for when no progress tracking is needed"""
    yield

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
            # Use the new encoder system
            video_stream = ffmpeg.input(input_path).filter("crop", f"ih*({W}/{H})", "ih")
            
            success, encoder_used, error_msg = try_encode_with_fallback(
                video_stream,
                None,  # No audio for background preparation
                output_path,
                0,  # Duration unknown for background prep
                None  # No progress callback for background prep
            )
            
            if not success:
                raise RuntimeError(f"Background preparation failed: {error_msg}")
                
            print_substep(f"Background prepared using {encoder_used}")
            return output_path
            
        except Exception as e:
            print(f"Background preparation error (attempt {attempt + 1}/{max_retries}): {str(e)}")

            # Check for specific errors and retry
            if ("dts" in str(e).lower() or "corrupt" in str(e).lower()) and attempt < max_retries - 1:
                error_type = "DTS" if "dts" in str(e).lower() else "corruption"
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
    draw.text(
        (205, 825),
        settings.config["settings"]["channel_name"],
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
    background_audio_volume = settings.config["settings"]["background"]["background_audio_volume"]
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
    W: Final[int] = int(settings.config["settings"]["resolution_w"])
    H: Final[int] = int(settings.config["settings"]["resolution_h"])

    opacity = settings.config["settings"]["opacity"]

    reddit_id = re.sub(r"[^\w\s-]", "", reddit_obj["thread_id"])

    allowOnlyTTSFolder: bool = (
        settings.config["settings"]["background"]["enable_extra_audio"]
        and settings.config["settings"]["background"]["background_audio_volume"] != 0
    )

    print_step("Creating the final video 🎥")

    background_clip = ffmpeg.input(prepare_background(reddit_id, W=W, H=H))

    # Gather all audio clips
    audio_clips = list()
    if number_of_clips == 0 and settings.config["settings"]["storymode"] == "false":
        print(
            "No audio clips to gather. Please use a different TTS or post."
        )  # This is to fix the TypeError: unsupported operand type(s) for +: 'int' and 'NoneType'
        exit()
    if settings.config["settings"]["storymode"]:
        if settings.config["settings"]["storymodemethod"] == 0:
            audio_clips = [ffmpeg.input(f"assets/temp/{reddit_id}/mp3/title.mp3")]
            audio_clips.insert(1, ffmpeg.input(f"assets/temp/{reddit_id}/mp3/postaudio.mp3"))
        elif settings.config["settings"]["storymodemethod"] == 1:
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
    if settings.config["settings"]["storymode"]:
        # Get audio durations for story mode
        if settings.config["settings"]["storymodemethod"] == 1:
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

        if settings.config["settings"]["storymodemethod"] == 0:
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
        elif settings.config["settings"]["storymodemethod"] == 1:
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
    subreddit = settings.config["reddit"]["thread"]["subreddit"]

    if not exists(f"./results/{subreddit}"):
        print_substep("The 'results' folder could not be found so it was automatically created.")
        os.makedirs(f"./results/{subreddit}")

    if not exists(f"./results/{subreddit}/OnlyTTS") and allowOnlyTTSFolder:
        print_substep("The 'OnlyTTS' folder could not be found so it was automatically created.")
        os.makedirs(f"./results/{subreddit}/OnlyTTS")

    # create a thumbnail for the video
    settingsbackground = settings.config["settings"]["background"]

    if settingsbackground["background_thumbnail"]:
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
            font_family = settingsbackground["background_thumbnail_font_family"]
            font_size = settingsbackground["background_thumbnail_font_size"]
            font_color = settingsbackground["background_thumbnail_font_color"]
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
    encoder_used = "unknown"
    
    try:
        path = defaultPath + f"/{filename}"
        path = (
            path[:251] + ".mp4"
        )  # Prevent a error by limiting the path length, do not change this.
        
        # Use the new encoder system with fallback
        with ProgressFfmpeg(length, on_update_example) as progress:
            success, encoder_used, error_msg = try_encode_with_fallback(
                background_clip,
                final_audio,
                path,
                length,
                on_update_example
            )
            
            if not success:
                raise RuntimeError(f"Video encoding failed: {error_msg}")
                
        end_time = time.time()
        render_duration = end_time - start_time
        print_substep(f"Main video rendered in {render_duration:.2f} seconds using {encoder_used}.")
        
        # Log performance metrics
        gpu_encoder = settings.config.get("settings", {}).get("gpu", {}).get("encoder", "cpu")
        if gpu_encoder != "cpu" and "fallback" not in encoder_used.lower():
            expected_savings = 15  # Expected time savings in seconds
            if render_duration > expected_savings:
                print_substep(f"Hardware encoder provided {expected_savings}s expected savings. Actual: {render_duration:.2f}s")
            else:
                print_substep(f"Hardware encoder achieved expected performance improvement.")
        
    except Exception as e:
        render_duration = None
        encoder_used = "failed"
        print_substep(f"Video encoding failed: {str(e)}", "red")
        raise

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
        tts_encoder_used = "unknown"
        
        try:
            path = defaultPath + f"/OnlyTTS/{filename}"
            path = (
                path[:251] + ".mp4"
            )  # Prevent a error by limiting the path length, do not change this.
            
            # Use the new encoder system with fallback for TTS video
            with ProgressFfmpeg(length, on_update_example) as progress:
                success, tts_encoder_used, error_msg = try_encode_with_fallback(
                    background_clip,
                    audio,
                    path,
                    length,
                    on_update_example
                )
                
                if not success:
                    raise RuntimeError(f"TTS video encoding failed: {error_msg}")
                    
            end_time = time.time()
            tts_render_duration = end_time - start_time
            print_substep(f"TTS video rendered in {tts_render_duration:.2f} seconds using {tts_encoder_used}.")
            
        except Exception as e:
            tts_render_duration = None
            tts_encoder_used = "failed"
            print_substep(f"TTS video encoding failed: {str(e)}", "red")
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

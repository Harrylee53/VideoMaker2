# TTS/engine_wrapper.py
import os
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Tuple, List
from dataclasses import dataclass
import sys  # Added import for sys
import numpy as np
import translators
from moviepy.audio.AudioClip import AudioClip
from moviepy.audio.fx.volumex import volumex
from moviepy.editor import AudioFileClip
from rich.progress import track
from utils import settings
from utils.console import print_step, print_substep
from utils.voice import sanitize_text
from video_creation.voices import save_text_to_mp3

DEFAULT_MAX_LENGTH: int = 50  # Video length variable, edit this on your own risk.
THREAD_POOL_SIZE: int = 4  # Number of concurrent TTS jobs

# Thread-safe lock for logging
_print_lock = threading.Lock()


def get_tts_engine(voice_choice: str, reddit_object: dict) -> 'TTSEngine':
    """
    Get the appropriate TTS engine based on voice choice.
    
    Args:
        voice_choice: The selected TTS engine (e.g., 'piper', 'googletranslate', etc.)
        reddit_object: Reddit object containing thread data
        
    Returns:
        TTSEngine instance configured for the selected voice
    """
    from TTS import GoogleTranslate, StreamlabsPolly, AWSPolly, TikTok, ElevenLabs, PyTTSX
    from TTS.piper import Piper
    
    # Import PiperTTS from the wrapper module
    try:
        PiperTTS_class = Piper.PiperTTS
    except ImportError:
        PiperTTS_class = None
    
    tts_classes = {
        "googletranslate": GoogleTranslate,
        "streamlabspolly": StreamlabsPolly,
        "awspolly": AWSPolly,
        "tiktok": TikTok,
        "elevenlabs": ElevenLabs,
        "pyttsx": PyTTSX,
        "piper": PiperTTS_class,
    }
    
    voice_choice = voice_choice.lower()
    tts_class = tts_classes.get(voice_choice)
    
    if not tts_class:
        raise ValueError(f"Invalid voice choice: {voice_choice}")
    
    # Initialize TTS module based on voice choice
    if voice_choice.lower() == "streamlabspolly":  # Use lowercase for comparison
        tts_module = tts_class()  # StreamlabsPolly doesn't expect reddit_obj
        tts_module.voice = settings.get_tts_settings().get("streamlabs_polly_voice")
    elif voice_choice == "awspolly":
        tts_module = tts_class()  # AWSPolly typically doesn't expect reddit_obj
        tts_module.voice = settings.get_tts_settings().get("aws_polly_voice")
    elif voice_choice == "tiktok":
        tts_module = tts_class(
            settings.get_tts_settings().get("tiktok_sessionid"),
            settings.get_tts_settings().get("tiktok_voice"),
        )
    elif voice_choice == "elevenlabs":
        tts_module = tts_class(
            settings.get_tts_settings().get("elevenlabs_api_key"),
            settings.get_tts_settings().get("elevenlabs_voice_name"),
        )
    elif voice_choice.lower() == "piper":
        # For Piper, we need to handle it specially since it might not be available
        if PiperTTS_class is not None:
            tts_settings = settings.get_tts_settings()
            piper_config = {
                "piper_model": tts_settings.get("piper_model", "models/en_US-amy-medium.onnx"),
                "piper_executable": tts_settings.get("piper_executable", "piper"),
            }
            tts_module = PiperTTS_class(piper_config)
        else:
            # Fallback to GoogleTranslate if Piper is not available
            tts_module = GoogleTranslate(reddit_object)
    else:  # Default to GoogleTranslate
        tts_module = GoogleTranslate(reddit_object)
    
    print(f"Initialized tts_module: {type(tts_module)}")  # Debug
    
    from .engine import TTSEngine
    return TTSEngine(tts_module, reddit_object, path="assets/temp/", max_length=DEFAULT_MAX_LENGTH)


class TTSEngine:
    """
    Thread-safe TTS engine wrapper.
    """
    
    def __init__(
        self,
        tts_module,
        reddit_object: dict,
        path: str = "assets/temp/",
        max_length: int = DEFAULT_MAX_LENGTH,
        last_clip_length: int = 0,
    ):
        self.tts_module = tts_module
        self.reddit_object = reddit_object
        self.redditid = re.sub(r"[^\w\s-]", "", reddit_object["thread_id"])
        self.path = path + self.redditid + "/mp3"
        self.max_length = max_length
        self.length = 0
        self.last_clip_length = last_clip_length
        # Debug print using safe_print
        self.safe_print(f"TTSEngine initialized with tts_module type: {type(self.tts_module)}")
    
    def add_periods(self):
        """Add periods to comments to improve TTS flow."""
        for comment in self.reddit_object["comments"]:
            regex_urls = r"((http|https)\:\/\/)?[a-zA-Z0-9\.\/\?\:@\-_=#]+\.([a-zA-Z]){2,6}([a-zA-Z0-9\.\&\/\?\:@\-_=#])*"
            comment["comment_body"] = re.sub(regex_urls, "", comment["comment_body"])
            if not comment["comment_body"].endswith("."):
                comment["comment_body"] += "."
    
    def safe_print(self, *args, **kwargs):
        """Prints text safely, handling potential UnicodeEncodeErrors (e.g., emojis on Windows)."""
        with _print_lock:
            try:
                print(*args, **kwargs)
            except UnicodeEncodeError:
                # Fallback: encode to stdout's encoding, ignoring errors, then decode back
                sep = kwargs.get('sep', ' ')
                end = kwargs.get('end', '\n')
                # Convert all args to strings first
                str_args = [str(arg) for arg in args]
                combined_text = sep.join(str_args) + end
                encoding = sys.stdout.encoding or "utf-8"
                safe_text = combined_text.encode(encoding, errors='ignore').decode(encoding)
                # Print the safe text directly to avoid recursion
                print(safe_text, end='')
    
    def _build_tts_jobs(self) -> List[dict]:
        """Build a deterministic list of TTS jobs"""
        jobs: List[dict] = []
        output_dir = Path(self.path)
        app_settings = settings.get_app_settings()
        
        def add_job(filename: str, text: str, job_type: str) -> None:
            jobs.append(
                {
                    "index": len(jobs),
                    "filename": filename,
                    "filepath": output_dir / f"{filename}.mp3",
                    "text": text,
                    "type": job_type,
                }
            )
        
        # Add title job
        add_job("title", process_text(self.reddit_object["thread_title"]), "title")
        
        if app_settings.get("storymode", False):
            # Process story mode content
            for idx, post_text in enumerate(self.reddit_object["thread_post"]):
                add_job(f"postaudio_{idx}", process_text(post_text), "story")
        else:
            # Process comments
            for idx, comment in enumerate(self.reddit_object["comments"]):
                add_job(f"comment_{idx}", process_text(comment["comment_body"]), "comment")
        
        return jobs
    
    def run(self) -> Tuple[int, int]:
        """Execute all TTS jobs and return statistics."""
        if not self.tts_module:
            self.safe_print("TTS module not available")
            return 0, 0
        
        jobs = self._build_tts_jobs()
        
        # Execute TTS jobs with retry logic and thread pool
        def execute_job(job: dict) -> dict:
            filename = job["filename"]
            text = job["text"]
            filepath = str(job["filepath"])
            
            self.safe_print(f"Generating TTS for {filename} (attempt {job.get('attempt', 1)}/{len(jobs)})")
            
            retry_attempts = 3
            last_error = None
            
            for attempt in range(retry_attempts):
                try:
                    # Call TTS module
                    self.tts_module.run(
                        text=text,
                        filepath=filepath,
                        random_voice=settings.get_tts_settings().get("random_voice", False),
                    )
                    
                    # Verify file was created and get duration
                    if not os.path.exists(filepath):
                        raise FileNotFoundError(f"TTS output file not created: {filepath}")
                    
                    if os.path.getsize(filepath) == 0:
                        raise ValueError(f"TTS output file is empty: {filepath}")
                    
                    # Get duration
                    clip = AudioFileClip(filepath)
                    duration = clip.duration
                    clip.close()
                    
                    self.safe_print(f"Successfully generated {filename} ({duration:.2f}s)")
                    
                    return {
                        "success": True,
                        "filename": filename,
                        "filepath": filepath,
                        "duration": duration,
                        "index": job["index"],
                        "job": job,
                        "skipped": False,
                    }
                except Exception as e:
                    last_error = str(e)
                    self.safe_print(f"Error generating TTS for {filename}: {e}")
                    
                    if attempt == retry_attempts - 1:
                        # Last attempt failed, return failure
                        return {
                            "success": False,
                            "filename": filename,
                            "filepath": filepath,
                            "duration": 0,
                            "index": job["index"],
                            "job": job,
                            "skipped": False,
                            "error": last_error,
                        }
            
            # If all attempts failed, return failure with last error
            return {
                "success": False,
                "filename": filename,
                "filepath": filepath,
                "duration": 0,
                "index": job["index"],
                "job": job,
                "skipped": False,
                "error": last_error,
            }
        
        # Execute jobs in parallel using thread pool
        with ThreadPoolExecutor(max_workers=THREAD_POOL_SIZE) as executor:
            futures = [executor.submit(execute_job, job) for job in jobs]
            
            results = [future.result() for future in as_completed(futures)]
        
        # Calculate statistics
        total_duration = 0
        successful_count = 0
        
        for result in results:
            if result.get("success", False):
                successful_count += 1
            else:
                total_duration += result.get("duration", 0)
        
        return successful_count, total_duration


def save_text_to_mp3(reddit_obj) -> Tuple[int, int]:
    """Saves text to MP3 files."""
    from video_creation.voices import TTSEngine
    
    tts_settings = settings.get_tts_settings()
    voice_choice = tts_settings.get("voice_choice")
    print(f"Debug: Loaded voice_choice: {voice_choice}")  # Debug
    
    # Get the appropriate TTS engine
    tts_engine = get_tts_engine(voice_choice, reddit_obj)
    
    # Run the TTS engine
    length, number_of_comments = tts_engine.run()
    
    # Round up length
    length = math.ceil(length)
    
    return length, number_of_comments
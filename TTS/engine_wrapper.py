# TTS/engine_wrapper.py
import os
import re
import time
import threading
import hashlib
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Tuple, List
from dataclasses import dataclass
import sys  # Added import for sys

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

import numpy as np
from moviepy.audio.AudioClip import AudioClip
from moviepy.audio.fx.volumex import volumex
from moviepy.editor import AudioFileClip

from utils import settings
from utils.console import thread_safe_track as track, print_step, print_substep
from utils.voice import sanitize_text

DEFAULT_MAX_LENGTH: int = 50  # Video length variable, edit this on your own risk.

# Thread-safe lock for logging
_print_lock = threading.Lock()

_TTS_CACHE_VERSION = 1
_SENSITIVE_SETTING_MARKERS = ("secret", "token", "password", "session", "credential", "key")

class TTSEngine:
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
                # Join args like print does (implicitly or via sep)
                sep = kwargs.get('sep', ' ')
                end = kwargs.get('end', '\n')
                # Convert all args to strings first
                str_args = [str(arg) for arg in args]
                combined_text = sep.join(str_args) + end
                encoding = sys.stdout.encoding or "utf-8"
                safe_text = combined_text.encode(encoding, errors='ignore').decode(encoding)
                # Print the safe text directly to avoid recursion
                print(safe_text, end='')  # Use end='' because \n is already in safe_text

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

    def _tts_cache_path(self, job: dict, tts_settings: dict) -> Path | None:
        """Return a content-addressed cache path for deterministic speech."""
        if tts_settings.get("random_voice", False):
            return None

        public_settings = {
            str(key): value
            for key, value in tts_settings.items()
            if isinstance(value, (str, int, float, bool, type(None)))
            and not any(marker in str(key).lower() for marker in _SENSITIVE_SETTING_MARKERS)
            and key not in {"parallel_synthesis", "max_workers", "retry_attempts", "silence_duration"}
        }
        reddit_thread = settings.get_reddit_settings().get("thread", {})
        identity = {
            "version": _TTS_CACHE_VERSION,
            "engine": f"{type(self.tts_module).__module__}.{type(self.tts_module).__qualname__}",
            "language": reddit_thread.get("post_lang"),
            "settings": public_settings,
            "text": job["text"],
        }
        digest = hashlib.sha256(
            json.dumps(identity, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()
        cache_root = Path(
            os.getenv("VIDEOMAKER2_TTS_CACHE", str(Path.cwd() / "data" / "cache" / "tts"))
        )
        return cache_root / digest[:2] / f"{digest}.mp3"

    def _restore_cached_audio(self, cache_path: Path | None, output_path: Path) -> bool:
        if cache_path is None or not cache_path.is_file() or cache_path.stat().st_size <= 0:
            return False
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = output_path.with_name(f".{output_path.name}.{threading.get_ident()}.tmp")
        try:
            shutil.copyfile(cache_path, temporary)
            os.replace(temporary, output_path)
            return True
        except OSError:
            temporary.unlink(missing_ok=True)
            return False

    def _store_cached_audio(self, source_path: Path, cache_path: Path | None) -> None:
        if cache_path is None or not source_path.is_file() or source_path.stat().st_size <= 0:
            return
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_name = None
        try:
            with tempfile.NamedTemporaryFile(
                prefix=f".{cache_path.stem}.", suffix=".tmp", dir=cache_path.parent, delete=False
            ) as temporary:
                temporary_name = temporary.name
            shutil.copyfile(source_path, temporary_name)
            os.replace(temporary_name, cache_path)
        except OSError:
            if temporary_name:
                Path(temporary_name).unlink(missing_ok=True)

    def _execute_tts_job(self, job: dict, retry_attempts: int) -> dict:
        """Execute a single TTS job with retry logic"""
        filename = job["filename"]
        text = job["text"]
        filepath = str(job["filepath"])
        tts_settings = settings.get_tts_settings()
        
        if not text.strip():
            self.safe_print(f"Skipping empty text for {filename}")
            return {
                "success": True,
                "filename": filename,
                "filepath": filepath,
                "duration": 0,
                "index": job["index"],
                "job": job,
                "skipped": True,
            }

        cache_path = self._tts_cache_path(job, tts_settings)
        if self._restore_cached_audio(cache_path, Path(filepath)):
            try:
                clip = AudioFileClip(filepath)
                duration = clip.duration
                clip.close()
                self.safe_print(f"TTS cache hit for {filename} ({duration:.2f}s)")
                return {
                    "success": True,
                    "filename": filename,
                    "filepath": filepath,
                    "duration": duration,
                    "index": job["index"],
                    "job": job,
                    "skipped": False,
                    "cached": True,
                }
            except Exception:
                Path(filepath).unlink(missing_ok=True)
                if cache_path is not None:
                    cache_path.unlink(missing_ok=True)
        
        last_error = None
        for attempt in range(retry_attempts):
            try:
                self.safe_print(f"Generating TTS for {filename} (attempt {attempt + 1}/{retry_attempts})")
                
                # Call TTS module
                self.tts_module.run(
                    text=text,
                    filepath=filepath,
                    random_voice=tts_settings.get("random_voice", False),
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
                self._store_cached_audio(Path(filepath), cache_path)
                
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
                last_error = e
                self.safe_print(f"Error in TTS for {filename} (attempt {attempt + 1}/{retry_attempts}): {e}")
                
                # Clean up partial file
                if os.path.exists(filepath):
                    try:
                        os.unlink(filepath)
                    except OSError:
                        pass
                
                if attempt < retry_attempts - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    self.safe_print(f"Retrying {filename} in {wait_time}s...")
                    time.sleep(wait_time)
        
        # All retries failed
        return {
            "success": False,
            "filename": filename,
            "filepath": filepath,
            "error": str(last_error),
            "index": job["index"],
            "job": job
        }

    def _run_parallel(self, jobs: List[dict]) -> Tuple[float, int, List[dict]]:
        """Execute TTS jobs in parallel using ThreadPoolExecutor"""
        tts_settings = settings.get_tts_settings()
        max_workers = tts_settings.get("max_workers", 4)
        retry_attempts = tts_settings.get("retry_attempts", 3)
        is_story_mode = settings.get_app_settings().get("storymode", False)

        self.safe_print(f"Starting parallel TTS synthesis with {max_workers} workers...")

        results: List[dict] = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_job = {
                executor.submit(self._execute_tts_job, job, retry_attempts): job
                for job in jobs
            }

            for future in as_completed(future_to_job):
                result = future.result()
                results.append(result)

        results.sort(key=lambda x: x["index"])

        failed_jobs = [r for r in results if not r["success"]]
        if failed_jobs:
            error_messages = [f"{r['filename']}: {r.get('error', 'Unknown error')}" for r in failed_jobs]
            raise RuntimeError("TTS jobs failed:\n" + "\n".join(error_messages))

        processed_results: List[dict] = []
        total_length = 0.0
        for result in results:
            if result.get("skipped"):
                continue
            processed_results.append(result)
            total_length += result["duration"]
            if not is_story_mode and result["job"]["type"] == "comment" and total_length > self.max_length:
                self.safe_print_substep(f"Video is longer than {self.max_length} seconds, cutting off!")
                break

        processed_indices = {res["index"] for res in processed_results}
        for res in results:
            if res.get("skipped") or not res["success"]:
                continue
            if res["index"] not in processed_indices:
                filepath = res["filepath"]
                if os.path.exists(filepath):
                    try:
                        os.unlink(filepath)
                    except OSError as error:
                        self.safe_print(f"Warning: Failed to remove unused TTS file {filepath}: {error}")

        self.length = total_length
        self.last_clip_length = processed_results[-1]["duration"] if processed_results else 0

        content_count = sum(1 for res in processed_results if res["job"]["type"] != "title")

        return total_length, content_count, processed_results

    def _run_sequential(self, jobs: List[dict]) -> Tuple[float, int, List[dict]]:
        """Execute TTS jobs sequentially (legacy behavior)"""
        tts_settings = settings.get_tts_settings()
        is_story_mode = settings.get_app_settings().get("storymode", False)
        length = 0.0
        content_count = 0
        processed_results: List[dict] = []

        for job in jobs:
            try:
                result = self._execute_tts_job(job, tts_settings.get("retry_attempts", 3))
                if not result["success"]:
                    raise RuntimeError(result.get("error", "TTS generation failed"))
                if result.get("skipped"):
                    continue
                duration = result["duration"]

                self.last_clip_length = duration
                self.length += duration
                length += duration

                processed_results.append(result)

                if job["type"] != "title":
                    content_count += 1

                if not is_story_mode and job["type"] == "comment" and self.length > self.max_length:
                    self.safe_print_substep(f"Video is longer than {self.max_length} seconds, cutting off!")
                    break

            except Exception as e:
                self.safe_print(f"Error in TTS for {job['filename']}: {e}")
                self.last_clip_length = 0
                self.length = 0
                raise

        return length, content_count, processed_results

    def run(self) -> Tuple[int, int]:
        Path(self.path).mkdir(parents=True, exist_ok=True)
        self.safe_print("Saving Text to MP3 files...")
        
        # Get TTS settings
        tts_settings = settings.get_tts_settings()
        is_story_mode = settings.get_app_settings().get("storymode", False)
        if not is_story_mode:
            self.create_silence_mp3()
        
        # Check if parallel synthesis is enabled and supported
        parallel_enabled = tts_settings.get("parallel_synthesis", False)
        supports_parallel = getattr(self.tts_module, "supports_parallel", False)
        
        # Build deterministic list of TTS jobs
        jobs = self._build_tts_jobs()
        
        job_results: List[dict] = []

        # Execute jobs
        try:
            if parallel_enabled and supports_parallel:
                self.safe_print("Using parallel TTS synthesis...")
                length, content_count, job_results = self._run_parallel(jobs)
            else:
                if parallel_enabled and not supports_parallel:
                    self.safe_print(f"Warning: Parallel synthesis requested but not supported by {type(self.tts_module).__name__}, using sequential mode")
                length, content_count, job_results = self._run_sequential(jobs)
        except Exception as e:
            self.safe_print(f"Error during TTS synthesis: {e}")
            # If parallel fails, try sequential as fallback
            if parallel_enabled and supports_parallel:
                self.safe_print("Parallel synthesis failed, falling back to sequential mode...")
                length, content_count, job_results = self._run_sequential(jobs)
            else:
                raise
        
        self.safe_print_substep("Saved Text to MP3 files successfully.", style="bold green")
        audio_files = [result["filename"] for result in job_results]
        split_files = []
        # Story mode consumes the named postaudio files directly. Creating a
        # second numbered copy with FFmpeg and deleting it immediately was
        # pure overhead (one FFmpeg process per story segment).
        if tts_settings.get("silence_duration", 0) > 0 and not is_story_mode:
            # Perform concatenation for each identified file
            for i, audio_base in enumerate(audio_files):
                input_mp3 = f"{self.path}/{audio_base}.mp3"
                # Output filename changed from {i}.mp3 to {audio_base}_with_silence.mp3 for clarity,
                # but if final_video.py relies on {i}.mp3, revert this change or adjust final_video.py.
                # Keeping {i}.mp3 for now to match potential downstream expectations.
                output_mp3 = f"{self.path}/{i}.mp3"
                list_file = f"{self.path}/list.txt"

                self.safe_print(f"Concatenating {input_mp3} with silence.mp3 to {output_mp3}") # Debug using safe_print

                if not os.path.exists(input_mp3):
                    self.safe_print(f"Input MP3 {input_mp3} not found, skipping concatenation")
                    continue
                if not os.path.exists(f"{self.path}/silence.mp3"):
                    self.safe_print(f"Silence MP3 {self.path}/silence.mp3 not found, skipping concatenation")
                    continue

                # Use relative paths in list.txt for ffmpeg concat demuxer
                try:
                    with open(list_file, "w", encoding="utf-8") as f:
                        f.write(f"file '{audio_base}.mp3'\n") # Relative path within the mp3 directory
                        f.write(f"file 'silence.mp3'\n")      # Relative path within the mp3 directory

                    # Improved FFmpeg command with DTS error handling and retries
                    max_retries = 3
                    concatenation_success = False

                    for attempt in range(max_retries):
                        try:
                            if attempt == 0:
                                # First attempt: normalize audio format to prevent DTS issues
                                # Use aformat filter to ensure consistent sample format, rate, and channels
                                cmd = f'ffmpeg -nostdin -f concat -y -hide_banner -loglevel error -safe 0 -i "{list_file}" -af "aformat=sample_fmts=s16:sample_rates=44100:channel_layouts=stereo" -c:a libmp3lame -b:a 192k "{output_mp3}"'
                            elif attempt == 1:
                                # Second attempt with DTS error handling flags
                                cmd = f'ffmpeg -nostdin -f concat -y -hide_banner -loglevel error -safe 0 -fflags +discardcorrupt+igndts -avoid_negative_ts make_zero -i "{list_file}" -af "aformat=sample_fmts=s16:sample_rates=44100:channel_layouts=stereo" -c:a libmp3lame -b:a 192k "{output_mp3}"'
                            else:
                                # Third attempt with re-encoding to AAC (more robust)
                                cmd = f'ffmpeg -nostdin -f concat -y -hide_banner -loglevel error -safe 0 -fflags +discardcorrupt+igndts -avoid_negative_ts make_zero -i "{list_file}" -af "aformat=sample_fmts=s16:sample_rates=44100:channel_layouts=stereo" -c:a aac -b:a 192k "{output_mp3}"'

                            self.safe_print(f"FFmpeg concatenation (attempt {attempt + 1}/{max_retries}): {output_mp3}")
                            result = os.system(cmd)

                            if result == 0:
                                # Validate the output file was created and is valid
                                if os.path.exists(output_mp3) and os.path.getsize(output_mp3) > 0:
                                    split_files.append(output_mp3)
                                    concatenation_success = True
                                    self.safe_print(f"Successfully concatenated {output_mp3} (attempt {attempt + 1})")
                                    break
                                else:
                                    self.safe_print(f"Output file invalid after concatenation attempt {attempt + 1}")
                            else:
                                error_msg = f"FFmpeg concatenation failed attempt {attempt + 1}, error code: {result}"
                                if attempt < max_retries - 1:
                                    self.safe_print(f"{error_msg}, retrying...")
                                    import time
                                    time.sleep(1)  # Brief pause before retry
                                else:
                                    self.safe_print(error_msg)

                        except Exception as attempt_error:
                            self.safe_print(f"Exception during concatenation attempt {attempt + 1}: {attempt_error}")
                            if attempt == max_retries - 1:
                                raise attempt_error

                    if not concatenation_success:
                        self.safe_print(f"All FFmpeg concatenation attempts failed for {output_mp3}")
                        # Skip this file but don't crash the entire process

                except IOError as e:
                     self.safe_print(f"IOError writing list.txt for {output_mp3}: {e}")
                except Exception as e:
                     self.safe_print(f"Unexpected error during concatenation setup for {output_mp3}: {e}")
                finally:
                    # Attempt to clean up the temporary list.txt even if ffmpeg failed
                    if os.path.exists(list_file):
                         try:
                             os.unlink(list_file)
                         except OSError as e:
                             self.safe_print(f"Warning: Could not delete temporary list.txt: {e}")

        # --- Cleanup temporary concatenated files ---
        # This cleanup targets the {i}.mp3 files created by concatenation above.
        # Rebuild the list of {i}.mp3 files that were likely created:
        temp_concatenated_files = []
        # Use the same logic as the loop above to determine which {i}.mp3 files were created
        audio_files_for_cleanup = []
        temp_idx_for_cleanup = 0 # Need a separate index for cleanup logic if it differs

        if tts_settings.get("silence_duration", 0) > 0 and not is_story_mode:
             temp_concatenated_files = [f"{self.path}/{i}.mp3" for i in range(len(audio_files))]

        try:
            for file_path in temp_concatenated_files: # Use the list built for cleanup
                if os.path.exists(file_path):
                    os.unlink(file_path)
                    self.safe_print(f"Deleted temporary concatenated file: {file_path}") # Debug using safe_print
                else:
                    # self.safe_print(f"File not found for deletion (might be okay): {file_path}") # Less verbose
                    pass
            # The list.txt is deleted inside the loop now, so no need to delete it here again.
        except OSError as e:
            self.safe_print(f"OSError during temporary file deletion: {e}")
        except Exception as e:
             self.safe_print(f"Unexpected error during temporary file deletion: {e}")

        # Return final values
        return length, content_count

    def call_tts(self, filename: str, text: str):
        if not text.strip():  # Check for empty text
            self.safe_print_substep(f"Skipping empty text for {filename}", style="bold yellow")
            self.last_clip_length = 0
            return
        tts_settings = settings.get_tts_settings()
        try:
            # Debug print using safe_print
            self.safe_print(f"Calling tts_module.run with text: '{text}', filepath: {self.path}/{filename}.mp3")
            duration = self.tts_module.run(
                text=text,
                filepath=f"{self.path}/{filename}.mp3",
                random_voice=tts_settings.get("random_voice", False),
            )
            clip = AudioFileClip(f"{self.path}/{filename}.mp3")
            self.last_clip_length = clip.duration
            self.length += clip.duration
            clip.close()
        except Exception as e:
            self.safe_print(f"Error in TTS for {filename}: {e}")
            self.last_clip_length = 0
            self.length = 0
            raise

    def create_silence_mp3(self):
        tts_settings = settings.get_tts_settings()
        silence_duration = tts_settings.get("silence_duration", 0)
        # Ensure silence_duration is valid
        if silence_duration <= 0:
             self.safe_print("Silence duration is 0 or negative, skipping silence.mp3 creation.")
             return
        try:
            silence = AudioClip(
                make_frame=lambda t: np.sin(440 * 2 * np.pi * t), # 440Hz sine wave (A4 note), but volume will be 0
                duration=silence_duration,
                fps=44100,
            )
            # Apply volume 0 using volumex to ensure true silence
            silence = volumex(silence, 0)
            silence_filepath = f"{self.path}/silence.mp3"
            silence.write_audiofile(silence_filepath, fps=44100, verbose=False, logger=None)
            self.safe_print(f"Created silence.mp3 at {silence_filepath}")
        except Exception as e:
             self.safe_print(f"Error creating silence.mp3: {e}")
             # Handle error appropriately, maybe raise if critical

    def safe_print_substep(self, text: str, style: str = ""):
        """Safely prints a substep message, handling potential UnicodeEncodeErrors."""
        try:
            print_substep(text, style=style)
        except UnicodeEncodeError:
            # Remove emoji shortcodes (e.g., :thumbsup:) and print plain text
            clean_text = re.sub(r':\w+:', '', text)
            print(clean_text) # Fallback to plain print if print_substep fails

def process_text(text: str, clean: bool = True):
    # Debug print using safe_print
    # print(f"Input text to process_text: '{text}'") # Removed per user request in conversation history
    reddit_settings = settings.get_reddit_settings()
    lang = reddit_settings.get("thread", {}).get("post_lang")
    lang_map = {
        "en-US": "en",
        "en-UK": "en",
        "en-AU": "en",
        "fr-CA": "fr",
        "pt-PT": "pt",
        "zh-CN": "zh-cn",
        "zh-TW": "zh-tw",
    }
    trans_lang = lang_map.get(lang, lang)
    new_text = sanitize_text(text) if clean else text
    if lang and trans_lang != "en":
        # Debug print using safe_print
        # print_substep("Translating Text...") # Removed per user request in conversation history
        try:
            # Import lazily because the third-party package performs network
            # discovery during import on some versions.
            import translators
            translated_text = translators.translate_text(text, translator="google", to_language=trans_lang)
            new_text = sanitize_text(translated_text)
        except Exception as e:
             # Debug print using safe_print
             # print_substep(f"Translation error: {e}. Using original text.") # Removed per user request
             new_text = sanitize_text(text) # Fallback to sanitized original

    # Debug print using safe_print
    # print(f"Output text from process_text: '{new_text}'") # Removed per user request in conversation history
    return new_text

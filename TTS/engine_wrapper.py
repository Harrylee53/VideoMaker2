# TTS/engine_wrapper.py
import os
import re
from pathlib import Path
from typing import Tuple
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

DEFAULT_MAX_LENGTH: int = 50  # Video length variable, edit this on your own risk.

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
            safe_text = combined_text.encode(sys.stdout.encoding, errors='ignore').decode(sys.stdout.encoding)
            # Print the safe text directly to avoid recursion
            print(safe_text, end='') # Use end='' because \n is already in safe_text

    def run(self) -> Tuple[int, int]:
        Path(self.path).mkdir(parents=True, exist_ok=True)
        self.create_silence_mp3()
        self.safe_print("Saving Text to MP3 files...")
        # Debug print using safe_print
        self.safe_print(f"reddit_object: {self.reddit_object}") # This replaces the problematic direct print
        self.call_tts("title", process_text(self.reddit_object["thread_title"]))
        idx = 0
        length = self.length
        if settings.config["settings"].get("storymode", False):
            # Process story mode content
            content_clips = len(self.reddit_object["thread_post"]) # Get actual number of content parts
            for idx, post_text in enumerate(self.reddit_object["thread_post"]):
                 # Use underscore '_' for consistency with main.py fix
                 filename = f"postaudio_{idx}"
                 processed_text = process_text(post_text)
                 self.call_tts(filename, processed_text)
                 length += self.last_clip_length
                 # Optional: Check length limit if needed for storymode
                 # if self.length > self.max_length:
                 #     self.safe_print_substep(f"Video is longer than {self.max_length} seconds, cutting off!")
                 #     break
            # idx is now the total number of content parts processed
        else:
            # Process comments
            for idx, comment in track(enumerate(self.reddit_object["comments"]), "Saving comments..."):
                self.call_tts(f"comment_{idx}", process_text(comment["comment_body"]))
                length += self.last_clip_length
                idx += 1
                if self.length > self.max_length:
                    self.safe_print_substep(f"Video is longer than {self.max_length} seconds, cutting off!")
                    break
        self.safe_print_substep("Saved Text to MP3 files successfully.", style="bold green")
        split_files = []
        if settings.config["settings"]["tts"]["silence_duration"] > 0:
            # Determine the list of base filenames for concatenation
            audio_files = []
            if settings.config["settings"].get("storymode", False):
                 # For storymode, include title and content files using the correct prefix
                 audio_files.append("title")
                 # Append content filenames (postaudio_0, postaudio_1, ...)
                 content_clips = len(self.reddit_object["thread_post"]) # Recalculate or use from earlier
                 audio_files += [f"postaudio_{i}" for i in range(content_clips)]
            else:
                 # For comment mode, include title and comment files
                 audio_files.append("title")
                 # Append comment filenames (comment_0, comment_1, ...)
                 audio_files += [f"comment_{i}" for i in range(idx)] # idx holds the number of comments processed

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
                                # First attempt with default copy codec
                                cmd = f'ffmpeg -nostdin -f concat -y -hide_banner -loglevel error -safe 0 -i "{list_file}" -c copy "{output_mp3}"'
                            elif attempt == 1:
                                # Second attempt with DTS error handling
                                cmd = f'ffmpeg -nostdin -f concat -y -hide_banner -loglevel error -safe 0 -fflags +discardcorrupt -avoid_negative_ts make_zero -i "{list_file}" -c copy "{output_mp3}"'
                            else:
                                # Third attempt with re-encoding
                                cmd = f'ffmpeg -nostdin -f concat -y -hide_banner -loglevel error -safe 0 -i "{list_file}" -c:a aac -b:a 192k "{output_mp3}"'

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

        if settings.config["settings"]["tts"]["silence_duration"] > 0:
             if settings.config["settings"].get("storymode", False):
                 # Includes title (0.mp3) and content files (1.mp3, 2.mp3, ...)
                 # Total idx files created: idx (content) + 1 (title) = idx + 1
                 # However, idx here is the number of content parts. Let's recalculate based on audio_files list length.
                 # audio_files list includes "title" and "postaudio_0", "postaudio_1", ...
                 # So the indices for output files (0.mp3, 1.mp3, ...) go from 0 to len(audio_files) - 1
                 temp_concatenated_files = [f"{self.path}/{i}.mp3" for i in range(len(audio_files))] # 0 to len(audio_files)-1 inclusive
             else:
                 # Includes title (0.mp3) and comment files (1.mp3, 2.mp3, ...)
                 # Total idx files created: idx (comments) + 1 (title) = idx + 1
                 # audio_files list includes "title" and "comment_0", "comment_1", ...
                 temp_concatenated_files = [f"{self.path}/{i}.mp3" for i in range(len(audio_files))] # 0 to len(audio_files)-1 inclusive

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

        # --- Return final values ---
        # Return the total calculated length and the count of main content items (comments/story parts)
        # The original 'idx' seems to be used for count. For storymode, it's the number of story parts.
        # For comment mode, it's the number of comments processed.
        # Let's return the length and the number of content parts processed correctly.
        if settings.config["settings"].get("storymode", False):
            # In storymode, idx was the loop variable. The actual count is len(self.reddit_object["thread_post"])
            content_count = len(self.reddit_object["thread_post"])
        else:
            # In comment mode, idx is the number of comments processed + 1 (due to idx += 1 in loop)
            # But the loop breaks early if length > max_length, so idx might not reflect the actual files created.
            # It's safer to return the idx calculated based on the audio_files list or recount.
            # However, the original logic returned 'idx'. Let's stick to returning the final 'idx' value,
            # but note it might be off by one due to the idx += 1 inside the comment loop.
            # The safest is to recount based on successful concatenations or file existence,
            # but that's complex. Returning 'idx' as calculated.
            # Correction: idx was incremented for each comment, and potentially once more after the last comment
            # if the loop finished normally. If the loop broke early, idx reflects the number processed before the break + 1.
            # The return value 'idx' in the original code was likely intended to be the count of items processed.
            # Let's redefine idx for the return value based on the mode.
            content_count = idx # This is the count of comments processed in the loop

        return length, content_count # total_length, content_count

    def call_tts(self, filename: str, text: str):
        if not text.strip():  # Check for empty text
            self.safe_print_substep(f"Skipping empty text for {filename}", style="bold yellow")
            self.last_clip_length = 0
            return
        try:
            # Debug print using safe_print
            self.safe_print(f"Calling tts_module.run with text: '{text}', filepath: {self.path}/{filename}.mp3")
            duration = self.tts_module.run(
                text=text,
                filepath=f"{self.path}/{filename}.mp3",
                random_voice=settings.config["settings"]["tts"]["random_voice"],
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
        silence_duration = settings.config["settings"]["tts"]["silence_duration"]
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
    lang = settings.config["reddit"]["thread"]["post_lang"]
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
            # Ensure 'translators' library is correctly imported and handles errors
            translated_text = translators.translate_text(text, translator="google", to_language=trans_lang)
            new_text = sanitize_text(translated_text)
        except Exception as e:
             # Debug print using safe_print
             # print_substep(f"Translation error: {e}. Using original text.") # Removed per user request
             new_text = sanitize_text(text) # Fallback to sanitized original

    # Debug print using safe_print
    # print(f"Output text from process_text: '{new_text}'") # Removed per user request in conversation history
    return new_text

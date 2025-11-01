# TTS/pyttsx.py

import random
import pyttsx3
from utils import settings
import subprocess
import os

class PyTTSX:
    def __init__(self):
        self.max_chars = 5000
        self.voices = []

    def run(
        self,
        text: str,
        filepath: str,
        random_voice=False,
    ):
        voice_id = settings.config["settings"]["tts"]["python_voice"]
        voice_num = settings.config["settings"]["tts"]["py_voice_num"]
        
        # Use default values if config is not set properly
        if voice_id == "" or voice_num == "":
            voice_id = 1
            print("Warning: pyttsx voice settings not found, using defaults.")
        else:
            voice_id = int(voice_id)
            voice_num = int(voice_num)
        
        # This logic populates a list for the random_voice option
        self.voices = list(range(voice_num))

        if random_voice and self.voices:
            voice_id = self.randomvoice()

        temp_wav_path = filepath.replace('.mp3', '.wav')
        try:
            engine = pyttsx3.init()
            voices = engine.getProperty("voices")

            # Ensure the selected voice_id is valid
            if voice_id >= len(voices):
                print(f"Warning: voice_id '{voice_id}' is invalid. Max is {len(voices) - 1}. Defaulting to voice 0.")
                voice_id = 0

            engine.setProperty("voice", voices[voice_id].id)

            # 1. Save as a temporary WAV file
            engine.save_to_file(text, temp_wav_path)
            engine.runAndWait()
            
            # Ensure the engine is stopped
            engine.stop()

            # 2. Convert the WAV to MP3 using FFmpeg
            if os.path.exists(temp_wav_path):
                subprocess.run(
                    ['ffmpeg', '-y', '-i', temp_wav_path, '-acodec', 'libmp3lame', '-q:a', '2', filepath],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
            else:
                raise FileNotFoundError(f"pyttsx3 failed to create the temporary file: {temp_wav_path}")

        except Exception as e:
            print(f"An error occurred in PyTTSX TTS generation: {e}")

        finally:
            # 3. Clean up the temporary WAV file
            if os.path.exists(temp_wav_path):
                os.remove(temp_wav_path)


    def randomvoice(self):
        return random.choice(self.voices)
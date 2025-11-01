import os
import re
from pathlib import Path

from TTS import GoogleTranslate, StreamlabsPolly, AWSPolly, TikTok, ElevenLabs, PyTTSX, PiperTTS
from utils import settings
from utils.console import print_step, print_substep
from TTS.engine_wrapper import TTSEngine

def save_text_to_mp3(reddit_obj):
    """Saves text to MP3 files.

    Args:
        reddit_obj: The Reddit object containing thread title, post, and comments.
    Returns:
        Tuple[int, int]: The length of the saved audio and the number of comments.
    """
    voice_choice = settings.config["settings"]["tts"]["voice_choice"]
    print(f"Debug: Loaded voice_choice: {voice_choice}")  # Debug

    tts_classes = {
        "googletranslate": GoogleTranslate,
        "StreamlabsPolly": StreamlabsPolly,
        "AWSPolly": AWSPolly,
        "TikTok": TikTok,
        "ElevenLabs": ElevenLabs,
        "PyTTSX": PyTTSX,
        "PiperTTS": PiperTTS,
    }
    tts_class = tts_classes.get(voice_choice.lower()) # Convert voice_choice to lowercase for case-insensitive matching
    if not tts_class:
        raise ValueError(f"Invalid voice choice: {voice_choice}")

    # Initialize TTS module based on voice choice
    if voice_choice.lower() == "streamlabspolly": # Use lowercase for comparison
        tts_module = tts_class()  # StreamlabsPolly doesn't expect reddit_obj
        tts_module.voice = settings.config["settings"]["tts"]["streamlabs_polly_voice"]
    elif voice_choice == "AWSPolly":
        tts_module = tts_class()  # AWSPolly typically doesn't expect reddit_obj
        tts_module.voice = settings.config["settings"]["tts"]["aws_polly_voice"]
    elif voice_choice == "TikTok":
        tts_module = tts_class(
            settings.config["settings"]["tts"]["tiktok_sessionid"],
            settings.config["settings"]["tts"]["tiktok_voice"],
        )
    elif voice_choice == "ElevenLabs":
        tts_module = tts_class(
            settings.config["settings"]["tts"]["elevenlabs_api_key"],
            settings.config["settings"]["tts"]["elevenlabs_voice_name"],
        )
    elif voice_choice == "PyTTSX":
        tts_module = tts_class()
    elif voice_choice.lower() == "PiperTTS".lower():
        tts_module = tts_class()  # PiperTTS doesn't expect reddit_obj
    else:  # GoogleTranslate
        tts_module = tts_class(reddit_obj)  # GoogleTranslate expects reddit_obj

    print(f"Initialized tts_module: {type(tts_module)}")  # Debug
    length, number_of_comments = TTSEngine(
        tts_module=tts_module,
        reddit_object=reddit_obj,
        path=f"assets/temp/",
    ).run()
    return length, number_of_comments

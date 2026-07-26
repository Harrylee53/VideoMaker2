import os
import re
from pathlib import Path

from TTS import (
    AWSPolly,
    EdgeTTS,
    ElevenLabs,
    GoogleTranslate,
    PiperTTS,
    PyTTSX,
    StreamlabsPolly,
    SupertonicTTS,
    TikTok,
)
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
    tts_settings = settings.get_tts_settings()
    voice_choice = str(tts_settings.get("voice_choice", "edge-tts")).strip().lower()
    print(f"Debug: Loaded voice_choice: {voice_choice}")  # Debug

    tts_classes = {
        "googletranslate": GoogleTranslate,
        "streamlabspolly": StreamlabsPolly,
        "awspolly": AWSPolly,
        "tiktok": TikTok,
        "elevenlabs": ElevenLabs,
        "pyttsx": PyTTSX,
        "piper": PiperTTS,
        "pipertts": PiperTTS,
        "edge": EdgeTTS,
        "edge-tts": EdgeTTS,
        "edgetts": EdgeTTS,
        "supertonic": SupertonicTTS,
        "supertonic-tts": SupertonicTTS,
    }
    tts_class = tts_classes.get(voice_choice)
    if not tts_class:
        raise ValueError(f"Invalid voice choice: {voice_choice}")

    # Initialize TTS module based on voice choice
    if voice_choice == "streamlabspolly":
        tts_module = tts_class()  # StreamlabsPolly doesn't expect reddit_obj
        tts_module.voice = tts_settings.get("streamlabs_polly_voice")
    elif voice_choice == "awspolly":
        tts_module = tts_class()  # AWSPolly typically doesn't expect reddit_obj
        tts_module.voice = tts_settings.get("aws_polly_voice")
    elif voice_choice == "tiktok":
        tts_module = tts_class(
            tts_settings.get("tiktok_sessionid"),
            tts_settings.get("tiktok_voice"),
        )
    elif voice_choice == "elevenlabs":
        tts_module = tts_class(
            tts_settings.get("elevenlabs_api_key"),
            tts_settings.get("elevenlabs_voice_name"),
        )
    elif voice_choice == "pyttsx":
        tts_module = tts_class()
    elif voice_choice in {"piper", "pipertts", "edge", "edge-tts", "edgetts", "supertonic", "supertonic-tts"}:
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

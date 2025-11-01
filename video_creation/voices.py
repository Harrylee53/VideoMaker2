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
    voice_choice = settings.config["settings"]["tts"].get("voice_choice")
    if not isinstance(voice_choice, str):
        raise ValueError(f"Invalid voice choice: {voice_choice}")

    voice_choice = voice_choice.strip()
    print(f"Debug: Loaded voice_choice: {voice_choice}")  # Debug

    voice_choice_key = voice_choice.lower()

    tts_classes = {
        "googletranslate": GoogleTranslate,
        "streamlabspolly": StreamlabsPolly,
        "awspolly": AWSPolly,
        "tiktok": TikTok,
        "elevenlabs": ElevenLabs,
        "pyttsx": PyTTSX,
        "pipertts": PiperTTS,
        "piper": PiperTTS,
    }
    tts_class = tts_classes.get(voice_choice_key)
    if not tts_class:
        raise ValueError(f"Invalid voice choice: {voice_choice}")

    # Initialize TTS module based on voice choice
    if voice_choice_key == "streamlabspolly":
        tts_module = tts_class()  # StreamlabsPolly doesn't expect reddit_obj
        tts_module.voice = settings.config["settings"]["tts"].get("streamlabs_polly_voice")
    elif voice_choice_key == "awspolly":
        tts_module = tts_class()  # AWSPolly typically doesn't expect reddit_obj
        tts_module.voice = settings.config["settings"]["tts"].get("aws_polly_voice")
    elif voice_choice_key == "tiktok":
        tts_module = tts_class(
            settings.config["settings"]["tts"].get("tiktok_sessionid"),
            settings.config["settings"]["tts"].get("tiktok_voice"),
        )
    elif voice_choice_key == "elevenlabs":
        tts_module = tts_class(
            settings.config["settings"]["tts"].get("elevenlabs_api_key"),
            settings.config["settings"]["tts"].get("elevenlabs_voice_name"),
        )
    elif voice_choice_key == "pyttsx":
        tts_module = tts_class()
    elif voice_choice_key in {"pipertts", "piper"}:
        tts_module = tts_class()  # PiperTTS doesn't expect reddit_obj
    else:  # GoogleTranslate or any reddit_obj dependent engine
        tts_module = tts_class(reddit_obj)  # GoogleTranslate expects reddit_obj

    print(f"Initialized tts_module: {type(tts_module)}")  # Debug
    length, number_of_comments = TTSEngine(
        tts_module=tts_module,
        reddit_object=reddit_obj,
        path=f"assets/temp/",
    ).run()
    return length, number_of_comments

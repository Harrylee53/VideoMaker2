"""Text-to-speech engines, loaded lazily to keep optional providers optional."""

from importlib import import_module


_ENGINES = {
    "GoogleTranslate": ("TTS.GTTS", "GoogleTranslate"),
    "StreamlabsPolly": ("TTS.streamlabs_polly", "StreamlabsPolly"),
    "AWSPolly": ("TTS.aws_polly", "AWSPolly"),
    "TikTok": ("TTS.TikTok", "TikTok"),
    "ElevenLabs": ("TTS.elevenlabs", "ElevenLabs"),
    "PyTTSX": ("TTS.pyttsx", "PyTTSX"),
    "PiperTTS": ("TTS.piper", "PiperTTS"),
    "EdgeTTS": ("TTS.edge_tts", "EdgeTTS"),
    "SupertonicTTS": ("TTS.supertonic", "SupertonicTTS"),
    "TTSEngine": ("TTS.engine_wrapper", "TTSEngine"),
}

__all__ = list(_ENGINES)


def __getattr__(name):
    """Import the requested provider without importing every optional SDK."""
    target = _ENGINES.get(name)
    if target is None:
        raise AttributeError(name)
    module_name, attribute_name = target
    return getattr(import_module(module_name), attribute_name)

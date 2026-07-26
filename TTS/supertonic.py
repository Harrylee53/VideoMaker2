"""Local, human-like speech synthesis using Supertonic 3."""

import random
import tempfile
from pathlib import Path

from moviepy.editor import AudioFileClip

from utils import settings
from utils.console import print_substep


SUPERTONIC_VOICES = tuple([f"M{i}" for i in range(1, 6)] + [f"F{i}" for i in range(1, 6)])


class SupertonicTTS:
    """Adapter for the optional ``supertonic`` package.

    Supertonic downloads its roughly 400 MB ONNX model on first use and then
    runs locally. The engine produces WAV audio, which is converted to the MP3
    format expected by the rest of the video pipeline.
    """

    supports_parallel = False

    def __init__(self):
        try:
            from supertonic import TTS
        except ImportError as error:
            raise ImportError(
                "Supertonic is not installed. Run: pip install supertonic==1.3.1"
            ) from error

        print_substep("Loading Supertonic (the model downloads on first use)...")
        self.tts = TTS(auto_download=True)

    def run(self, text: str, filepath: str, random_voice: bool = False) -> float:
        """Generate local speech and write an MP3 to ``filepath``."""
        tts_settings = settings.get_tts_settings()
        configured_voice = str(tts_settings.get("supertonic_voice", "F3")).upper()
        voice = random.choice(SUPERTONIC_VOICES) if random_voice else configured_voice
        if voice not in SUPERTONIC_VOICES:
            raise ValueError(
                f"Unknown Supertonic voice '{voice}'. Choose M1-M5 or F1-F5."
            )

        lang = str(tts_settings.get("tts_lang", "auto"))
        if lang == "auto":
            lang = "na"
        speed = float(tts_settings.get("supertonic_speed", 1.05))
        steps = int(tts_settings.get("supertonic_steps", 8))
        voice_style = self.tts.get_voice_style(voice_name=voice)

        print_substep(f"Generating Supertonic speech with {voice}")
        wav, duration = self.tts.synthesize(
            text,
            voice_style=voice_style,
            lang=lang,
            total_steps=steps,
            speed=speed,
        )

        output_path = Path(filepath)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temporary:
            wav_path = Path(temporary.name)
        try:
            self.tts.save_audio(wav, str(wav_path))
            clip = AudioFileClip(str(wav_path))
            try:
                clip.write_audiofile(
                    str(output_path), codec="libmp3lame", verbose=False, logger=None
                )
            finally:
                clip.close()
        finally:
            wav_path.unlink(missing_ok=True)

        try:
            return float(duration[0])
        except (IndexError, TypeError):
            return float(duration)

    def randomvoice(self) -> str:
        """Return a random built-in voice style."""
        return random.choice(SUPERTONIC_VOICES)

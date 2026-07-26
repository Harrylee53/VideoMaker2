"""
Edge TTS - Free Text-to-Speech using Microsoft Edge Online Services

This module provides FREE high-quality text-to-speech synthesis using
Microsoft Edge's online TTS service via the edge-tts library.

No API keys required - completely free to use.
Supports 100+ voices in multiple languages and accents.
"""

import asyncio
import random
import re
from pathlib import Path
from typing import Optional

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

from mutagen.mp3 import MP3
from utils import settings
from utils.console import print_substep


# Voice mappings with friendly names
EDGE_VOICES = {
    # English (US)
    "en-US-AriaNeural": "Aria (US Female)",
    "en-US-AnaNeural": "Ana (US Female Child)",
    "en-US-ChristopherNeural": "Christopher (US Male)",
    "en-US-EricNeural": "Eric (US Male)",
    "en-US-GuyNeural": "Guy (US Male)",
    "en-US-JennyNeural": "Jenny (US Female)",
    "en-US-MichelleNeural": "Michelle (US Female)",
    "en-US-RogerNeural": "Roger (US Male)",
    "en-US-SteffanNeural": "Steffan (US Male)",
    # English (UK)
    "en-GB-LibbyNeural": "Libby (UK Female)",
    "en-GB-MaisieNeural": "Maisie (UK Female Child)",
    "en-GB-RyanNeural": "Ryan (UK Male)",
    "en-GB-SoniaNeural": "Sonia (UK Female)",
    "en-GB-ThomasNeural": "Thomas (UK Male)",
    # English (Australia)
    "en-AU-NatashaNeural": "Natasha (AU Female)",
    "en-AU-WilliamNeural": "William (AU Male)",
    # English (Canada)
    "en-CA-ClaraNeural": "Clara (CA Female)",
    "en-CA-LiamNeural": "Liam (CA Male)",
    # English (India)
    "en-IN-NeerjaNeural": "Neerja (IN Female)",
    "en-IN-PrabhatNeural": "Prabhat (IN Male)",
    # Spanish
    "es-ES-ElviraNeural": "Elvira (ES Female)",
    "es-ES-AlvaroNeural": "Alvaro (ES Male)",
    "es-MX-DaliaNeural": "Dalia (MX Female)",
    "es-MX-JorgeNeural": "Jorge (MX Male)",
    "es-US-AlonsoNeural": "Alonso (US Spanish Male)",
    "es-US-PalomaNeural": "Paloma (US Spanish Female)",
    # French
    "fr-FR-DeniseNeural": "Denise (FR Female)",
    "fr-FR-EloiseNeural": "Eloise (FR Female Child)",
    "fr-FR-HenriNeural": "Henri (FR Male)",
    "fr-CA-SylvieNeural": "Sylvie (CA Female)",
    "fr-CA-AntoineNeural": "Antoine (CA Male)",
    # German
    "de-DE-KatjaNeural": "Katja (DE Female)",
    "de-DE-ConradNeural": "Conrad (DE Male)",
    # Italian
    "it-IT-ElsaNeural": "Elsa (IT Female)",
    "it-IT-DiegoNeural": "Diego (IT Male)",
    # Portuguese
    "pt-BR-FranciscaNeural": "Francisca (BR Female)",
    "pt-BR-AntonioNeural": "Antonio (BR Male)",
    "pt-PT-RaquelNeural": "Raquel (PT Female)",
    # Japanese
    "ja-JP-NanamiNeural": "Nanami (JP Female)",
    "ja-JP-KeitaNeural": "Keita (JP Male)",
    # Korean
    "ko-KR-SunHiNeural": "SunHi (KR Female)",
    "ko-KR-InJoonNeural": "InJoon (KR Male)",
    # Chinese
    "zh-CN-XiaoxiaoNeural": "Xiaoxiao (CN Female)",
    "zh-CN-YunyangNeural": "Yunyang (CN Male)",
    "zh-CN-YunxiNeural": "Yunxi (CN Male Child)",
    "zh-HK-HiuMaanNeural": "HiuMaan (HK Female)",
    "zh-TW-HsiaoChenNeural": "HsiaoChen (TW Female)",
    # Russian
    "ru-RU-SvetlanaNeural": "Svetlana (RU Female)",
    "ru-RU-DmitryNeural": "Dmitry (RU Male)",
    # Arabic
    "ar-SA-ZariyahNeural": "Zariyah (SA Female)",
    "ar-SA-HamedNeural": "Hamed (SA Male)",
    # Dutch
    "nl-NL-ColetteNeural": "Colette (NL Female)",
    "nl-NL-MaartenNeural": "Maarten (NL Male)",
    # Hindi
    "hi-IN-SwaraNeural": "Swara (IN Female)",
    "hi-IN-MadhurNeural": "Madhur (IN Male)",
    # Other popular voices
    "pl-PL-AgnieszkaNeural": "Agnieszka (PL Female)",
    "tr-TR-EmelNeural": "Emel (TR Female)",
    "sv-SE-SofieNeural": "Sofie (SE Female)",
    "id-ID-GadisNeural": "Gadis (ID Female)",
}

# Default voices by language
DEFAULT_VOICES = {
    "English": "en-US-JennyNeural",
    "English (United States)": "en-US-JennyNeural",
    "English (United Kingdom)": "en-GB-LibbyNeural",
    "Spanish": "es-ES-ElviraNeural",
    "French": "fr-FR-DeniseNeural",
    "German": "de-DE-KatjaNeural",
    "Italian": "it-IT-ElsaNeural",
    "Portuguese": "pt-BR-FranciscaNeural",
    "Japanese": "ja-JP-NanamiNeural",
    "Korean": "ko-KR-SunHiNeural",
    "Chinese (Simplified)": "zh-CN-XiaoxiaoNeural",
    "Chinese (Traditional)": "zh-TW-HsiaoChenNeural",
    "Russian": "ru-RU-SvetlanaNeural",
    "Arabic": "ar-SA-ZariyahNeural",
    "Dutch": "nl-NL-ColetteNeural",
    "Hindi": "hi-IN-SwaraNeural",
}

# English voices for random selection
ENGLISH_VOICES = [
    "en-US-AriaNeural",
    "en-US-JennyNeural",
    "en-US-MichelleNeural",
    "en-US-ChristopherNeural",
    "en-US-EricNeural",
    "en-US-GuyNeural",
    "en-GB-LibbyNeural",
    "en-GB-SoniaNeural",
    "en-GB-RyanNeural",
    "en-GB-ThomasNeural",
    "en-AU-NatashaNeural",
    "en-AU-WilliamNeural",
]


class EdgeTTS:
    """
    Microsoft Edge TTS - Free online text-to-speech.
    
    Features:
    - 100% FREE - no API keys required
    - 100+ high-quality neural voices
    - Supports multiple languages and accents
    - Streaming audio generation
    - Thread-safe for parallel processing
    """
    
    supports_parallel = True  # Edge TTS supports parallel synthesis
    
    def __init__(self, reddit_obj: dict = None):
        if not EDGE_TTS_AVAILABLE:
            raise ImportError(
                "edge-tts library not installed. "
                "Install with: pip install edge-tts"
            )
        
        self.max_chars = 5000  # Edge TTS has generous limits
        self.reddit_obj = reddit_obj
        self.voices = list(EDGE_VOICES.keys())
    
    def _get_voice(self, random_voice: bool = False) -> str:
        """Get the voice to use for synthesis."""
        if random_voice:
            return random.choice(ENGLISH_VOICES)
        
        # Get voice from config
        tts_settings = settings.get_tts_settings()
        edge_settings = settings.config.get("settings", {}).get("edge_tts", {})
        voice = tts_settings.get("edge_voice") or edge_settings.get("voice", "")
        
        if voice and voice in EDGE_VOICES:
            return voice
        
        # Try to match by language
        reddit_settings = settings.get_reddit_settings()
        post_lang = reddit_settings.get("thread", {}).get("post_lang", "English")
        
        if post_lang in DEFAULT_VOICES:
            return DEFAULT_VOICES[post_lang]
        
        # Default fallback
        return "en-US-JennyNeural"
    
    def _sanitize_text(self, text: str) -> str:
        """Sanitize text for TTS processing."""
        tts_settings = settings.get_tts_settings()
        
        if tts_settings.get("no_emojis", True):
            # Remove emojis
            emoji_pattern = re.compile(
                "["
                "\U0001F600-\U0001F64F"  # emoticons
                "\U0001F300-\U0001F5FF"  # symbols & pictographs
                "\U0001F680-\U0001F6FF"  # transport & map symbols
                "\U0001F700-\U0001F77F"  # alchemical symbols
                "\U0001F780-\U0001F7FF"  # Geometric Shapes Extended
                "\U0001F800-\U0001F8FF"  # Supplemental Arrows-C
                "\U0001F900-\U0001F9FF"  # Supplemental Symbols and Pictographs
                "\U0001FA00-\U0001FA6F"  # Chess Symbols
                "\U0001FA70-\U0001FAFF"  # Symbols and Pictographs Extended-A
                "\U00002700-\U000027BF"  # Dingbats
                "\U0001F1E6-\U0001F1FF"  # flags
                "]+",
                flags=re.UNICODE
            )
            text = emoji_pattern.sub(r'', text)
        
        # Clean up Reddit-specific formatting
        text = text.replace("r/", "r slash ")
        text = text.replace("u/", "u slash ")
        
        return text.strip()
    
    async def _generate_async(self, text: str, filepath: str, voice: str) -> float:
        """Async helper to generate TTS audio."""
        tts_settings = settings.get_tts_settings()
        edge_settings = settings.config.get("settings", {}).get("edge_tts", {})
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate=tts_settings.get("edge_rate") or edge_settings.get("rate", "+0%"),
            pitch=tts_settings.get("edge_pitch") or edge_settings.get("pitch", "+0Hz"),
            volume=tts_settings.get("edge_volume") or edge_settings.get("volume", "+0%"),
            proxy=tts_settings.get("edge_proxy") or edge_settings.get("proxy") or None,
        )
        await communicate.save(filepath)
        
        # Get audio duration
        audio = MP3(filepath)
        return audio.info.length
    
    def run(self, text: str, filepath: str, random_voice: bool = False) -> float:
        """
        Generate TTS audio using Edge TTS.
        
        Args:
            text: Text to synthesize
            filepath: Output file path (should end in .mp3)
            random_voice: Whether to use a random voice
            
        Returns:
            Duration of the generated audio in seconds
        """
        if not text.strip():
            print_substep("Skipping empty text for Edge TTS", style="bold yellow")
            return 0.0
        
        # Sanitize text
        text = self._sanitize_text(text)
        
        if not text:
            print_substep("Text became empty after sanitization", style="bold yellow")
            return 0.0
        
        # Truncate if too long
        if len(text) > self.max_chars:
            print_substep(f"Text too long ({len(text)} chars), truncating to {self.max_chars}")
            text = text[:self.max_chars]
        
        # Get voice
        voice = self._get_voice(random_voice)
        voice_name = EDGE_VOICES.get(voice, voice)
        
        print_substep(f"Generating Edge TTS: {voice_name}")
        
        try:
            # Run async generation in sync context
            duration = asyncio.run(self._generate_async(text, filepath, voice))
            print_substep(f"Edge TTS complete: {duration:.2f}s")
            return duration
            
        except Exception as e:
            print_substep(f"Edge TTS error: {e}", style="bold red")
            raise
    
    def randomvoice(self) -> str:
        """Return a random voice name."""
        return random.choice(ENGLISH_VOICES)
    
    @staticmethod
    def get_available_voices(language: str = None) -> dict:
        """
        Get list of available voices, optionally filtered by language.
        
        Args:
            language: Optional language code to filter by (e.g., 'en', 'es')
            
        Returns:
            Dictionary of voice_id -> voice_name
        """
        if language:
            return {
                k: v for k, v in EDGE_VOICES.items() 
                if k.lower().startswith(language.lower())
            }
        return EDGE_VOICES.copy()
    
    @staticmethod
    def check_availability() -> bool:
        """Check if Edge TTS is available."""
        return EDGE_TTS_AVAILABLE

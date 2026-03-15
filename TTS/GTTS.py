import random
import re
from pathlib import Path
from gtts import gTTS
from mutagen.mp3 import MP3
from utils import settings
from utils.console import print_substep

class GoogleTranslate:
    supports_parallel = True  # Google TTS is thread-safe and supports parallel synthesis
    
    def __init__(self, reddit_obj: dict):
        self.max_chars = 5000
        self.voices = []
        self.reddit_obj = reddit_obj

        # Mapping from user-friendly language names to GTTS language codes
        self.lang_map = {
            "English": "en",
            "English (United States)": "en",
            "English (United Kingdom)": "en",
            "Spanish": "es",
            "French": "fr",
            "French (Canada)": "fr",
            "German": "de",
            "Italian": "it",
            "Portuguese": "pt",
            "Portuguese (Portugal)": "pt-PT",
            "Russian": "ru",
            "Japanese": "ja",
            "Korean": "ko",
            "Chinese (Simplified)": "zh-CN",
            "Chinese (Traditional)": "zh-TW",
            "Arabic": "ar",
            "Dutch": "nl",
            "Polish": "pl",
            "Turkish": "tr",
            "Swedish": "sv",
            "Danish": "da",
            "Norwegian": "no",
            "Finnish": "fi",
            "Greek": "el",
            "Czech": "cs",
            "Hungarian": "hu",
            "Romanian": "ro",
            "Bulgarian": "bg",
            "Croatian": "hr",
            "Slovak": "sk",
            "Slovenian": "sl",
            "Estonian": "et",
            "Latvian": "lv",
            "Lithuanian": "lt",
            "Maltese": "mt",
            "Irish": "ga",
            "Welsh": "cy",
            "Basque": "eu",
            "Catalan": "ca",
            "Galician": "gl",
            "Icelandic": "is",
        }

    def run(self, text: str, filepath: str, random_voice: bool = False):
        raw_lang = settings.config["reddit"]["thread"].get("post_lang", "en")
        # Try to map the language name to a GTTS-compatible code
        lang = self.lang_map.get(raw_lang, raw_lang.lower())
        # If it's still not a valid code, default to 'en'
        if lang not in self.lang_map.values() and len(lang) > 2:
            lang = "en"  # Fallback to English

        print_substep(f"Generating TTS for {filepath} with language: {lang}")
        
        # Sanitize text (remove emojis if configured)
        if settings.config["settings"]["tts"]["no_emojis"]:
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
        
        if len(text) > self.max_chars:
            print_substep(f"Text too long for TTS, truncating: {text[:50]}...")
            text = text[:self.max_chars]
        
        try:
            tts = gTTS(
                text=text,
                lang=lang,
                tld=lang.split('-')[1].lower() if '-' in lang else "us",
                slow=False,
            )
            tts.save(filepath)
        except Exception as e:
            raise Exception(f"Failed to create/save TTS: {e}")

        try:
            return MP3(filepath).info.length
        except Exception as e:
            raise Exception(f"Failed to read audio file: {e}")

    def randomvoice(self):
        return random.choice(self.voices)

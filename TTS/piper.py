"""
Piper TTS Engine for Reddit Video Maker Bot
Implements Piper as a TTS engine compatible with the bot's engine wrapper system.
"""

import os
from pathlib import Path
import sys
from logging import getLogger

# Import the external PiperTTS class from the parent directory
# Using a relative import approach to avoid sys.path manipulation
def _import_piper_tts():
    """Import piper_tts module in a PyInstaller-safe way."""
    import importlib.util
    # Use a PyInstaller-safe method to get the base directory
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        base_dir = Path(sys._MEIPASS)
    else:
        base_dir = Path(__file__).resolve().parent.parent
    
    piper_tts_path = base_dir / 'piper_tts.py'
    spec = importlib.util.spec_from_file_location("piper_tts", str(piper_tts_path))
    piper_tts_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(piper_tts_module)
    return piper_tts_module.PiperTTS

# Lazy import to avoid issues during PyInstaller analysis
ExternalPiperTTS = None

logger = getLogger(__name__)


class Piper:
    """
    Piper TTS engine wrapper that follows the same interface as other TTS engines in the bot.
    """
    
    def __init__(self):
        """
        Initialize the Piper TTS engine.
        Load config and create ExternalPiperTTS instance once for reuse.
        """
        self.name = "piper"
        self.extension = "mp3"  # Default to MP3 format
        self.piper_tts = None  # Initialize as None to allow for lazy loading
        self._init_piper_tts()
    
    def _init_piper_tts(self):
        """
        Initialize the PiperTTS instance with configuration.
        """
        try:
            # Lazy import to avoid PyInstaller issues
            global ExternalPiperTTS
            if ExternalPiperTTS is None:
                ExternalPiperTTS = _import_piper_tts()
            
            # Get config from the settings module
            from utils import settings
            tts_config = settings.config.get("settings", {}).get("tts", {})
            
            # Prepare Piper-specific configuration
            piper_model = tts_config.get("piper_model", "models/en_US-amy-medium.onnx")
            # Ensure the model path has .onnx extension
            if piper_model and not piper_model.endswith('.onnx'):
                piper_model = f"{piper_model}.onnx"
            
            piper_config = {
                "piper_model": piper_model,
                "piper_executable": tts_config.get("piper_executable", "piper")
            }
            
            # Initialize ExternalPiperTTS with configuration
            self.piper_tts = ExternalPiperTTS(piper_config)
        
        except AttributeError:
            # Handle case where settings.config doesn't exist properly
            logger.warning("Settings config not available, using default configuration")
            piper_config = {
                "piper_model": "models/en_US-amy-medium.onnx",
                "piper_executable": "piper"
            }
            self.piper_tts = ExternalPiperTTS(piper_config)
        except Exception as e:
            logger.error("Piper TTS could not be initialized: %s", str(e))
            self.piper_tts = None
    
    def run(self, text: str, filepath: str, random_voice: bool = False):
        """
        Generate audio using Piper TTS and save to the specified filepath.
        This follows the same interface as other TTS engines in the bot.
        
        Args:
            text: Input text to convert to speech
            filepath: Path where the output audio file will be saved
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Initialize PiperTTS if it hasn't been already (lazy initialization)
            if self.piper_tts is None:
                self._init_piper_tts()
            
            if self.piper_tts is None:
                logger.error("Piper TTS could not be initialized.")
                return False
            
            if not self.piper_tts.is_available:
                logger.warning("Piper TTS is not available. Please install Piper and check the model path.")
                return False
            
            # Generate the audio using the pre-initialized instance
            # Instead of creating new instance each time, we use self.piper_tts that was created in __init__
            success = self.piper_tts.generate_audio(text, filepath)
            
            return success
            
        except Exception as e:
            logger.error("Error in Piper TTS: %s", str(e))
            return False


# For backward compatibility, also export the class as PiperTTS
# This allows existing code that imports 'PiperTTS' from this module to continue working
PiperTTS = Piper

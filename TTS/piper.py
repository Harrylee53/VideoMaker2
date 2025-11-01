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
import importlib.util
piper_tts_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'piper_tts.py')
spec = importlib.util.spec_from_file_location("piper_tts", piper_tts_path)
piper_tts_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(piper_tts_module)
ExternalPiperTTS = piper_tts_module.PiperTTS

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
            # Get config from the settings module
            from utils import settings
            tts_config = settings.config.get("settings", {}).get("tts", {})
            
            # Prepare Piper-specific configuration
            piper_config = {
                "piper_model": tts_config.get("piper_model", "models/en_US-lessac-medium.onnx"),
                "piper_executable": tts_config.get("piper_executable", "piper")
            }
            
            # Initialize ExternalPiperTTS with configuration
            self.piper_tts = ExternalPiperTTS(piper_config)
        
        except AttributeError:
            # Handle case where settings.config doesn't exist properly
            logger.warning("Settings config not available, using default configuration")
            piper_config = {
                "piper_model": "models/en_US-lessac-medium.onnx",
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
            random_voice: Ignored for Piper TTS (for interface compatibility)
            
        Returns:
            bool: True if successful, False otherwise
        """
        # Initialize PiperTTS if it hasn't been already (lazy initialization)
        if self.piper_tts is None:
            self._init_piper_tts()
        
        if self.piper_tts is None:
            error_msg = "Piper TTS could not be initialized."
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        if not self.piper_tts.is_available:
            error_msg = (
                "Piper TTS is not available. "
                "Please ensure:\n"
                "  1. Piper executable is installed (pip install piper-tts or download from GitHub)\n"
                "  2. Voice model is downloaded: python piper_voice_manager.py download en_US-lessac-medium\n"
                "  3. Model path is correct in config: piper_model = 'models/en_US-lessac-medium.onnx'\n"
                f"Current model path: {self.piper_tts.model_path}"
            )
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        # Generate the audio using the pre-initialized instance
        # Instead of creating new instance each time, we use self.piper_tts that was created in __init__
        try:
            success = self.piper_tts.generate_audio(text, filepath)
            
            if not success:
                raise RuntimeError(f"Piper TTS failed to generate audio for: {text[:50]}...")
            
            return success
            
        except Exception as e:
            logger.error("Error in Piper TTS: %s", str(e))
            raise


# For backward compatibility, also export the class as PiperTTS
# This allows existing code that imports 'PiperTTS' from this module to continue working
PiperTTS = Piper
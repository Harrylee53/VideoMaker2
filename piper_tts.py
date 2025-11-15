"""
Piper TTS Module for Reddit Video Maker Bot
Implements Piper TTS as a TTS engine option for offline voice generation.
"""

import subprocess
import os
from pathlib import Path
import tempfile
import logging
import threading
from typing import Optional, Callable

# Configure logging
logger = logging.getLogger(__name__)

# Default configuration
DEFAULT_MODELS_DIR = Path(__file__).resolve().parent / "piper" / "models"
DEFAULT_MODEL_FILENAME = "en_US-amy-medium.onnx"
DEFAULT_MODEL_PATH = DEFAULT_MODELS_DIR / DEFAULT_MODEL_FILENAME
DEFAULT_EXECUTABLE = "piper"


class PiperTTS:
    """
    Piper TTS implementation for the Reddit Video Maker Bot.
    Uses the Piper offline TTS engine to generate audio from text.
    """
    
    def __init__(self, config: Optional[dict] = None):
        """
        Initialize the Piper TTS engine.
        
        Args:
            config: Configuration dictionary containing piper settings
        """
        if config is None:
            config = {}
        
        self.model_path = self._resolve_model_path(config.get("piper_model"))
        self.executable = config.get("piper_executable", DEFAULT_EXECUTABLE)
        self.is_available = self._check_piper_availability()
        self._active_threads = []  # Track active threads for proper cleanup
        
        if self.is_available:
            logger.info(f"Piper TTS initialized with model: {self.model_path}")
        else:
            logger.warning("Piper TTS is not available. Please install Piper and check model path.")
    
    def _resolve_model_path(self, model_path_input: Optional[str]) -> Path:
        """
        Resolve model path from various input formats.
        
        Args:
            model_path_input: Model path or voice ID
            
        Returns:
            Resolved Path object
        """
        if not model_path_input:
            return DEFAULT_MODEL_PATH
        
        model_path_str = model_path_input
        
        # Check if it's an absolute or relative path
        if '/' in model_path_str or '\\' in model_path_str:
            # It's a path - just ensure it has .onnx extension
            if not model_path_str.endswith('.onnx'):
                model_path_str = f"{model_path_str}.onnx"
            return Path(model_path_str)
        
        # Otherwise, treat it as a voice ID and look in models dir
        if not model_path_str.endswith('.onnx'):
            model_path_str = f"{model_path_str}.onnx"
        
        DEFAULT_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        return DEFAULT_MODELS_DIR / model_path_str
    
    def _check_piper_availability(self) -> bool:
        """
        Check if Piper TTS is available by testing the executable and model.
        
        Returns:
            bool: True if both executable and model are available, False otherwise
        """
        try:
            # Check if Piper executable is available
            result = subprocess.run([self.executable, "--help"], 
                                  capture_output=True, text=True, timeout=10)
            piper_available = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            piper_available = False
        
        # Check if model file exists
        model_available = self.model_path.exists()
        
        return piper_available and model_available
    
    def _convert_text_to_speech(self, text: str, output_path: str) -> bool:
        """
        Convert text to speech using Piper TTS engine.
        
        Args:
            text: Input text to convert to speech
            output_path: Path where the output audio file will be saved
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Create temporary WAV file first, then convert to MP3 if needed
            output_path_obj = Path(output_path)
            if output_path_obj.suffix.lower() == '.wav':
                # If output is already WAV, use it as is
                temp_wav_path = str(output_path_obj)
            else:
                # Otherwise, create a temporary WAV file with the same stem
                temp_wav_path = str(output_path_obj.with_suffix('.wav'))
            
            # Run Piper TTS command
            cmd = [
                self.executable,
                "--model", str(self.model_path),
                "--output_file", temp_wav_path
            ]
            
            # Execute the Piper command with the text as input
            result = subprocess.run(
                cmd,
                input=text,
                capture_output=True,
                text=True,
                timeout=60  # 60-second timeout for longer texts
            )
            
            if result.returncode != 0:
                logger.error(f"Piper TTS failed: {result.stderr}")
                return False
            
            # Convert WAV to MP3 if needed (to match other TTS output format)
            if Path(output_path).suffix.lower() == '.mp3' and Path(temp_wav_path).suffix.lower() == '.wav':
                conversion_success = self._convert_wav_to_mp3(temp_wav_path, output_path)
                
                if conversion_success:
                    # Only clean up the temporary WAV file on successful conversion
                    if os.path.exists(temp_wav_path):
                        os.remove(temp_wav_path)
                else:
                    # On failure, keep the WAV file as fallback and return False
                    logger.warning(f"Failed to convert {temp_wav_path} to MP3. Keeping WAV file.")
                    return False
            else:
                # If the output path is not MP3, no conversion needed
                pass
            
            logger.info(f"Piper TTS generated audio: {output_path}")
            return True
            
        except subprocess.TimeoutExpired:
            logger.error("Piper TTS operation timed out")
            return False
        except Exception as e:
            logger.error(f"Error in Piper TTS: {str(e)}")
            return False
    
    def _convert_wav_to_mp3(self, wav_path: str, mp3_path: str) -> bool:
        """
        Convert WAV file to MP3 using ffmpeg.
        
        Args:
            wav_path: Path to input WAV file
            mp3_path: Path to output MP3 file
            
        Returns:
            bool: True if conversion was successful, False otherwise
        """
        try:
            import ffmpeg
            (
                ffmpeg
                .input(wav_path)
                .output(mp3_path, acodec='mp3', audio_bitrate='128k')
                .overwrite_output()
                .run(quiet=True)
            )
            return True
        except ImportError:
            logger.warning("ffmpeg-python not available, trying system ffmpeg")
            try:
                subprocess.run([
                    'ffmpeg', '-y', '-i', wav_path, '-acodec', 'mp3', '-b:a', '128k', mp3_path
                ], check=True, capture_output=True)
                return True
            except subprocess.CalledProcessError as e:
                logger.error(f"System ffmpeg failed to convert WAV to MP3: {e}")
                return False
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg failed to convert WAV to MP3: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during WAV to MP3 conversion: {e}")
            return False
    
    def generate_audio(self, text: str, output_file: str) -> bool:
        """
        Generate audio file from text using Piper TTS.
        
        Args:
            text: Input text to convert to speech
            output_file: Path where the output audio file will be saved
            
        Returns:
            bool: True if successful, False otherwise
        """
        if not self.is_available:
            logger.error("Piper TTS is not available. Cannot generate audio.")
            return False
        
        try:
            # Ensure the parent directory exists
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Convert the text to speech
            success = self._convert_text_to_speech(text, str(output_path))
            
            return success
        except Exception as e:
            logger.error(f"Error generating audio with Piper TTS: {e}")
            return False

    def generate_audio_async(self, text: str, output_file: str, callback: Optional[Callable[[bool], None]] = None) -> threading.Thread:
        """
        Generate audio file from text using Piper TTS asynchronously.
        
        Args:
            text: Input text to convert to speech
            output_file: Path where the output audio file will be saved
            callback: Optional callback function to call when generation is complete
            
        Returns:
            threading.Thread: The thread running the audio generation
        """
        def run_generation():
            success = self.generate_audio(text, output_file)
            if callback:
                callback(success)
            # Remove thread from active list when it completes
            try:
                self._active_threads.remove(thread)
            except ValueError:
                # Thread may have been removed already
                pass
        
        thread = threading.Thread(target=run_generation)
        self._active_threads.append(thread)
        thread.start()
        return thread

    def wait_for_all_threads(self):
        """
        Wait for all active async generation threads to complete.
        This method should be called before program exit to ensure 
        all file I/O operations finish safely.
        """
        for thread in self._active_threads[:]:  # Create a copy to avoid modification during iteration
            if thread.is_alive():
                thread.join()
        self._active_threads.clear()


def get_voices():
    """
    Get available Piper voices/models.
    This function could be extended to scan for available models in the models directory.
    
    Returns:
        list: List of available Piper voices/models
    """
    # This is a simplified version - in the future, this could scan available models
    # For now, return a default Piper voice
    return ["Piper (Offline)"]


def test_piper_tts():
    """
    Test function to verify Piper TTS functionality.
    """
    config = {
        "piper_model": "models/en_US-amy-medium.onnx",
        "piper_executable": "piper"
    }
    
    tts = PiperTTS(config)
    if tts.is_available:
        print("Piper TTS is available")
        # Test with a simple text
        import tempfile
        import os
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp_file:
            success = tts.generate_audio("This is a test of Piper TTS.", tmp_file.name)
            if success:
                print(f"Audio generated successfully: {tmp_file.name}")
            else:
                print("Failed to generate audio")
            # Test async functionality
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp_file_async:
                def callback(result):
                    print(f"Async generation completed with result: {result}")
                
                thread = tts.generate_audio_async("This is a test of async Piper TTS.", tmp_file_async.name, callback)
                print("Waiting for async generation to complete...")
                tts.wait_for_all_threads()  # Wait for all threads to complete
                print("All threads completed.")
                
            # Clean up the temporary files
            try:
                os.unlink(tmp_file.name)
            except FileNotFoundError:
                # File might have been moved or deleted by the TTS process
                pass
            
            # Also clean up the async temporary file
            try:
                os.unlink(tmp_file_async.name)
            except FileNotFoundError:
                # File might have been moved or deleted by the TTS process
                pass
    else:
        print("Piper TTS is not available")
        print("Please install Piper and check the model path")


if __name__ == "__main__":
    test_piper_tts()
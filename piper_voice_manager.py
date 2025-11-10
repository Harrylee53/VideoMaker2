"""
Piper Voice Manager for Reddit Video Maker Bot
Manages downloading, installing, and configuring Piper TTS voices.
"""

import os
import json
import urllib.request
import urllib.error
import tempfile
import threading
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Callable, Tuple
import logging
import platform
import shutil
from urllib.parse import urljoin
import requests

logger = logging.getLogger(__name__)

# Constants
PIPER_GITHUB_API = "https://api.github.com/repos/rhasspy/piper/releases/latest"
PIPER_VOICE_BASE_URL = "https://github.com/rhasspy/piper/releases/download/"
DEFAULT_MODELS_DIR = Path(__file__).parent / "piper" / "models"
# Also check in the project root for models directory
if not (Path(__file__).parent / "piper" / "models").exists():
    DEFAULT_MODELS_DIR = Path(__file__).parent / "piper" / "models"
# Also check in the project root for models directory
if not (Path(__file__).parent / "piper" / "models").exists():
    DEFAULT_MODELS_DIR = Path(__file__).parent / "models"
VOICE_MANIFEST_FILE = DEFAULT_MODELS_DIR / "voices_manifest.json"


class PiperVoiceManager:
    """
    Manages Piper TTS voices including downloading, installation, and configuration.
    """
    
    def __init__(self, models_dir: Optional[Path] = None):
        """
        Initialize the voice manager.
        
        Args:
            models_dir: Directory to store voice models (defaults to piper/models)
        """
        self.models_dir = models_dir or DEFAULT_MODELS_DIR
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.voices_manifest = {}
        self.installed_voices = {}
        self.download_progress = {}
        self._load_manifest()
        self._scan_installed_voices()
    
    def _load_manifest(self):
        """Load the voices manifest from file or fetch from GitHub."""
        try:
            if VOICE_MANIFEST_FILE.exists():
                with open(VOICE_MANIFEST_FILE, 'r') as f:
                    self.voices_manifest = json.load(f)
                logger.info(f"Loaded voices manifest from {VOICE_MANIFEST_FILE}")
            else:
                logger.info("No local manifest found, will fetch from GitHub")
                self.voices_manifest = {}
        except Exception as e:
            logger.error(f"Error loading manifest: {e}")
            self.voices_manifest = {}
    
    def _save_manifest(self):
        """Save the voices manifest to file."""
        try:
            with open(VOICE_MANIFEST_FILE, 'w') as f:
                json.dump(self.voices_manifest, f, indent=2)
            logger.info(f"Saved voices manifest to {VOICE_MANIFEST_FILE}")
        except Exception as e:
            logger.error(f"Error saving manifest: {e}")
    
    def _scan_installed_voices(self):
        """Scan the models directory for installed voices."""
        self.installed_voices = {}
        try:
            for voice_file in self.models_dir.glob("*.onnx"):
                voice_name = voice_file.stem
                # Look for corresponding JSON file
                json_file = voice_file.with_suffix('.json')
                voice_info = {
                    'name': voice_name,
                    'onnx_path': str(voice_file),
                    'json_path': str(json_file) if json_file.exists() else None,
                    'installed': True
                }
                
                # Try to get additional info from JSON file
                if json_file.exists():
                    try:
                        with open(json_file, 'r') as f:
                            voice_data = json.load(f)
                            voice_info.update({
                                'language': voice_data.get('language', {}).get('code', 'unknown'),
                                'quality': self._extract_quality_from_name(voice_name),
                                'dataset': voice_data.get('dataset', 'unknown'),
                                'audio': voice_data.get('audio', {})
                            })
                    except Exception as e:
                        logger.warning(f"Error reading voice info for {voice_name}: {e}")
                        voice_info.update({
                            'language': self._extract_language_from_name(voice_name),
                            'quality': self._extract_quality_from_name(voice_name)
                        })
                else:
                    voice_info.update({
                        'language': self._extract_language_from_name(voice_name),
                        'quality': self._extract_quality_from_name(voice_name)
                    })
                
                self.installed_voices[voice_name] = voice_info
            logger.info(f"Found {len(self.installed_voices)} installed voices")
        except Exception as e:
            logger.error(f"Error scanning installed voices: {e}")
    
    def _extract_language_from_name(self, voice_name: str) -> str:
        """Extract language code from voice name."""
        parts = voice_name.split('-')
        if len(parts) >= 2:
            return parts[0]
        return 'unknown'
    
    def _extract_quality_from_name(self, voice_name: str) -> str:
        """Extract quality level from voice name."""
        if 'high' in voice_name.lower():
            return 'high'
        elif 'medium' in voice_name.lower():
            return 'medium'
        elif 'low' in voice_name.lower():
            return 'low'
        else:
            return 'medium'  # Default assumption
    
    def fetch_manifest_async(self, callback: Optional[Callable[[bool], None]] = None):
        """
        Fetch the latest voices manifest from GitHub asynchronously.
        
        Args:
            callback: Optional callback function called when complete
        """
        def fetch_worker():
            try:
                success = self.fetch_manifest()
                if callback:
                    callback(success)
            except Exception as e:
                logger.error(f"Error in fetch_manifest_async: {e}")
                if callback:
                    callback(False)
        
        thread = threading.Thread(target=fetch_worker)
        thread.daemon = True
        thread.start()
        return thread
    
    def fetch_manifest(self) -> bool:
        """
        Fetch the latest voices manifest from GitHub.
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Get latest release info
            req = urllib.request.Request(PIPER_GITHUB_API)
            req.add_header('User-Agent', 'PiperVoiceManager/1.0')
            
            with urllib.request.urlopen(req, timeout=30) as response:
                if response.status != 200:
                    logger.error(f"GitHub API returned status {response.status}")
                    return False
                    
                release_info = json.loads(response.read().decode('utf-8'))
            
            # Get assets from the release
            assets = release_info.get('assets', [])
            voices = {}
            
            for asset in assets:
                name = asset.get('name', '')
                if name.endswith('.tar.gz') and 'voice' in name.lower():
                    # Extract voice information from filename
                    voice_info = self._parse_voice_filename(name, asset)
                    if voice_info:
                        voices[voice_info["id"]] = voice_info
            
            self.voices_manifest = {
                'version': release_info.get('tag_name', 'unknown'),
                'voices': voices,
                'last_updated': release_info.get('published_at', '')
            }
            
            self._save_manifest()
            logger.info(f"Fetched manifest with {len(voices)} voices")
            return True
            
        except urllib.error.URLError as e:
            logger.error(f"Network error fetching manifest: {e}")
            return False
        except Exception as e:
            logger.error(f"Error fetching manifest: {e}")
            return False
    
    def _parse_voice_filename(self, filename: str, asset_info: dict) -> Optional[dict]:
        """Parse voice information from filename."""
        try:
            # Handle both old and new filename formats
            # Old format: piper-voices-en_US-lessac-medium.tar.gz
            # New format: piper_en_US-lessac-medium.tar.gz
            
            parts = filename.replace('.tar.gz', '').split('-')
            
            # Check for old format with 'voices' keyword
            if 'voices' in parts:
                voices_idx = parts.index('voices')
                if voices_idx + 2 >= len(parts):
                    return None
                
                language = parts[voices_idx + 1]
                speaker = parts[voices_idx + 2]
                quality = parts[voices_idx + 3] if voices_idx + 3 < len(parts) else 'medium'
            # Check for new format without 'voices' keyword
            elif len(parts) >= 3:
                language = parts[0]
                speaker = parts[1]
                quality = parts[2] if len(parts) > 2 else 'medium'
            else:
                return None
            
            # Determine display name
            display_name = f"{speaker.replace('_', ' ').title()} ({language})"
            
            # Get file size
            size_bytes = asset_info.get('size', 0)
            size_mb = round(size_bytes / (1024 * 1024), 1)
            
            return {
                'id': f"{language}-{speaker}-{quality}",
                'filename': filename,
                'language': language,
                'speaker': speaker,
                'quality': quality,
                'display_name': display_name,
                'download_url': asset_info.get('browser_download_url', ''),
                'size_bytes': size_bytes,
                'size_mb': size_mb,
                'installed': self._is_voice_installed(f"{language}-{speaker}-{quality}")
            }
            
            # Determine display name
            display_name = f"{speaker.replace('_', ' ').title()} ({language})"
            
            # Get file size
            size_bytes = asset_info.get('size', 0)
            size_mb = round(size_bytes / (1024 * 1024), 1)
            
            return {
                'id': f"{language}-{speaker}-{quality}",
                'filename': filename,
                'language': language,
                'speaker': speaker,
                'quality': quality,
                'display_name': display_name,
                'download_url': asset_info.get('browser_download_url', ''),
                'size_bytes': size_bytes,
                'size_mb': size_mb,
                'installed': self._is_voice_installed(f"{language}-{speaker}-{quality}")
            }
        except Exception as e:
            logger.error(f"Error parsing voice filename {filename}: {e}")
            return None
    
    def _is_voice_installed(self, voice_id: str) -> bool:
        """Check if a voice is already installed."""
        return any(voice_id in name for name in self.installed_voices.keys())
    
    def get_available_voices(self, language_filter: str = "", quality_filter: str = "") -> List[dict]:
        """
        Get list of available voices with optional filtering.
        
        Args:
            language_filter: Filter by language code (e.g., 'en_US')
            quality_filter: Filter by quality ('low', 'medium', 'high')
            
        Returns:
            List of voice dictionaries
        """
        voices = []
        
        # Combine manifest voices and installed voices
        all_voices = {}
        
        # Add voices from manifest
        for voice_id, voice_info in self.voices_manifest.get('voices', {}).items():
            all_voices[voice_id] = voice_info.copy()
        
        # Add installed voices that might not be in manifest
        for voice_name, voice_info in self.installed_voices.items():
            if voice_name not in all_voices:
                all_voices[voice_name] = {
                    'id': voice_name,
                    'display_name': voice_name,
                    'language': voice_info.get('language', 'unknown'),
                    'quality': voice_info.get('quality', 'medium'),
                    'installed': True,
                    'size_mb': 0,
                    'speaker': voice_name.split('-')[1] if '-' in voice_name else voice_name
                }
        
        # Apply filters and build result
        for voice_id, voice_info in all_voices.items():
            # Check if voice is installed
            if voice_id in self.installed_voices:
                voice_info['installed'] = True
                voice_info['install_path'] = self.installed_voices[voice_id]['onnx_path']
            
            # Apply filters
            if language_filter and language_filter not in voice_info.get('language', ''):
                continue
            if quality_filter and quality_filter not in voice_info.get('quality', ''):
                continue
            
            voices.append(voice_info)
        
        # Sort by language, then by quality, then by name
        voices.sort(key=lambda x: (x.get('language', ''), x.get('quality', ''), x.get('display_name', '')))
        
        return voices
    
    def get_installed_voices(self) -> List[dict]:
        """Get list of installed voices."""
        return list(self.installed_voices.values())
    
    def download_voice_async(self, voice_id: str, progress_callback: Optional[Callable[[int, int], None]] = None, completion_callback: Optional[Callable[[bool], None]] = None) -> threading.Thread:
        """
        Download a voice asynchronously.
        
        Args:
            voice_id: ID of the voice to download
            progress_callback: Callback for progress updates (current, total)
            completion_callback: Callback for completion notification
            
        Returns:
            Thread object for the download
        """
        def download_worker():
            try:
                success = self.download_voice(voice_id, progress_callback)
                if completion_callback:
                    completion_callback(success)
            except Exception as e:
                logger.error(f"Error in download_voice_async: {e}")
                if completion_callback:
                    completion_callback(False)
        
        thread = threading.Thread(target=download_worker)
        thread.daemon = True
        thread.start()
        return thread
    
    def download_voice(self, voice_id: str, progress_callback: Optional[Callable[[int, int], None]] = None) -> bool:
        """
        Download and install a voice.
        
        Args:
            voice_id: ID of the voice to download
            progress_callback: Callback for progress updates (current, total)
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Get voice info from manifest
            voices = self.voices_manifest.get('voices', {})
            if voice_id not in voices:
                logger.error(f"Voice {voice_id} not found in manifest")
                return False
            
            voice_info = voices[voice_id]
            download_url = voice_info.get('download_url')
            if not download_url:
                logger.error(f"No download URL for voice {voice_id}")
                return False
            
            # Download the tar.gz file
            logger.info(f"Downloading voice {voice_id} from {download_url}")
            
            response = requests.get(download_url, stream=True, timeout=300)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            # Save to temporary file
            with tempfile.NamedTemporaryFile(suffix='.tar.gz', delete=False) as temp_file:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        temp_file.write(chunk)
                        downloaded += len(chunk)
                        if progress_callback and total_size > 0:
                            progress_callback(downloaded, total_size)
                
                temp_file_path = temp_file.name
            
            # Extract the archive
            logger.info(f"Extracting voice {voice_id}")
            try:
                import tarfile
                with tarfile.open(temp_file_path, 'r:gz') as tar:
                    tar.extractall(self.models_dir)
            except ImportError:
                # Fallback to system tar
                subprocess.run(['tar', '-xzf', temp_file_path, '-C', str(self.models_dir)], check=True)
            
            # Clean up temp file
            os.unlink(temp_file_path)
            
            # Update installed voices
            self._scan_installed_voices()
            
            logger.info(f"Successfully downloaded and installed voice {voice_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error downloading voice {voice_id}: {e}")
            return False
    
    def delete_voice(self, voice_id: str) -> bool:
        """
        Delete an installed voice.
        
        Args:
            voice_id: ID of the voice to delete
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Find the voice files
            voice_files = []
            for installed_name, voice_info in self.installed_voices.items():
                if voice_id in installed_name:
                    if voice_info.get('onnx_path'):
                        voice_files.append(Path(voice_info['onnx_path']))
                    if voice_info.get('json_path'):
                        voice_files.append(Path(voice_info['json_path']))
            
            # Delete the files
            for file_path in voice_files:
                if file_path.exists():
                    file_path.unlink()
                    logger.info(f"Deleted voice file: {file_path}")
            
            # Update installed voices
            self._scan_installed_voices()
            
            logger.info(f"Successfully deleted voice {voice_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting voice {voice_id}: {e}")
            return False
    
    def get_recommended_voice(self) -> Optional[str]:
        """
        Get a recommended human-like voice for new users.
        
        Returns:
            Voice ID of recommended voice or None
        """
        # Look for a good English voice
        preferred_order = [
            'en_US-lessac-medium',  # Good quality male voice
            'en_US-amy-medium',     # Good quality female voice
            'en_US-lessac-high',    # High quality male voice
            'en_US-amy-high',       # High quality female voice
        ]
        
        for voice_id in preferred_order:
            if voice_id in self.installed_voices:
                return voice_id
        
        # If preferred voices aren't installed, return any installed English voice
        for voice_name, voice_info in self.installed_voices.items():
            if voice_info.get('language', '').startswith('en'):
                return voice_name
        
        return None
    
    def preview_voice(self, voice_id: str, text: str = "Hello, this is a preview of the voice.", output_path: Optional[str] = None) -> Optional[str]:
        """
        Generate a preview audio file for a voice.
        
        Args:
            voice_id: ID of the voice to preview
            text: Text to synthesize
            output_path: Optional output path (if None, creates temp file)
            
        Returns:
            Path to generated audio file or None if failed
        """
        try:
            # Get voice info
            voice_info = None
            for installed_name, info in self.installed_voices.items():
                if voice_id in installed_name:
                    voice_info = info
                    break
            
            if not voice_info:
                logger.error(f"Voice {voice_id} not found for preview")
                return None
            
            model_path = voice_info['onnx_path']
            
            # Create output path if not provided
            if output_path is None:
                temp_dir = tempfile.gettempdir()
                output_path = os.path.join(temp_dir, f"piper_preview_{voice_id}.wav")
            
            # Get piper executable from config
            piper_executable = self._get_piper_executable()
            if not piper_executable:
                logger.error("Piper executable not found")
                return None
            
            # Generate audio
            cmd = [
                piper_executable,
                "--model", model_path,
                "--output_file", output_path
            ]
            
            result = subprocess.run(
                cmd,
                input=text,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode != 0:
                logger.error(f"Piper preview failed: {result.stderr}")
                return None
            
            if os.path.exists(output_path):
                logger.info(f"Preview generated: {output_path}")
                return output_path
            else:
                logger.error("Preview file not created")
                return None
                
        except Exception as e:
            logger.error(f"Error generating preview for {voice_id}: {e}")
            return None
    
    def play_preview(self, voice_id: str, text: str = "Hello, this is a preview of the voice.") -> bool:
        """
        Generate and play a preview of a voice.
        
        Args:
            voice_id: ID of the voice to preview
            text: Text to synthesize
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            # Generate preview
            preview_path = self.preview_voice(voice_id, text)
            if not preview_path:
                return False
            
            # Play the audio file
            if platform.system() == "Windows":
                os.startfile(preview_path)
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", preview_path], check=True)
            else:  # Linux
                subprocess.run(["xdg-open", preview_path], check=True)
            
            return True
            
        except Exception as e:
            logger.error(f"Error playing preview for {voice_id}: {e}")
            return False
    
    def _get_piper_executable(self) -> Optional[str]:
        """Get the piper executable path from config or default."""
        try:
            # Try to get from config
            config_path = Path(__file__).parent / "config.toml"
            if config_path.exists():
                import toml
                config = toml.load(config_path)
                piper_exec = config.get('settings', {}).get('tts', {}).get('piper_executable')
                if piper_exec:
                    return piper_exec
        except Exception:
            pass
        
        # Default to 'piper' in PATH
        return 'piper'
    
    def check_piper_executable(self, executable_path: str = None) -> bool:
        """
        Check if Piper executable is available.
        
        Args:
            executable_path: Path to check (if None, uses config or default)
            
        Returns:
            bool: True if executable is found and working
        """
        if executable_path is None:
            executable_path = self._get_piper_executable()
        
        try:
            result = subprocess.run([executable_path, "--help"], 
                                  capture_output=True, text=True, timeout=10)
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def get_languages(self) -> List[str]:
        """Get list of available languages."""
        languages = set()
        for voice in self.get_available_voices():
            languages.add(voice.get('language', 'unknown'))
        return sorted(list(languages))
    
    def get_qualities(self) -> List[str]:
        """Get list of available quality levels."""
        qualities = set()
        for voice in self.get_available_voices():
            qualities.add(voice.get('quality', 'medium'))
        return sorted(list(qualities))


# Singleton instance for easy access
_voice_manager_instance = None


def get_voice_manager() -> PiperVoiceManager:
    """Get the singleton voice manager instance."""
    global _voice_manager_instance
    if _voice_manager_instance is None:
        _voice_manager_instance = PiperVoiceManager()
    return _voice_manager_instance
"""
Piper Voice Manager for Reddit Video Maker Bot
Manages downloading, installing, and configuring Piper TTS voices.
"""

import os
import json
import sys
import urllib.request
import urllib.error
import tempfile
import threading
import subprocess
import datetime
from pathlib import Path
from typing import Dict, List, Optional, Callable, Tuple
import logging
import platform
import shutil
from urllib.parse import urljoin

try:
    import requests
except ImportError:  # pragma: no cover - requests is optional dependency
    requests = None

logger = logging.getLogger(__name__)

# Constants
PIPER_VOICES_JSON_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/voices.json"
PIPER_VOICE_BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"

def _get_default_models_dir():
    """Get the default models directory in a PyInstaller-safe way."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS) / "piper" / "models"
    return Path(__file__).parent / "piper" / "models"

DEFAULT_MODELS_DIR = _get_default_models_dir()
VOICE_MANIFEST_FILE = DEFAULT_MODELS_DIR / "voices_manifest.json"
REQUEST_HEADERS = {
    'User-Agent': 'PiperVoiceManager/2.0 (Reddit Video Maker Bot)'
}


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
                logger.info("No local manifest found, will fetch from Hugging Face")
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
            for voice_file in self.models_dir.glob("**/*.onnx"):
                # Voice ID is the filename without extension
                voice_id = voice_file.stem
                
                # Look for corresponding JSON file
                json_file = voice_file.with_suffix('.onnx.json')
                if not json_file.exists():
                    json_file = voice_file.with_suffix('.json')
                
                voice_info = {
                    'id': voice_id,
                    'name': voice_id.split('-')[1] if '-' in voice_id else voice_id,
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
                                'quality': self._extract_quality_from_name(voice_id),
                                'dataset': voice_data.get('dataset', 'unknown'),
                                'audio': voice_data.get('audio', {})
                            })
                    except Exception as e:
                        logger.warning(f"Error reading voice info for {voice_id}: {e}")
                        voice_info.update({
                            'language': self._extract_language_from_name(voice_id),
                            'quality': self._extract_quality_from_name(voice_id)
                        })
                else:
                    voice_info.update({
                        'language': self._extract_language_from_name(voice_id),
                        'quality': self._extract_quality_from_name(voice_id)
                    })
                
                self.installed_voices[voice_id] = voice_info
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
        Fetch the latest voices manifest from Hugging Face.
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            logger.info(f"Fetching voices manifest from {PIPER_VOICES_JSON_URL}")
            
            # Fetch the voices.json from Hugging Face
            req = urllib.request.Request(PIPER_VOICES_JSON_URL)
            req.add_header('User-Agent', 'PiperVoiceManager/1.0')
            
            with urllib.request.urlopen(req, timeout=30) as response:
                if response.status != 200:
                    logger.error(f"Hugging Face API returned status {response.status}")
                    return False
                    
                voices_data = json.loads(response.read().decode('utf-8'))
            
            # Parse voice data from voices.json
            voices = {}
            
            for voice_key, voice_data in voices_data.items():
                voice_info = self._parse_voice_data(voice_key, voice_data)
                if voice_info:
                    voices[voice_info["id"]] = voice_info
            
            self.voices_manifest = {
                'version': 'latest',
                'voices': voices,
                'last_updated': datetime.datetime.now().isoformat()
            }
            
            self._save_manifest()
            logger.info(f"Fetched manifest with {len(voices)} voices from Hugging Face")
            return True
            
        except urllib.error.URLError as e:
            logger.error(f"Network error fetching manifest: {e}")
            return False
        except Exception as e:
            logger.error(f"Error fetching manifest: {e}", exc_info=True)
            return False
    
    def _parse_voice_data(self, voice_key: str, voice_data: dict) -> Optional[dict]:
        """Parse voice information from Hugging Face voices.json entry."""
        try:
            # Extract basic info
            voice_id = voice_key
            name = voice_data.get('name', '')
            language_info = voice_data.get('language', {})
            language_code = language_info.get('code', 'unknown')
            language_name = language_info.get('name_english', language_code)
            country = language_info.get('country_english', '')
            quality = voice_data.get('quality', 'medium')
            num_speakers = voice_data.get('num_speakers', 1)
            
            # Get file information
            files = voice_data.get('files', {})
            onnx_file = None
            json_file = None
            total_size = 0
            
            for file_path, file_info in files.items():
                if file_path.endswith('.onnx'):
                    onnx_file = file_path
                    total_size += file_info.get('size_bytes', 0)
                elif file_path.endswith('.onnx.json'):
                    json_file = file_path
                    total_size += file_info.get('size_bytes', 0)
            
            if not onnx_file:
                logger.warning(f"No ONNX file found for voice {voice_id}")
                return None
            
            # Determine display name
            display_name = f"{name.replace('_', ' ').title()}"
            if country:
                display_name += f" ({language_name}, {country})"
            else:
                display_name += f" ({language_name})"
            
            # Calculate size in MB
            size_mb = round(total_size / (1024 * 1024), 1)
            
            # Build download URLs
            download_urls = {}
            if onnx_file:
                download_urls['onnx'] = f"{PIPER_VOICE_BASE_URL}{onnx_file}"
            if json_file:
                download_urls['json'] = f"{PIPER_VOICE_BASE_URL}{json_file}"
            
            return {
                'id': voice_id,
                'name': name,
                'language': language_code,
                'language_name': language_name,
                'country': country,
                'quality': quality,
                'num_speakers': num_speakers,
                'display_name': display_name,
                'onnx_file': onnx_file,
                'json_file': json_file,
                'download_urls': download_urls,
                'files_metadata': files,
                'size_bytes': total_size,
                'size_mb': size_mb,
                'installed': self._is_voice_installed(voice_id)
            }
        except Exception as e:
            logger.error(f"Error parsing voice data for {voice_key}: {e}", exc_info=True)
            return None
    
    def _parse_voice_filename(self, filename: str, asset_info: dict) -> Optional[dict]:
        """Parse voice information from filename. (Legacy - kept for compatibility)"""
        try:
            # Example filename: piper-voices-en_US-lessac-medium.tar.gz
            parts = filename.replace('.tar.gz', '').split('-')
            
            if len(parts) < 4 or 'voices' not in parts:
                return None
            
            # Find the 'voices' index
            voices_idx = parts.index('voices')
            if voices_idx + 2 >= len(parts):
                return None
            
            language = parts[voices_idx + 1]
            speaker = parts[voices_idx + 2]
            quality = parts[voices_idx + 3] if voices_idx + 3 < len(parts) else 'medium'
            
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
        return voice_id in self.installed_voices
    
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
        Download and install a voice from Hugging Face.
        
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
            download_urls = voice_info.get('download_urls', {})
            onnx_file = voice_info.get('onnx_file')
            json_file = voice_info.get('json_file')
            total_size = int(voice_info.get('size_bytes', 0))
            downloaded = 0
            
            if not onnx_file:
                logger.error(f"No ONNX file specified for voice {voice_id}")
                return False
            
            if not download_urls:
                # Fallback to legacy tarball download if manifest is outdated
                logger.info("Manifest entry missing download_urls; falling back to legacy download method")
                return self._download_voice_legacy(voice_id, voice_info, progress_callback)
            
            # Download ONNX model file
            onnx_url = download_urls.get('onnx') or urljoin(PIPER_VOICE_BASE_URL, onnx_file)
            logger.info(f"Downloading voice {voice_id} model from {onnx_url}")
            
            # Determine local file path - keep flat structure for simplicity
            onnx_filename = Path(onnx_file).name
            local_onnx_path = self.models_dir / onnx_filename
            
            # Use requests if available, otherwise urllib
            if requests:
                with requests.get(onnx_url, stream=True, timeout=300, headers=REQUEST_HEADERS) as model_response:
                    model_response.raise_for_status()
                    
                    with open(local_onnx_path, 'wb') as f:
                        for chunk in model_response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                                downloaded += len(chunk)
                                if progress_callback and total_size > 0:
                                    progress_callback(min(downloaded, total_size), total_size)
            else:
                # Fallback to urllib
                req = urllib.request.Request(onnx_url, headers=REQUEST_HEADERS)
                with urllib.request.urlopen(req, timeout=300) as response:
                    with open(local_onnx_path, 'wb') as f:
                        while True:
                            chunk = response.read(8192)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback and total_size > 0:
                                progress_callback(min(downloaded, total_size), total_size)
            
            logger.info(f"Downloaded ONNX file to {local_onnx_path}")
            
            # Download JSON config file if specified
            if json_file and download_urls.get('json'):
                json_url = download_urls.get('json')
                logger.info(f"Downloading config file from {json_url}")
                
                try:
                    json_filename = Path(json_file).name
                    local_json_path = self.models_dir / json_filename
                    
                    if requests:
                        json_response = requests.get(json_url, stream=True, timeout=120, headers=REQUEST_HEADERS)
                        json_response.raise_for_status()
                        
                        with open(local_json_path, 'wb') as f:
                            for chunk in json_response.iter_content(chunk_size=4096):
                                if chunk:
                                    f.write(chunk)
                                    downloaded += len(chunk)
                                    if progress_callback and total_size > 0:
                                        progress_callback(min(downloaded, total_size), total_size)
                    else:
                        # Fallback to urllib
                        req = urllib.request.Request(json_url, headers=REQUEST_HEADERS)
                        with urllib.request.urlopen(req, timeout=120) as response:
                            with open(local_json_path, 'wb') as f:
                                while True:
                                    chunk = response.read(4096)
                                    if not chunk:
                                        break
                                    f.write(chunk)
                                    downloaded += len(chunk)
                                    if progress_callback and total_size > 0:
                                        progress_callback(min(downloaded, total_size), total_size)
                    
                    logger.info(f"Downloaded config file to {local_json_path}")
                except Exception as e:
                    logger.warning(f"Failed to download config file for {voice_id}: {e}")
            
            # Ensure progress hits 100%
            if progress_callback and total_size > 0:
                progress_callback(total_size, total_size)
            
            # Update installed voices
            self._scan_installed_voices()
            
            logger.info(f"Successfully downloaded and installed voice {voice_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error downloading voice {voice_id}: {e}", exc_info=True)
            return False
    
    def _download_voice_legacy(self, voice_id: str, voice_info: dict, progress_callback: Optional[Callable[[int, int], None]] = None) -> bool:
        """Fallback downloader for legacy tarball voice packages."""
        download_url = voice_info.get('download_url')
        if not download_url:
            logger.error(f"No download URL available for legacy voice {voice_id}")
            return False
        
        logger.info(f"Legacy download: fetching {voice_id} from {download_url}")
        try:
            downloaded = 0
            temp_file_path = None
            
            with tempfile.NamedTemporaryFile(suffix='.tar.gz', delete=False) as temp_file:
                temp_file_path = temp_file.name
                
                if requests:
                    response = requests.get(download_url, stream=True, timeout=300, headers=REQUEST_HEADERS)
                    response.raise_for_status()
                    total_size = int(response.headers.get('content-length', 0))
                    
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            temp_file.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback and total_size > 0:
                                progress_callback(min(downloaded, total_size), total_size)
                else:
                    req = urllib.request.Request(download_url, headers=REQUEST_HEADERS)
                    with urllib.request.urlopen(req, timeout=300) as response:
                        content_length = response.headers.get('Content-Length')
                        total_size = int(content_length) if content_length else 0
                        while True:
                            chunk = response.read(8192)
                            if not chunk:
                                break
                            temp_file.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback and total_size > 0:
                                progress_callback(min(downloaded, total_size), total_size)
            
            if progress_callback and total_size > 0:
                progress_callback(total_size, total_size)
            
            # Extract the archive
            self.models_dir.mkdir(parents=True, exist_ok=True)
            try:
                import tarfile
                with tarfile.open(temp_file_path, 'r:gz') as tar:
                    tar.extractall(self.models_dir)
            except ImportError:
                subprocess.run(['tar', '-xzf', temp_file_path, '-C', str(self.models_dir)], check=True)
            finally:
                if temp_file_path and os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
            
            # Rescan installed voices
            self._scan_installed_voices()
            logger.info(f"Legacy voice {voice_id} installed successfully")
            return True
        except Exception as e:
            logger.error(f"Legacy download failed for {voice_id}: {e}", exc_info=True)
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
                if installed_name == voice_id:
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
        logger.info("Voice Manager: Getting Piper executable path from config...")
        
        try:
            # Try to get from config using ConfigManager if available
            try:
                from config.manager import ConfigManager, MODULE_FILES

                base_dir = Path(__file__).resolve().parent
                modular_dir = base_dir / "config"
                legacy_file = base_dir / "config.toml"

                if modular_dir.is_dir() and (modular_dir / MODULE_FILES["tts"]).exists():
                    config_source = modular_dir
                    logger.info(f"Voice Manager: Detected modular config directory: {config_source}")
                else:
                    config_source = legacy_file
                    logger.info(f"Voice Manager: Using legacy config file: {config_source}")

                config_manager = ConfigManager(str(config_source))
                config = config_manager.load()

                piper_exec = (config.get("settings", {}).get("tts", {}) or {}).get("piper_executable")
                if piper_exec:
                    logger.info(f"Voice Manager: Found Piper executable in config: {piper_exec}")
                    return piper_exec
            except ImportError:
                logger.debug("Voice Manager: ConfigManager not available, trying direct file loading")

            # Fallback to direct config.toml loading (legacy mode)
            config_path = Path(__file__).parent / "config.toml"
            logger.info(f"Voice Manager: Checking for legacy config at: {config_path}")
            
            if config_path.exists():
                logger.info("Voice Manager: Legacy config.toml found")
                
                # Try different TOML libraries
                toml_config = None
                try:
                    import toml
                    config = toml.load(config_path)
                    toml_config = config
                    logger.info("Voice Manager: Loaded config with 'toml' module")
                except ImportError:
                    try:
                        import tomli
                        with open(config_path, 'rb') as f:
                            config = tomli.load(f)
                            toml_config = config
                            logger.info("Voice Manager: Loaded config with 'tomli' module")
                    except ImportError:
                        try:
                            import tomlkit
                            with open(config_path, 'r') as f:
                                config = tomlkit.parse(f.read())
                                toml_config = config
                                logger.info("Voice Manager: Loaded config with 'tomlkit' module")
                        except ImportError:
                            logger.warning("Voice Manager: No TOML library available (toml, tomli, tomlkit)")
                            toml_config = None
                
                if toml_config:
                    piper_exec = toml_config.get('settings', {}).get('tts', {}).get('piper_executable')
                    if piper_exec:
                        logger.info(f"Voice Manager: Found Piper executable in legacy config: {piper_exec}")
                        return piper_exec
                    else:
                        logger.info("Voice Manager: No piper_executable found in legacy config")
            else:
                logger.info("Voice Manager: No legacy config.toml found")
                
        except Exception as e:
            logger.error(f"Voice Manager: Error loading config: {e}")
        
        # Default to 'piper' in PATH
        logger.info("Voice Manager: Using default 'piper' from PATH")
        return 'piper'
    
    def check_piper_executable(self, executable_path: str = None) -> bool:
        """
        Check if Piper executable is available.
        
        Args:
            executable_path: Path to check (if None, uses config or default)
            
        Returns:
            bool: True if executable is found and working
        """
        # Start validation logging
        if executable_path is None:
            executable_path = self._get_piper_executable()
            
        logger.info(f"Piper executable validation started for path: {executable_path}")
        
        # Initialize the actual executable path for subprocess calls
        actual_executable_path = executable_path
        
        # Validation step 1: Check if file exists or is in PATH
        logger.info("VALIDATION STEP 1: Checking if executable exists...")
        if not executable_path:
            logger.error("VALIDATION FAILED: Executable path is None or empty")
            return False
            
        file_path = Path(executable_path)
        logger.debug(f"Resolved file path: {file_path}")
        
        # Check if path is absolute or relative
        if file_path.is_absolute():
            # Absolute path - check if file exists
            if not file_path.exists():
                logger.error(f"VALIDATION FAILED: File does not exist at absolute path: {file_path}")
                return False
            else:
                logger.info(f"✓ File exists at absolute path: {file_path}")
        else:
            # Relative path (like 'piper') - check if it's in PATH
            import shutil
            resolved_path = shutil.which(executable_path)
            if resolved_path:
                logger.info(f"✓ Executable '{executable_path}' found in PATH: {resolved_path}")
                file_path = Path(resolved_path)
                actual_executable_path = str(file_path)
            else:
                # Not in PATH, but we can still try to execute it by name
                # (especially important for testing and development environments)
                logger.warning(f"Executable '{executable_path}' not found in PATH, but attempting validation anyway")
                actual_executable_path = executable_path
                
                # For relative paths that aren't in PATH, we can still check if they exist as local files
                if file_path.exists():
                    logger.info(f"✓ Executable found at local path: {file_path}")
                else:
                    # File doesn't exist locally either, but let's still try to execute it
                    # This allows for proper error messages when it's truly not available
                    logger.info(f"Executable '{executable_path}' not found as local file, but attempting execution for proper error handling")
        
        # Validation step 2: Check if file is accessible/readable (for absolute paths only)
        logger.info("VALIDATION STEP 2: Checking file accessibility...")
        
        if file_path.is_absolute() and file_path.exists():
            try:
                if not file_path.is_file():
                    logger.error(f"VALIDATION FAILED: Path is not a file: {file_path}")
                    return False
                logger.info(f"✓ Path is a valid file: {file_path}")
                
                # Check file permissions for absolute paths
                if hasattr(os, 'access'):
                    if not os.access(file_path, os.R_OK):
                        logger.error(f"VALIDATION FAILED: File is not readable: {file_path}")
                        return False
                    logger.info(f"✓ File is readable: {file_path}")
                    
                    # Check execute permission for Unix-like systems
                    if platform.system() != 'Windows':
                        if not os.access(file_path, os.X_OK):
                            logger.error(f"VALIDATION FAILED: File is not executable: {file_path}")
                            return False
                        logger.info(f"✓ File has execute permission: {file_path}")
            except Exception as e:
                logger.error(f"VALIDATION FAILED: Error accessing file {file_path}: {e}")
                return False
        else:
            # For PATH-based executables or non-existent files, skip file-level checks
            logger.info("✓ Skipping file accessibility checks for PATH-based or non-existent paths")
        
        # Validation step 4: Check if we can execute the binary
        logger.info("VALIDATION STEP 4: Testing executable functionality...")
        try:
            logger.info(f"Executing: {actual_executable_path} --help")
            result = subprocess.run([actual_executable_path, "--help"], 
                                  capture_output=True, text=True, timeout=10)
            
            logger.info(f"Subprocess return code: {result.returncode}")
            logger.debug(f"STDOUT: {result.stdout}")
            logger.debug(f"STDERR: {result.stderr}")
            
            if result.returncode == 0:
                logger.info("✓ VALIDATION PASSED: Piper executable is working correctly")
                return True
            else:
                logger.error(f"VALIDATION FAILED: Piper executable returned non-zero exit code: {result.returncode}")
                if result.stderr:
                    logger.error(f"Error output: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            logger.error("VALIDATION FAILED: Piper executable timed out after 10 seconds")
            return False
        except FileNotFoundError as e:
            logger.error(f"VALIDATION FAILED: Piper executable not found: {e}")
            return False
        except PermissionError as e:
            logger.error(f"VALIDATION FAILED: Permission denied executing {executable_path}: {e}")
            return False
        except Exception as e:
            logger.error(f"VALIDATION FAILED: Unexpected error executing {executable_path}: {e}")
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
"""
Piper Voice Manager
Downloads and manages Piper TTS voice models from the official repository.
"""

import os
import json
import urllib.request
import urllib.error
from pathlib import Path
from typing import List, Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Piper voices repository URL
VOICES_JSON_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/voices.json"
MODEL_BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main"

# Default models directory
DEFAULT_MODELS_DIR = Path(__file__).parent / "models"


class PiperVoiceManager:
    """
    Manages Piper TTS voice models - downloading, listing, and organizing them.
    """
    
    def __init__(self, models_dir: Optional[Path] = None):
        """
        Initialize the Piper Voice Manager.
        
        Args:
            models_dir: Directory to store voice models. Defaults to ./models
        """
        self.models_dir = models_dir or DEFAULT_MODELS_DIR
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.voices_cache = None
        
    def fetch_available_voices(self) -> Dict:
        """
        Fetch the list of available voices from the Piper voices repository.
        
        Returns:
            Dict: Dictionary containing all available voice models with their metadata
        """
        try:
            logger.info("Fetching available Piper voices from repository...")
            with urllib.request.urlopen(VOICES_JSON_URL, timeout=30) as response:
                voices_data = json.loads(response.read().decode())
                self.voices_cache = voices_data
                logger.info(f"Successfully fetched {len(voices_data)} voice models")
                return voices_data
        except urllib.error.URLError as e:
            logger.error(f"Failed to fetch voices list: {e}")
            return {}
        except Exception as e:
            logger.error(f"Unexpected error fetching voices: {e}")
            return {}
    
    def list_available_voices(self, language: str = "en_US", quality: str = None) -> List[Dict]:
        """
        List available voice models with optional filtering.
        
        Args:
            language: Filter by language code (e.g., "en_US", "en_GB"). None for all.
            quality: Filter by quality ("x_low", "low", "medium", "high"). None for all.
            
        Returns:
            List of voice model information dictionaries
        """
        if self.voices_cache is None:
            self.fetch_available_voices()
        
        if not self.voices_cache:
            logger.warning("No voices available in cache")
            return []
        
        voices_list = []
        for voice_key, voice_data in self.voices_cache.items():
            # Parse voice key: language-name-quality
            parts = voice_key.split('-')
            if len(parts) < 3:
                continue
                
            voice_lang = parts[0]
            voice_name = '-'.join(parts[1:-1])
            voice_quality = parts[-1]
            
            # Apply filters
            if language and not voice_key.startswith(language):
                continue
            if quality and voice_quality != quality:
                continue
            
            voices_list.append({
                'key': voice_key,
                'language': voice_lang,
                'name': voice_name,
                'quality': voice_quality,
                'files': voice_data.get('files', {}),
                'num_speakers': voice_data.get('num_speakers', 1),
            })
        
        return voices_list
    
    def download_voice(self, voice_key: str, force: bool = False) -> bool:
        """
        Download a specific voice model.
        
        Args:
            voice_key: The voice model identifier (e.g., "en_US-lessac-medium")
            force: Force re-download even if files exist
            
        Returns:
            bool: True if successful, False otherwise
        """
        if self.voices_cache is None:
            self.fetch_available_voices()
        
        if voice_key not in self.voices_cache:
            logger.error(f"Voice '{voice_key}' not found in available voices")
            return False
        
        voice_data = self.voices_cache[voice_key]
        files = voice_data.get('files', {})
        
        if not files:
            logger.error(f"No files available for voice '{voice_key}'")
            return False
        
        voice_dir = self.models_dir
        voice_dir.mkdir(parents=True, exist_ok=True)
        
        success = True
        for file_path_in_repo, file_metadata in files.items():
            # Extract just the filename from the full path
            filename = Path(file_path_in_repo).name
            
            # Skip non-model files (only download .onnx and .json)
            if not filename.endswith((".onnx", ".json")):
                continue
            
            output_path = voice_dir / filename
            
            # Skip if file exists and not forcing
            if output_path.exists() and not force:
                logger.info(f"File already exists: {output_path}")
                continue
            
            # Construct full URL using the full repository path
            file_url = f"{MODEL_BASE_URL}/{file_path_in_repo}"
            
            try:
                logger.info(f"Downloading {filename}...")
                urllib.request.urlretrieve(file_url, output_path)
                logger.info(f"Successfully downloaded: {output_path}")
            except Exception as e:
                logger.error(f"Failed to download {filename}: {e}")
                success = False
        
        if success:
            logger.info(f"Successfully downloaded voice model: {voice_key}")
        
        return success
    
    def download_all_voices(self, language: str = "en_US", quality: str = None) -> Dict[str, bool]:
        """
        Download all available voices, optionally filtered by language and quality.
        
        Args:
            language: Filter by language code. None for all languages.
            quality: Filter by quality level. None for all qualities.
            
        Returns:
            Dict mapping voice keys to download success status
        """
        voices = self.list_available_voices(language=language, quality=quality)
        results = {}
        
        logger.info(f"Starting download of {len(voices)} voice models...")
        for voice in voices:
            voice_key = voice['key']
            results[voice_key] = self.download_voice(voice_key)
        
        # Summary
        successful = sum(1 for success in results.values() if success)
        logger.info(f"Download complete: {successful}/{len(results)} successful")
        
        return results
    
    def list_installed_voices(self) -> List[str]:
        """
        List all installed voice models in the models directory.
        
        Returns:
            List of installed voice model paths
        """
        installed = []
        
        if not self.models_dir.exists():
            return installed
        
        # Search for .onnx files (the main model files)
        for onnx_file in self.models_dir.rglob("*.onnx"):
            # Get relative path from models directory
            rel_path = onnx_file.relative_to(self.models_dir)
            installed.append(str(rel_path))
        
        return sorted(installed)
    
    def get_recommended_voices(self) -> Dict[str, str]:
        """
        Get recommended voice models for best human-like quality.
        
        Returns:
            Dict mapping voice descriptions to their keys
        """
        return {
            "Most human-like (Female)": "en_US-lessac-medium",
            "Most human-like (Male)": "en_US-ryan-high",
            "High quality (Female)": "en_US-amy-medium",
            "High quality (Male, British)": "en_GB-alan-medium",
            "Very high quality (Mixed)": "en_US-libritts-high",
        }
    
    def print_voice_info(self, voice_key: str):
        """
        Print detailed information about a specific voice model.
        
        Args:
            voice_key: The voice model identifier
        """
        if self.voices_cache is None:
            self.fetch_available_voices()
        
        if voice_key not in self.voices_cache:
            print(f"Voice '{voice_key}' not found")
            return
        
        voice_data = self.voices_cache[voice_key]
        
        print(f"\n{'='*60}")
        print(f"Voice: {voice_key}")
        print(f"{'='*60}")
        print(f"Language: {voice_key.split('-')[0]}")
        print(f"Name: {'-'.join(voice_key.split('-')[1:-1])}")
        print(f"Quality: {voice_key.split('-')[-1]}")
        print(f"Number of speakers: {voice_data.get('num_speakers', 1)}")
        print(f"Files: {', '.join(voice_data.get('files', {}).keys())}")
        print(f"{'='*60}\n")


def main():
    """
    CLI interface for managing Piper voices.
    """
    import argparse
    
    parser = argparse.ArgumentParser(description="Piper Voice Manager - Download and manage Piper TTS voices")
    parser.add_argument('--models-dir', type=Path, default=DEFAULT_MODELS_DIR,
                        help='Directory to store voice models')
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List available voices')
    list_parser.add_argument('--language', default='en_US', help='Filter by language (e.g., en_US)')
    list_parser.add_argument('--quality', choices=['x_low', 'low', 'medium', 'high'],
                             help='Filter by quality level')
    
    # Download command
    download_parser = subparsers.add_parser('download', help='Download a specific voice')
    download_parser.add_argument('voice_key', help='Voice model key (e.g., en_US-lessac-medium)')
    download_parser.add_argument('--force', action='store_true', help='Force re-download')
    
    # Download-all command
    download_all_parser = subparsers.add_parser('download-all', help='Download all voices')
    download_all_parser.add_argument('--language', default='en_US', help='Filter by language')
    download_all_parser.add_argument('--quality', choices=['x_low', 'low', 'medium', 'high'],
                                      help='Filter by quality level')
    
    # Installed command
    subparsers.add_parser('installed', help='List installed voice models')
    
    # Recommended command
    subparsers.add_parser('recommended', help='Show recommended voice models')
    
    # Info command
    info_parser = subparsers.add_parser('info', help='Show detailed info about a voice')
    info_parser.add_argument('voice_key', help='Voice model key')
    
    args = parser.parse_args()
    
    # Initialize manager
    manager = PiperVoiceManager(models_dir=args.models_dir)
    
    if args.command == 'list':
        voices = manager.list_available_voices(language=args.language, quality=args.quality)
        print(f"\nAvailable Piper Voices (Language: {args.language or 'all'}, Quality: {args.quality or 'all'}):")
        print("="*80)
        for voice in voices:
            print(f"  {voice['key']:40} | Speakers: {voice['num_speakers']:2} | Quality: {voice['quality']}")
        print(f"\nTotal: {len(voices)} voices")
    
    elif args.command == 'download':
        success = manager.download_voice(args.voice_key, force=args.force)
        if success:
            print(f"\n✓ Successfully downloaded {args.voice_key}")
        else:
            print(f"\n✗ Failed to download {args.voice_key}")
    
    elif args.command == 'download-all':
        results = manager.download_all_voices(language=args.language, quality=args.quality)
        print(f"\n{'='*80}")
        print("Download Summary:")
        for voice_key, success in results.items():
            status = "✓" if success else "✗"
            print(f"  {status} {voice_key}")
    
    elif args.command == 'installed':
        installed = manager.list_installed_voices()
        print("\nInstalled Voice Models:")
        print("="*80)
        if installed:
            for voice_path in installed:
                print(f"  {voice_path}")
            print(f"\nTotal: {len(installed)} installed")
        else:
            print("  No voice models installed")
    
    elif args.command == 'recommended':
        recommended = manager.get_recommended_voices()
        print("\nRecommended Voice Models (Most Human-Like):")
        print("="*80)
        for description, voice_key in recommended.items():
            print(f"  {description:35} -> {voice_key}")
        print("\nTo download a recommended voice, use:")
        print("  python piper_voice_manager.py download <voice_key>")
    
    elif args.command == 'info':
        manager.print_voice_info(args.voice_key)
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

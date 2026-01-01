"""Service for managing background audio files."""

import json
import os
import asyncio
import logging
from typing import List, Optional, Dict, Any
from pathlib import Path
from backend.services.base_service import BaseService
from backend.api.models.music import BackgroundAudio, BackgroundAudioCreate, BackgroundAudioUpdate
from backend.utils.audio_utils import get_audio_duration, format_duration
from backend.utils.runtime import app_root
from utils.background_downloader import download_background_asset

class MusicService(BaseService):
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.background_audios_path = app_root() / "utils" / "background_audios.json"
        self.assets_dir = app_root() / "assets" / "backgrounds"
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        # Cache for durations to avoid repeated ffprobe calls
        self._duration_cache: Dict[str, Optional[str]] = {}
        # Set up logger
        self.logger = logging.getLogger(__name__)

    def _load_audios_raw(self) -> Dict[str, List[Any]]:
        if not self.background_audios_path.exists():
            return {}
        try:
            with open(self.background_audios_path, "r") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_audios_raw(self, audios: Dict[str, List[Any]]) -> bool:
        """
        Save background audio data to file with atomic write and error handling.
        
        Args:
            audios: Dictionary of audio data to save
            
        Returns:
            bool: True if successful, False if failed
            
        Raises:
            OSError: If file system operations fail
            json.JSONEncodeError: If JSON serialization fails
        """
        try:
            # Ensure directory exists
            self.background_audios_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create temporary file in the same directory for atomic write
            temp_file = self.background_audios_path.with_suffix('.tmp')
            
            # Write to temporary file first
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(audios, f, indent=4)
            
            # Atomic move to final location
            os.replace(temp_file, self.background_audios_path)
            
            return True
            
        except (OSError, IOError) as e:
            self.logger.error(
                f"File system error while saving background audios: {type(e).__name__}: {e}. "
                f"Target path: {self.background_audios_path}, "
                f"Temp path: {temp_file if temp_file is not None else 'N/A'}"
            )
            # Clean up temp file if it exists
            if temp_file is not None and temp_file.exists():
                try:
                    temp_file.unlink()
                except (OSError, IOError):
                    pass
            return False
            
        except (TypeError, ValueError) as e:
            self.logger.error(
                f"JSON encoding error while saving background audios: {type(e).__name__}: {e}. "
                f"Target path: {self.background_audios_path}"
            )
            # Clean up temp file if it exists
            if temp_file is not None and temp_file.exists():
                try:
                    temp_file.unlink()
                except (OSError, IOError):
                    pass
            return False

    async def list_background_audios(self) -> List[BackgroundAudio]:
        raw = await asyncio.to_thread(self._load_audios_raw)
        audios = []
        loop = asyncio.get_event_loop()
        
        for key, data in raw.items():
            if key == "__comment":
                continue
            if isinstance(data, list) and len(data) >= 3:
                youtube_url = data[0]
                filename = data[1]
                credit = data[2]
                
                # Check if file exists in assets/backgrounds
                file_path = self.assets_dir / filename
                
                # Get file size safely using executor to avoid blocking I/O
                file_size = None
                downloaded = False
                try:
                    file_stat = await loop.run_in_executor(None, file_path.stat)
                    file_size = file_stat.st_size
                    downloaded = True
                except (FileNotFoundError, PermissionError, OSError):
                    # File doesn't exist or permission denied - treat as not downloaded
                    file_size = None
                    downloaded = False
                
                # Get actual duration using ffprobe if downloaded
                duration_str = None
                if downloaded:
                    cache_key = str(file_path)
                    if cache_key in self._duration_cache:
                        duration_str = self._duration_cache[cache_key]
                    else:
                        try:
                            # Run get_audio_duration in executor to avoid blocking I/O
                            duration_seconds = await loop.run_in_executor(None, get_audio_duration, str(file_path))
                            duration_str = format_duration(duration_seconds)
                            # Only cache successful duration retrieval
                            self._duration_cache[cache_key] = duration_str
                        except Exception as e:
                            # Log error with file_path and exception details
                            self.logger.error(
                                f"Failed to get duration for audio file {file_path}: {type(e).__name__}: {e}"
                            )
                            # Set safe fallback value but don't cache it
                            duration_str = "unknown"
                
                audios.append(BackgroundAudio(
                    key=key,
                    youtube_url=youtube_url,
                    filename=filename,
                    credit=credit,
                    downloaded=downloaded,
                    file_size=file_size,
                    duration=duration_str
                ))
        return audios

    async def get_audio_details(self, key: str) -> Optional[BackgroundAudio]:
        raw = await asyncio.to_thread(self._load_audios_raw)
        if key not in raw or key == "__comment":
            return None
            
        data = raw[key]
        if not isinstance(data, list) or len(data) < 3:
            return None
            
        youtube_url = data[0]
        filename = data[1]
        credit = data[2]
        
        file_path = self.assets_dir / filename
        loop = asyncio.get_event_loop()
        
        # Get file size safely using executor to avoid blocking I/O
        file_size = None
        downloaded = False
        try:
            file_stat = await loop.run_in_executor(None, file_path.stat)
            file_size = file_stat.st_size
            downloaded = True
        except (FileNotFoundError, PermissionError, OSError):
            # File doesn't exist or permission denied - treat as not downloaded
            file_size = None
            downloaded = False
        
        # Get actual duration using ffprobe if downloaded
        duration_str = None
        if downloaded:
            cache_key = str(file_path)
            if cache_key in self._duration_cache:
                duration_str = self._duration_cache[cache_key]
            else:
                try:
                    # Run get_audio_duration in executor to avoid blocking I/O
                    duration_seconds = await loop.run_in_executor(None, get_audio_duration, str(file_path))
                    duration_str = format_duration(duration_seconds)
                    # Only cache successful duration retrieval
                    self._duration_cache[cache_key] = duration_str
                except Exception as e:
                    # Log error with file_path and exception details
                    self.logger.error(
                        f"Failed to get duration for audio file {file_path}: {type(e).__name__}: {e}"
                    )
                    # Set safe fallback value but don't cache it
                    duration_str = "unknown"
        
        return BackgroundAudio(
            key=key,
            youtube_url=youtube_url,
            filename=filename,
            credit=credit,
            downloaded=downloaded,
            file_size=file_size,
            duration=duration_str
        )

    async def check_downloaded(self, keys: List[str]) -> Dict[str, bool]:
        raw = await asyncio.to_thread(self._load_audios_raw)
        result = {}
        loop = asyncio.get_event_loop()
        
        for key in keys:
            if key in raw and isinstance(raw[key], list) and len(raw[key]) >= 2:
                filename = raw[key][1]
                file_path = self.assets_dir / filename
                try:
                    # Use executor to avoid blocking I/O
                    await loop.run_in_executor(None, file_path.stat)
                    result[key] = True
                except (FileNotFoundError, PermissionError, OSError):
                    # File doesn't exist or permission denied
                    result[key] = False
            else:
                result[key] = False
        return result

    async def create_audio(self, audio_in: BackgroundAudioCreate) -> BackgroundAudio:
        raw = await asyncio.to_thread(self._load_audios_raw)
        filename = audio_in.filename or f"{audio_in.key}.mp3"
        raw[audio_in.key] = [audio_in.youtube_url, filename, audio_in.credit]
        
        # Handle save failure
        if not self._save_audios_raw(raw):
            raise RuntimeError(f"Failed to save background audio {audio_in.key}")
        
        file_path = self.assets_dir / filename
        loop = asyncio.get_event_loop()
        
        # Get file size safely using executor to avoid blocking I/O
        file_size = None
        downloaded = False
        try:
            file_stat = await loop.run_in_executor(None, file_path.stat)
            file_size = file_stat.st_size
            downloaded = True
        except (FileNotFoundError, PermissionError, OSError):
            # File doesn't exist or permission denied - treat as not downloaded
            file_size = None
            downloaded = False
        
        return BackgroundAudio(
            key=audio_in.key,
            youtube_url=audio_in.youtube_url,
            filename=filename,
            credit=audio_in.credit,
            downloaded=downloaded,
            file_size=file_size
        )

    async def update_audio(self, key: str, audio_in: BackgroundAudioUpdate) -> Optional[BackgroundAudio]:
        raw = await asyncio.to_thread(self._load_audios_raw)
        if key not in raw:
            return None
        
        current = raw[key]
        if audio_in.youtube_url is not None:
            current[0] = audio_in.youtube_url
        if audio_in.filename is not None:
            current[1] = audio_in.filename
        if audio_in.credit is not None:
            current[2] = audio_in.credit
        
        raw[key] = current
        
        # Handle save failure
        if not self._save_audios_raw(raw):
            raise RuntimeError(f"Failed to update background audio {key}")
        
        filename = current[1]
        file_path = self.assets_dir / filename
        loop = asyncio.get_event_loop()
        
        # Get file size safely using executor to avoid blocking I/O
        file_size = None
        downloaded = False
        try:
            file_stat = await loop.run_in_executor(None, file_path.stat)
            file_size = file_stat.st_size
            downloaded = True
        except (FileNotFoundError, PermissionError, OSError):
            # File doesn't exist or permission denied - treat as not downloaded
            file_size = None
            downloaded = False
        
        # Clear cache if file might have changed
        cache_key = str(file_path)
        if cache_key in self._duration_cache:
            del self._duration_cache[cache_key]
        
        return BackgroundAudio(
            key=key,
            youtube_url=current[0],
            filename=filename,
            credit=current[2],
            downloaded=downloaded,
            file_size=file_size
        )

    async def delete_audio(self, key: str) -> bool:
        raw = await asyncio.to_thread(self._load_audios_raw)
        if key not in raw:
            return False
        del raw[key]
        
        # Handle save failure
        if not self._save_audios_raw(raw):
            raise RuntimeError(f"Failed to delete background audio {key}")
        
        return True

    async def download_audio(self, key: str):
        raw = await asyncio.to_thread(self._load_audios_raw)
        if key not in raw:
            raise ValueError(f"Background audio {key} not found")
        
        data = raw[key]
        if not isinstance(data, list) or len(data) < 2:
            raise ValueError(f"Invalid background audio entry for {key}")
        
        url = data[0]
        filename = data[1]
        
        await self.emit_event("audio:download:started", {"key": key, "url": url}, channel="progress")
        
        # Capture the main event loop before creating the callback
        loop = asyncio.get_event_loop()
        
        def progress_callback(downloaded, total):
            progress = (downloaded / total) * 100 if total > 0 else 0
            asyncio.run_coroutine_threadsafe(
                self.emit_event("audio:download:progress", {
                    "key": key,
                    "progress": progress,
                    "downloaded_mb": downloaded / (1024 * 1024),
                    "total_mb": total / (1024 * 1024)
                }, channel="progress"),
                loop
            )

        try:
            # download_background_asset is synchronous, run in thread
            def do_download():
                return download_background_asset(
                    url, 
                    library_path=str(self.assets_dir), 
                    force_overwrite=True,
                    progress_callback=progress_callback
                )
            
            loop = asyncio.get_event_loop()
            final_path, content_type = await loop.run_in_executor(None, do_download)
            
            # Rename to the expected filename if it's different
            expected_path = self.assets_dir / filename
            if final_path != expected_path:
                if expected_path.exists():
                    expected_path.unlink()
                final_path.rename(expected_path)
            
            # Get duration after download with error handling
            duration_str = None
            try:
                # Run get_audio_duration in executor to avoid blocking I/O
                duration_seconds = await loop.run_in_executor(None, get_audio_duration, str(expected_path))
                duration_str = format_duration(duration_seconds)
                # Update cache
                cache_key = str(expected_path)
                self._duration_cache[cache_key] = duration_str
            except Exception as e:
                # Log error with file_path and exception details
                self.logger.error(
                    f"Failed to get duration for downloaded audio file {expected_path}: {type(e).__name__}: {e}"
                )
                # Set safe fallback value but don't cache it
                duration_str = "unknown"
            
            # Get file size safely, handling TOCTOU race condition
            file_size = None
            try:
                file_size = expected_path.stat().st_size
            except FileNotFoundError:
                # File was removed after download but before stat() call
                file_size = None
            
            await self.emit_event("audio:download:completed", {
                "key": key, 
                "success": True, 
                "filename": filename,
                "size": file_size,
                "duration": duration_str
            }, channel="progress")
            
        except Exception as e:
            await self.emit_event("audio:download:completed", {
                "key": key, 
                "success": False, 
                "error": str(e)
            }, channel="progress")
            raise

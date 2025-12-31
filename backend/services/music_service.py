"""Service for managing background audio files."""

import json
import os
import asyncio
from typing import List, Optional, Dict, Any
from pathlib import Path
from backend.services.base_service import BaseService
from backend.api.models.music import BackgroundAudio, BackgroundAudioCreate, BackgroundAudioUpdate
from backend.utils.audio_utils import get_audio_duration, format_duration
from backend.utils.runtime import app_root
from utils.background_downloader import download_background_asset

class MusicService(BaseService):
    def __init__(self):
        super().__init__()
        self.background_audios_path = app_root() / "utils" / "background_audios.json"
        self.assets_dir = app_root() / "assets" / "backgrounds"
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        # Cache for durations to avoid repeated ffprobe calls
        self._duration_cache: Dict[str, Optional[str]] = {}

    def _load_audios_raw(self) -> Dict[str, List[Any]]:
        if not self.background_audios_path.exists():
            return {}
        try:
            with open(self.background_audios_path, "r") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_audios_raw(self, audios: Dict[str, List[Any]]):
        with open(self.background_audios_path, "w") as f:
            json.dump(audios, f, indent=4)

    async def list_background_audios(self) -> List[BackgroundAudio]:
        raw = self._load_audios_raw()
        audios = []
        for key, data in raw.items():
            if key == "__comment":
                continue
            if isinstance(data, list) and len(data) >= 3:
                youtube_url = data[0]
                filename = data[1]
                credit = data[2]
                
                # Check if file exists in assets/backgrounds
                file_path = self.assets_dir / filename
                downloaded = file_path.exists()
                file_size = file_path.stat().st_size if downloaded else None
                
                # Get actual duration using ffprobe if downloaded
                duration_str = None
                if downloaded:
                    cache_key = str(file_path)
                    if cache_key in self._duration_cache:
                        duration_str = self._duration_cache[cache_key]
                    else:
                        duration_seconds = get_audio_duration(str(file_path))
                        duration_str = format_duration(duration_seconds)
                        self._duration_cache[cache_key] = duration_str
                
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
        raw = self._load_audios_raw()
        if key not in raw or key == "__comment":
            return None
            
        data = raw[key]
        if not isinstance(data, list) or len(data) < 3:
            return None
            
        youtube_url = data[0]
        filename = data[1]
        credit = data[2]
        
        file_path = self.assets_dir / filename
        downloaded = file_path.exists()
        file_size = file_path.stat().st_size if downloaded else None
        
        # Get actual duration using ffprobe if downloaded
        duration_str = None
        if downloaded:
            cache_key = str(file_path)
            if cache_key in self._duration_cache:
                duration_str = self._duration_cache[cache_key]
            else:
                duration_seconds = get_audio_duration(str(file_path))
                duration_str = format_duration(duration_seconds)
                self._duration_cache[cache_key] = duration_str
        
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
        raw = self._load_audios_raw()
        result = {}
        for key in keys:
            if key in raw and isinstance(raw[key], list) and len(raw[key]) >= 2:
                filename = raw[key][1]
                file_path = self.assets_dir / filename
                result[key] = file_path.exists()
            else:
                result[key] = False
        return result

    async def create_audio(self, audio_in: BackgroundAudioCreate) -> BackgroundAudio:
        raw = self._load_audios_raw()
        filename = audio_in.filename or f"{audio_in.key}.mp3"
        raw[audio_in.key] = [audio_in.youtube_url, filename, audio_in.credit]
        self._save_audios_raw(raw)
        
        file_path = self.assets_dir / filename
        downloaded = file_path.exists()
        
        return BackgroundAudio(
            key=audio_in.key,
            youtube_url=audio_in.youtube_url,
            filename=filename,
            credit=audio_in.credit,
            downloaded=downloaded,
            file_size=file_path.stat().st_size if downloaded else None
        )

    async def update_audio(self, key: str, audio_in: BackgroundAudioUpdate) -> Optional[BackgroundAudio]:
        raw = self._load_audios_raw()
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
        self._save_audios_raw(raw)
        
        filename = current[1]
        file_path = self.assets_dir / filename
        downloaded = file_path.exists()
        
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
            file_size=file_path.stat().st_size if downloaded else None
        )

    async def delete_audio(self, key: str) -> bool:
        raw = self._load_audios_raw()
        if key not in raw:
            return False
        del raw[key]
        self._save_audios_raw(raw)
        return True

    async def download_audio(self, key: str):
        raw = self._load_audios_raw()
        if key not in raw:
            raise ValueError(f"Background audio {key} not found")
        
        data = raw[key]
        if not isinstance(data, list) or len(data) < 2:
            raise ValueError(f"Invalid background audio entry for {key}")
        
        url = data[0]
        filename = data[1]
        
        await self.emit_event("audio:download:started", {"key": key, "url": url}, channel="progress")
        
        def progress_callback(downloaded, total):
            progress = (downloaded / total) * 100 if total > 0 else 0
            asyncio.run_coroutine_threadsafe(
                self.emit_event("audio:download:progress", {
                    "key": key,
                    "progress": progress,
                    "downloaded_mb": downloaded / (1024 * 1024),
                    "total_mb": total / (1024 * 1024)
                }, channel="progress"),
                asyncio.get_event_loop()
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
            
            # Get duration after download
            duration_seconds = get_audio_duration(str(expected_path))
            duration_str = format_duration(duration_seconds)
            
            # Update cache
            cache_key = str(expected_path)
            self._duration_cache[cache_key] = duration_str
            
            await self.emit_event("audio:download:completed", {
                "key": key, 
                "success": True, 
                "filename": filename,
                "size": expected_path.stat().st_size,
                "duration": duration_str
            }, channel="progress")
            
        except Exception as e:
            await self.emit_event("audio:download:completed", {
                "key": key, 
                "success": False, 
                "error": str(e)
            }, channel="progress")
            raise e
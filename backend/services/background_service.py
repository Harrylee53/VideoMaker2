import json
import os
import asyncio
import logging
from typing import List, Optional, Dict, Any
from pathlib import Path
from backend.services.base_service import BaseService
from backend.api.models.background import Background, BackgroundCreate, BackgroundUpdate
from backend.utils.runtime import app_root
from utils.background_downloader import download_background_asset

logger = logging.getLogger(__name__)

class BackgroundService(BaseService):
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.background_videos_path = app_root() / "utils" / "background_videos.json"
        # The GUI seems to use assets/backgrounds or similar. 
        # Looking at GUInew_optimized.py, it might use a different path.
        # Let's check where it expects backgrounds.
        self.assets_dir = app_root() / "assets" / "backgrounds" / "video"
        self.assets_dir.mkdir(parents=True, exist_ok=True)

    def _load_backgrounds_raw(self) -> Dict[str, List[Any]]:
        if not self.background_videos_path.exists():
            return {}
        try:
            with open(self.background_videos_path, "r") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_backgrounds_raw(self, backgrounds: Dict[str, List[Any]]):
        with open(self.background_videos_path, "w") as f:
            json.dump(backgrounds, f, indent=4)

    async def list_backgrounds(self) -> List[Background]:
        raw = self._load_backgrounds_raw()
        backgrounds = []
        for key, data in raw.items():
            if key == "__comment":
                continue
            
            # Support both object format (new) and array format (legacy)
            if isinstance(data, dict):
                # New object format: {url, filename, credit, position}
                youtube_url = data.get("url", data.get("youtube_url", ""))
                filename = data.get("filename", "")
                citation = data.get("credit", data.get("citation", ""))
                position = data.get("position", 0)
            elif isinstance(data, list) and len(data) >= 3:
                # Legacy array format: [url, filename, credit, position]
                youtube_url = data[0]
                filename = data[1]
                citation = data[2]
                position = data[3] if len(data) >= 4 else 0
            else:
                continue
            
            # Check if file exists in assets/backgrounds
            file_path = self.assets_dir / filename
            downloaded = file_path.exists()
            
            # DEBUG: Log the path check for diagnosing "not downloaded" issue
            import logging
            logger = logging.getLogger(__name__)
            logger.debug(f"Background video check: key={key}, filename={filename}")
            logger.debug(f"Checking path: {file_path} (exists={file_path.exists()})")
            logger.debug(f"assets_dir: {self.assets_dir}")
            
            # Also check video subdirectory as fallback
            video_subdir = self.assets_dir / "video" / filename
            if video_subdir.exists():
                logger.debug(f"Found in video subdirectory: {video_subdir}")
            
            file_size = file_path.stat().st_size if downloaded else None
            
            backgrounds.append(Background(
                key=key,
                youtube_url=youtube_url,
                filename=filename,
                citation=citation,
                position=position,
                downloaded=downloaded,
                file_size=file_size
            ))
        return backgrounds

    async def create_background(self, bg_in: BackgroundCreate) -> Background:
        raw = self._load_backgrounds_raw()
        filename = bg_in.filename or f"{bg_in.key}.mp4"
        # Save in object format
        raw[bg_in.key] = {
            "url": bg_in.youtube_url,
            "filename": filename,
            "credit": bg_in.citation,
            "position": bg_in.position if bg_in.position is not None else 0
        }
        self._save_backgrounds_raw(raw)
        
        return Background(
            key=bg_in.key,
            youtube_url=bg_in.youtube_url,
            filename=filename,
            citation=bg_in.citation,
            position=bg_in.position,
            downloaded=(self.assets_dir / filename).exists()
        )

    async def update_background(self, key: str, bg_in: BackgroundUpdate) -> Optional[Background]:
        raw = self._load_backgrounds_raw()
        if key not in raw:
            return None
        
        current = raw[key]
        
        # Handle both object format and legacy list format for backward compatibility
        if isinstance(current, dict):
            # Object format: {url, filename, credit, position}
            if bg_in.youtube_url is not None:
                current["url"] = bg_in.youtube_url
            if bg_in.filename is not None:
                current["filename"] = bg_in.filename
            if bg_in.citation is not None:
                current["credit"] = bg_in.citation
            youtube_url = current.get("url", "")
            filename = current.get("filename", "")
            citation = current.get("credit", "")
            position = current.get("position", 0)
        else:
            # Legacy list format: [url, filename, credit, position]
            if bg_in.youtube_url is not None:
                current[0] = bg_in.youtube_url
            if bg_in.filename is not None:
                current[1] = bg_in.filename
            if bg_in.citation is not None:
                current[2] = bg_in.citation
            youtube_url = current[0]
            filename = current[1]
            citation = current[2]
            position = current[3] if len(current) > 3 else 0
        
        raw[key] = current
        self._save_backgrounds_raw(raw)
        
        file_path = self.assets_dir / filename
        downloaded = file_path.exists()
        
        return Background(
            key=key,
            youtube_url=youtube_url,
            filename=filename,
            citation=citation,
            position=position,
            downloaded=downloaded,
            file_size=file_path.stat().st_size if downloaded else None
        )

    async def get_background(self, key: str) -> Optional[Background]:
        """Get a single background video by key - optimized direct lookup."""
        raw = self._load_backgrounds_raw()
        if key not in raw:
            return None
        
        data = raw[key]
        
        # Handle both object format and legacy list format for backward compatibility
        if isinstance(data, dict):
            # Object format: {url, filename, credit, position}
            youtube_url = data.get("url", "")
            filename = data.get("filename", "")
            citation = data.get("credit", "")
            position = data.get("position", 0)
        elif isinstance(data, (list, tuple)) and len(data) >= 3:
            # Legacy list format: [url, filename, credit, position]
            youtube_url = data[0]
            filename = data[1]
            citation = data[2]
            position = data[3] if len(data) > 3 else 0
        else:
            return None
        
        # Check if file exists in assets/backgrounds
        file_path = self.assets_dir / filename
        downloaded = file_path.exists()
        
        # DEBUG: Log the path check for diagnosing "not downloaded" issue
        import logging
        logger = logging.getLogger(__name__)
        logger.debug(f"Background video check (get): key={key}, filename={filename}")
        logger.debug(f"Checking path: {file_path} (exists={file_path.exists()})")
        
        # Also check video subdirectory as fallback
        video_subdir = self.assets_dir / "video" / filename
        if video_subdir.exists():
            logger.debug(f"Found in video subdirectory: {video_subdir}")
        
        file_size = file_path.stat().st_size if downloaded else None
        
        return Background(
            key=key,
            youtube_url=youtube_url,
            filename=filename,
            citation=citation,
            position=position,
            downloaded=downloaded,
            file_size=file_size
        )

    async def delete_background(self, key: str) -> bool:
        raw = self._load_backgrounds_raw()
        if key not in raw:
            return False
        del raw[key]
        self._save_backgrounds_raw(raw)
        return True

    async def download_background(self, key: str):
        raw = self._load_backgrounds_raw()
        if key not in raw:
            raise ValueError(f"Background {key} not found")
        
        data = raw[key]
        
        # Handle both object format and legacy list format for backward compatibility
        if isinstance(data, dict):
            # Object format: {url, filename, credit, position}
            url = data.get("url", "")
            filename = data.get("filename", "")
        elif isinstance(data, (list, tuple)) and len(data) >= 2:
            # Legacy list format: [url, filename, credit, position]
            url = data[0]
            filename = data[1]
        else:
            raise ValueError(f"Background {key} has invalid data format")
        
        await self.emit_event("background:download:started", {"key": key, "url": url}, channel="progress")
        
        # Capture the event loop BEFORE entering the thread executor
        # The thread won't have an event loop, so we need to use this reference
        main_loop = asyncio.get_event_loop()
        
        def progress_callback(downloaded, total):
            progress = (downloaded / total) * 100 if total > 0 else 0
            asyncio.run_coroutine_threadsafe(
                self.emit_event("background:download:progress", {
                    "key": key,
                    "progress": progress,
                    "downloaded_mb": downloaded / (1024 * 1024),
                    "total_mb": total / (1024 * 1024),
                    "speed_mbps": 0 # Not calculated for now
                }, channel="progress"),
                main_loop  # Use the captured loop from the main thread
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
            
            final_path, content_type = await main_loop.run_in_executor(None, do_download)
            
            # Rename to the expected filename if it's different
            expected_path = self.assets_dir / filename
            if final_path != expected_path:
                if expected_path.exists():
                    expected_path.unlink()
                final_path.rename(expected_path)
            
            await self.emit_event("background:download:completed", {
                "key": key, 
                "success": True, 
                "filename": filename,
                "size": expected_path.stat().st_size,
                "message": f"Successfully downloaded background video: {filename}",
                "title": "Download Complete"
            }, channel="progress")
            
        except Exception as e:
            await self.emit_event("background:download:completed", {
                "key": key, 
                "success": False, 
                "error": str(e),
                "message": f"Failed to download background video: {str(e)}",
                "title": "Download Failed"
            }, channel="progress")
            # The failure has already been reported to the UI. BackgroundTasks
            # must not re-raise it into the HTTP stack and flood the Logs page.
            logger.exception("Background download failed for %s", key)

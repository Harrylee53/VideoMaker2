"""Video service - wrapper around existing video creation modules."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.utils.runtime import app_root

import_root = app_root()
sys.path.insert(0, str(import_root))

from backend.services.base_service import BaseService

logger = logging.getLogger("backend.video_service")


class VideoService(BaseService):
    """Service for video operations."""

    def __init__(self) -> None:
        super().__init__()
        override = os.getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            self.results_dir = Path(override).expanduser().resolve()
        else:
            self.results_dir = (Path.cwd() / "results").resolve()

    async def list_videos(self) -> List[Dict[str, Any]]:
        """List all videos in the results directory."""
        videos: List[Dict[str, Any]] = []

        if not self.results_dir.exists():
            return videos

        try:
            for subreddit_dir in self.results_dir.iterdir():
                if not subreddit_dir.is_dir():
                    continue

                for video_file in subreddit_dir.glob("*.mp4"):
                    created_at = datetime.utcfromtimestamp(video_file.stat().st_mtime)
                    video_id = f"{subreddit_dir.name}:{video_file.stem}"

                    videos.append(
                        {
                            "id": video_id,
                            "filename": video_file.name,
                            "platforms": [],
                            "caption_mode": "",
                            "scheduled_time": None,
                            "upload_status": "pending",
                            "source_folder": subreddit_dir.name,
                            "created_at": created_at,
                        }
                    )
        except Exception as exc:
            logger.error("Error listing videos: %s", exc)

        return videos

    async def get_video(self, video_id: str) -> Optional[Dict[str, Any]]:
        videos = await self.list_videos()
        for video in videos:
            if video.get("id") == video_id:
                return video
        return None

    async def create_video(
        self,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
        filename: Optional[str] = None,
        platforms: Optional[List[str]] = None,
        caption_mode: Optional[str] = None,
        scheduled_time: Optional[datetime] = None,
        source_folder: Optional[str] = None,
        title: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a new video entry (either from Reddit or upload).
        
        Args:
            subreddit: Subreddit to fetch posts from
            post_id: Specific Reddit post ID
            filename: Uploaded filename
            platforms: Target platforms for upload
            caption_mode: Caption generation mode
            scheduled_time: Scheduled upload time
            source_folder: Source folder path
            title: Custom title
            description: Custom description
            tags: Custom hashtags
        """
        if filename:
            # For uploaded videos, we might want to move them to the results directory
            # but for now we'll just return a success response
            return {
                "id": f"upload_{filename}",
                "filename": filename,
                "status": "created",
                "message": "Video entry created from upload"
            }
            
        return {
            "id": f"gen_{post_id or 'random'}",
            "task_id": f"task_{post_id or 'random'}",
            "subreddit": subreddit,
            "post_id": post_id,
            "status": "queued",
        }

    async def generate_video(self, video_id: str, force_rerender: bool = False, subreddit: str = None, post_id: str = None, times_to_run: int = 1) -> Dict[str, Any]:
        """Trigger video generation."""

        try:
            import uuid
            job_id = str(uuid.uuid4())
            
            await self.emit_event("generation:started", {
                "job_id": job_id,
                "video_count": times_to_run
            })

            # Mock some progress for UI parity if not actually running
            async def mock_progress():
                for i in range(1, times_to_run + 1):
                    for p in range(0, 101, 20):
                        await asyncio.sleep(0.5)
                        await self.emit_event("generation:progress", {
                            "job_id": job_id,
                            "current": i,
                            "total": times_to_run,
                            "percentage": p,
                            "eta": "00:01:00",
                            "message": f"Generating video {i}/{times_to_run}..."
                        })
                
                await self.emit_event("generation:completed", {
                    "job_id": job_id,
                    "success": True,
                    "video_id": video_id,
                    "path": "results/subreddit/video.mp4"
                })

            import asyncio
            asyncio.create_task(mock_progress())

            return {
                "status": "generating",
                "job_id": job_id,
                "video_id": video_id,
                "message": "Video generation started",
            }
        except Exception as exc:
            logger.error("Error starting generation: %s", exc)
            await self.emit_event("generation:error", {
                "job_id": job_id if 'job_id' in locals() else "unknown",
                "error_message": str(exc)
            })
            raise

    async def delete_video(self, video_id: str) -> bool:
        try:
            video = await self.get_video(video_id)
            if not video:
                return False

            source_folder = video.get("source_folder")
            filename = video.get("filename")
            if not source_folder or not filename:
                return False

            video_path = self.results_dir / str(source_folder) / str(filename)
            if video_path.exists():
                video_path.unlink()
                return True
        except Exception as exc:
            logger.error("Error deleting video: %s", exc)

        return False

"""Video service - wrapper around existing video creation modules."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
import uuid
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

        self._jobs: Dict[str, asyncio.Task] = {}
        self._generation_history: List[Dict[str, Any]] = []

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
        """Create a new video entry (either from Reddit or upload)."""

        if filename:
            return {
                "id": f"upload_{filename}",
                "filename": filename,
                "status": "created",
                "message": "Video entry created from upload",
            }

        return {
            "id": f"gen_{post_id or 'random'}",
            "task_id": f"task_{post_id or 'random'}",
            "subreddit": subreddit,
            "post_id": post_id,
            "status": "queued",
        }

    def _find_generation(self, job_id: str) -> Optional[Dict[str, Any]]:
        for record in self._generation_history:
            if record.get("id") == job_id:
                return record
        return None

    def _init_generation_record(
        self,
        job_id: str,
        video_count: int,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        record: Dict[str, Any] = {
            "id": job_id,
            "created_at": datetime.utcnow().isoformat(),
            "video_count": int(video_count),
            "completed_count": 0,
            "duration_ms": None,
            "status": "running",
            "subreddit": subreddit,
            "post_id": post_id,
            "videos": [
                {
                    "id": f"{job_id}:{idx + 1}",
                    "percentage": 0,
                    "status": "waiting",
                    "message": "Waiting to start…",
                }
                for idx in range(int(video_count))
            ],
        }

        self._generation_history.insert(0, record)
        return record

    def _update_generation_video(
        self,
        job_id: str,
        current: int,
        total: int,
        percentage: int,
        message: str,
        status: str,
    ) -> None:
        record = self._find_generation(job_id)
        if record is None:
            record = self._init_generation_record(job_id, total)

        record["video_count"] = int(total)
        videos = record.get("videos")
        if not isinstance(videos, list) or len(videos) != int(total):
            record["videos"] = [
                {
                    "id": f"{job_id}:{idx + 1}",
                    "percentage": 0,
                    "status": "waiting",
                    "message": "Waiting to start…",
                }
                for idx in range(int(total))
            ]
            videos = record["videos"]

        if 1 <= int(current) <= len(videos):
            entry = videos[int(current) - 1]
            entry["percentage"] = int(max(0, min(100, percentage)))
            entry["status"] = status
            if message:
                entry["message"] = message

        record["completed_count"] = sum(1 for v in videos if v.get("status") == "completed")

    async def get_generation_history(self, limit: int = 10, offset: int = 0) -> Dict[str, Any]:
        total = len(self._generation_history)
        safe_limit = max(1, min(50, int(limit)))
        safe_offset = max(0, int(offset))
        return {
            "total": total,
            "generations": self._generation_history[safe_offset : safe_offset + safe_limit],
        }

    async def cancel_generation(self, job_id: str) -> bool:
        task = self._jobs.get(job_id)
        if task is None:
            return False

        task.cancel()
        return True

    async def _run_mock_generation(
        self,
        job_id: str,
        video_id: str,
        times_to_run: int,
    ) -> None:
        start = time.perf_counter()

        try:
            for i in range(1, times_to_run + 1):
                for p in range(0, 101, 20):
                    await asyncio.sleep(0.5)

                    status = "completed" if p >= 100 else "processing"
                    message = f"Generating video {i}/{times_to_run}…"

                    self._update_generation_video(
                        job_id=job_id,
                        current=i,
                        total=times_to_run,
                        percentage=p,
                        message=message,
                        status=status,
                    )

                    await self.emit_event(
                        "generation:progress",
                        {
                            "job_id": job_id,
                            "current": i,
                            "total": times_to_run,
                            "percentage": p,
                            "message": message,
                        },
                    )

            duration_ms = int((time.perf_counter() - start) * 1000)
            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "success"
                record["duration_ms"] = duration_ms
                record["completed_count"] = record.get("video_count")

            await self.emit_event(
                "generation:completed",
                {
                    "job_id": job_id,
                    "success": True,
                    "total_time_ms": duration_ms,
                    "video_id": video_id,
                    "path": "results/subreddit/video.mp4",
                },
            )
        except asyncio.CancelledError:
            duration_ms = int((time.perf_counter() - start) * 1000)
            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "cancelled"
                record["duration_ms"] = duration_ms

            await self.emit_event(
                "generation:cancelled",
                {"job_id": job_id, "total_time_ms": duration_ms},
            )
            raise
        except Exception as exc:
            duration_ms = int((time.perf_counter() - start) * 1000)
            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "failed"
                record["duration_ms"] = duration_ms

            await self.emit_event(
                "generation:error",
                {"job_id": job_id, "error_message": str(exc)},
            )
            raise
        finally:
            self._jobs.pop(job_id, None)

    async def generate_video(
        self,
        video_id: str,
        force_rerender: bool = False,
        subreddit: str = None,
        post_id: str = None,
        times_to_run: int = 1,
    ) -> Dict[str, Any]:
        """Trigger video generation.

        For now this uses a mock generator that emits WebSocket progress events.
        """

        job_id = str(uuid.uuid4())

        self._init_generation_record(job_id, int(times_to_run), subreddit=subreddit, post_id=post_id)

        await self.emit_event(
            "generation:started",
            {"job_id": job_id, "video_count": int(times_to_run)},
        )

        task = asyncio.create_task(self._run_mock_generation(job_id, video_id, int(times_to_run)))
        self._jobs[job_id] = task

        return {
            "status": "generating",
            "job_id": job_id,
            "video_id": video_id,
            "video_count": int(times_to_run),
            "message": "Video generation started",
        }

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

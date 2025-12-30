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
import subprocess
import json

from backend.utils.runtime import app_root

import_root = app_root()
sys.path.insert(0, str(import_root))

from backend.services.base_service import BaseService
from backend.utils.video_utils import extract_video_metadata, watch_for_new_videos

logger = logging.getLogger("backend.video_service")


class VideoService(BaseService):
    """Service for video operations."""

    def __init__(self) -> None:
        super().__init__()
        logger.info("[VideoService] Initializing VideoService")
        override = os.getenv("VIDEOMAKER2_RESULTS_DIR")
        if override:
            self.results_dir = Path(override).expanduser().resolve()
        else:
            self.results_dir = (Path.cwd() / "results").resolve()
        
        logger.info(f"[VideoService] Results directory: {self.results_dir}")
        logger.debug(f"[VideoService] Available attributes: {dir(self)}")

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
        logger.debug(f"[VideoService] _update_generation_video: job_id={job_id}, current={current}/{total}, progress={percentage}%, status={status}")
        record = self._find_generation(job_id)
        if record is None:
            logger.debug(f"[VideoService] Record not found for job_id={job_id}, initializing new one")
            record = self._init_generation_record(job_id, total)

        record["video_count"] = int(total)
        videos = record.get("videos")
        if not isinstance(videos, list) or len(videos) != int(total):
            logger.debug(f"[VideoService] Re-initializing videos list for record {job_id}")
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
        if status == "completed" and int(current) == int(total) and percentage >= 100:
            logger.info(f"[VideoService] Job {job_id} marked as completed in history")
            record["status"] = "success"

    async def get_generation_history(self, limit: int = 10, offset: int = 0) -> Dict[str, Any]:
        total = len(self._generation_history)
        safe_limit = max(1, min(50, int(limit)))
        safe_offset = max(0, int(offset))
        return {
            "total": total,
            "generations": self._generation_history[safe_offset : safe_offset + safe_limit],
        }

    async def cancel_generation(self, job_id: str) -> bool:
        logger.info(f"[VideoService] cancel_generation() called for job_id={job_id}")
        task = self._jobs.get(job_id)
        if task is None:
            logger.warning(f"[VideoService] No active job found with job_id={job_id}")
            return False

        logger.info(f"[VideoService] Found job in _jobs dict, cancelling task...")
        task.cancel()

        try:
            # Wait for task cancellation to propagate with timeout
            await asyncio.wait_for(task, timeout=30.0)
            logger.info(f"[VideoService] Task {job_id} cancelled successfully")
            return True
        except asyncio.CancelledError:
            # Expected outcome - task was successfully cancelled
            logger.info(f"[VideoService] Task {job_id} cancellation confirmed via CancelledError")
            return True
        except asyncio.TimeoutError:
            # Task didn't complete cancellation within timeout
            logger.warning(f"[VideoService] Task {job_id} cancellation timed out after 30 seconds")
            return False
        except Exception as exc:
            # Log any other unexpected errors during cancellation
            logger.error(f"[VideoService] Error during task {job_id} cancellation: {exc}", exc_info=True)
            return False
        finally:
            # Ensure task is removed from jobs dict regardless of outcome
            self._jobs.pop(job_id, None)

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

    async def _run_real_generation(
        self,
        job_id: str,
        video_id: str,
        times_to_run: int,
        subreddit: Optional[str] = None,
        post_id: Optional[str] = None,
    ) -> None:
        """Run real video generation using main.py.
        
        Args:
            job_id: Unique job identifier
            video_id: Video identifier
            times_to_run: Number of videos to generate
            subreddit: Target subreddit
            post_id: Specific post ID
        """
        start_time = time.perf_counter()
        baseline_time = time.time()  # Track files created after this time
        
        logger.info(f"[VideoService] [_run_real_generation:{job_id}] Starting generation for subreddit={subreddit}, post_id={post_id}, times_to_run={times_to_run}")
        
        try:
            # Get configuration from config service
            logger.debug(f"[VideoService] [_run_real_generation:{job_id}] Accessing config from config_service")
            config_data = await self.config_service.get_config()
            config_settings = config_data.get("settings", {})
            logger.debug(f"[VideoService] [_run_real_generation:{job_id}] Configuration loaded")
            
            # Prepare arguments for main.py
            args = ["main.py"]
            
            # Add times-to-run argument
            if times_to_run > 1:
                args.extend(["--times-to-run", str(times_to_run)])
            
            logger.info(f"[VideoService] [_run_real_generation:{job_id}] Building subprocess command: {sys.executable} {' '.join(args)}")
            
            # Start the subprocess using asyncio for better integration
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                *args,
                cwd=str(import_root),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            logger.info(f"[VideoService] [_run_real_generation:{job_id}] Subprocess started with PID={process.pid}")
            
            # Monitor the process output in real-time
            async def monitor_stdout(stream):
                while True:
                    line = await stream.readline()
                    if not line:
                        break
                    line_str = line.decode().strip()
                    logger.debug(f"[VideoService] [_run_real_generation:{job_id}] [main.py] {line_str}")
                    
                    # Parse progress information from main.py output
                    current_video = 1
                    total_videos = times_to_run
                    percentage = 0
                    message = line_str
                    
                    # Try to extract progress from known patterns
                    if "STEP_COMPLETE:" in line_str:
                        parts = line_str.split()
                        if len(parts) >= 3:
                            step_name = parts[1]
                            # step_percentage = parts[2] # Unused but available
                            
                            # Map steps to approximate percentages
                            step_map = {
                                "GET_THREADS": 10,
                                "TTS": 30,
                                "SCREENSHOTS": 50,
                                "BACKGROUND": 70,
                                "VIDEO_COMPLETE": 100
                            }
                            
                            if step_name in step_map:
                                percentage = step_map[step_name]
                                message = f"{step_name.replace('_', ' ').title()}"
                    elif "BATCH_START:" in line_str:
                        message = "Starting batch generation"
                    elif "On the" in line_str and "iteration of" in line_str:
                        # Extract current iteration
                        try:
                            parts = line_str.split()
                            for i, part in enumerate(parts):
                                if part == "the" and i + 1 < len(parts):
                                    current_str = parts[i + 1].rstrip("stndrh")
                                    current_video = int(current_str)
                                    break
                        except Exception:
                            pass
                        message = f"Generating video {current_video}/{total_videos}"
                    elif "VIDEO_COMPLETE:" in line_str:
                        try:
                            current_video = int(line_str.split()[-1])
                        except Exception:
                            current_video = 1
                        percentage = 100
                        message = f"Video {current_video} completed"
                    
                    # Update progress for current video
                    status = "completed" if percentage >= 100 else "processing"
                    
                    self._update_generation_video(
                        job_id=job_id,
                        current=current_video,
                        total=total_videos,
                        percentage=percentage,
                        message=message,
                        status=status,
                    )
                    
                    await self.emit_event(
                        "generation:progress",
                        {
                            "job_id": job_id,
                            "current": current_video,
                            "total": total_videos,
                            "percentage": percentage,
                            "message": message,
                        },
                    )
                    
                    # Check for newly created video files
                    if percentage >= 100:
                        await self._check_for_completed_videos(job_id, current_video, baseline_time)

            async def monitor_stderr(stream):
                while True:
                    line = await stream.readline()
                    if not line:
                        break
                    line_str = line.decode().strip()
                    logger.error(f"[VideoService] [_run_real_generation:{job_id}] [main.py Error] {line_str}")

            # Run monitors and wait for process
            await asyncio.gather(
                monitor_stdout(process.stdout),
                monitor_stderr(process.stderr),
                process.wait()
            )
            
            return_code = process.returncode
            
            if return_code != 0:
                logger.error(f"[VideoService] [_run_real_generation:{job_id}] main.py failed with return code {return_code}")
                
                # Update status to failed
                record = self._find_generation(job_id)
                if record is not None:
                    record["status"] = "failed"
                
                await self.emit_event(
                    "generation:error",
                    {
                        "job_id": job_id,
                        "error_message": f"main.py failed with return code {return_code}"
                    },
                )
                raise Exception(f"main.py failed with return code {return_code}")
            
            # Final completion
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.info(f"[VideoService] [_run_real_generation:{job_id}] Generation completed successfully in {duration_ms}ms")
            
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
                },
            )
            
        except asyncio.CancelledError:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.info(f"[VideoService] [_run_real_generation:{job_id}] Generation cancelled after {duration_ms}ms")
            
            record = self._find_generation(job_id)
            if record is not None:
                record["status"] = "cancelled"
                record["duration_ms"] = duration_ms
            
            # Terminate process if it's still running
            try:
                if process and process.returncode is None:
                    logger.info(f"[VideoService] [_run_real_generation:{job_id}] Terminating subprocess PID={process.pid}")
                    process.terminate()
                    await process.wait()
            except NameError:
                pass
            
            await self.emit_event(
                "generation:cancelled",
                {"job_id": job_id, "total_time_ms": duration_ms},
            )
            raise
        except Exception as exc:
            duration_ms = int((time.perf_counter() - start_time) * 1000)
            logger.error(f"[VideoService] [_run_real_generation:{job_id}] Generation failed: {exc}", exc_info=True)
            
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

    async def _check_for_completed_videos(
        self, job_id: str, video_index: int, baseline_time: float
    ) -> None:
        """Check for newly completed video files and update metadata.
        
        Args:
            job_id: Job identifier
            video_index: Index of the video that just completed
            baseline_time: Only consider files created after this time
        """
        try:
            # Look for new video files in the results directory
            new_videos = watch_for_new_videos(self.results_dir, baseline_time, timeout=5)
            
            if new_videos:
                # Sort by creation time to get the most recent
                new_videos.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                latest_video = new_videos[0]
                
                # Extract metadata
                metadata = extract_video_metadata(latest_video)
                if metadata:
                    # Update the generation record with video metadata
                    record = self._find_generation(job_id)
                    if record and "videos" in record:
                        videos = record["videos"]
                        if video_index > 0 and video_index <= len(videos):
                            video_entry = videos[video_index - 1]
                            video_entry.update({
                                "filename": metadata.get("filename"),
                                "file_size_mb": metadata.get("file_size_mb"),
                                "duration_seconds": metadata.get("duration_seconds"),
                                "path": metadata.get("path"),
                                "status": "completed",
                                "percentage": 100,
                                "message": f"Video completed: {metadata.get('filename')}"
                            })
                            
                            # Update the message to include metadata
                            await self.emit_event(
                                "generation:progress",
                                {
                                    "job_id": job_id,
                                    "current": video_index,
                                    "total": len(videos),
                                    "percentage": 100,
                                    "message": f"Video {video_index} completed: {metadata.get('filename')} ({metadata.get('file_size_mb')} MB, {metadata.get('duration_seconds')}s)",
                                },
                            )
        
        except Exception as e:
            logger.error(f"Error checking for completed videos: {e}")

    async def generate_video(
        self,
        video_id: str,
        force_rerender: bool = False,
        subreddit: str = None,
        post_id: str = None,
        times_to_run: int = 1,
    ) -> Dict[str, Any]:
        """Trigger video generation.

        Uses real video generation via main.py with WebSocket progress events.
        """
        logger.info(f"[VideoService] generate_video() called with subreddit='{subreddit}', post_id='{post_id}', times_to_run={times_to_run}")

        job_id = str(uuid.uuid4())
        logger.debug(f"[VideoService] Initializing generation record: job_id={job_id}, video_count={times_to_run}")

        self._init_generation_record(job_id, int(times_to_run), subreddit=subreddit, post_id=post_id)

        await self.emit_event(
            "generation:started",
            {"job_id": job_id, "video_count": int(times_to_run)},
        )

        # Use real generation instead of mock
        logger.debug(f"[VideoService] Starting _run_real_generation() task for job_id={job_id}")
        task = asyncio.create_task(
            self._run_real_generation(
                job_id, 
                video_id, 
                int(times_to_run),
                subreddit=subreddit,
                post_id=post_id
            )
        )
        self._jobs[job_id] = task

        response = {
            "status": "generating",
            "job_id": job_id,
            "video_id": video_id,
            "video_count": int(times_to_run),
            "message": "Video generation started",
        }
        logger.info(f"[VideoService] generate_video() returning: {response}")
        return response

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

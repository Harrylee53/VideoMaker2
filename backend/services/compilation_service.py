import asyncio
import os
import sys
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path
import uuid
from backend.services.base_service import BaseService
from backend.api.models.compilation import CompilationConfig, CompilationJob
from backend.utils.runtime import app_root

class CompilationService(BaseService):
    def __init__(self, config_service: Optional[Any] = None):
        super().__init__(config_service=config_service)
        self.results_dir = app_root() / "results"
        self.compilations_dir = self.results_dir / "compilations"
        self.compilations_dir.mkdir(parents=True, exist_ok=True)
        self.jobs: Dict[str, CompilationJob] = {}

    async def get_compilation_config(self) -> CompilationConfig:
        config_data = await self.get_config("compilations")
        # Handle empty dict or missing fields by using defaults from CompilationConfig
        return CompilationConfig(**config_data)

    async def update_compilation_config(self, config: CompilationConfig) -> Dict[str, Any]:
        return await self.update_config("compilations", config.dict())

    async def list_available_videos(self) -> List[Dict[str, Any]]:
        videos = []
        if not self.results_dir.exists():
            return videos
        
        for subreddit_dir in self.results_dir.iterdir():
            if not subreddit_dir.is_dir() or subreddit_dir.name == "compilations":
                continue
            for video_file in subreddit_dir.glob("*.mp4"):
                videos.append({
                    "id": f"{subreddit_dir.name}/{video_file.name}",
                    "path": str(video_file),
                    "filename": video_file.name,
                    "folder": subreddit_dir.name,
                    "created_at": datetime.fromtimestamp(video_file.stat().st_mtime).isoformat()
                })
        
        # Sort by date descending
        videos.sort(key=lambda x: x["created_at"], reverse=True)
        return videos

    async def start_compilation(self, video_paths: List[str]) -> CompilationJob:
        job_id = str(uuid.uuid4())
        job = CompilationJob(
            job_id=job_id,
            status="running",
            video_paths=video_paths,
            created_at=datetime.utcnow()
        )
        self.jobs[job_id] = job
        
        # Start background task
        asyncio.create_task(self._run_compilation(job_id))
        
        return job

    async def _run_compilation(self, job_id: str):
        job = self.jobs[job_id]
        try:
            from compilations_generator import assemble_compilation
            config = await self.get_compilation_config()
            
            output_filename = f"compilation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
            output_path = self.compilations_dir / output_filename
            temp_dir = app_root() / "temp" / "compilations"
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            content_paths = [Path(p) for p in job.video_paths]
            
            # Since assemble_compilation writes to stdout, we could theoretically 
            # redirect stdout but that's messy in a multi-threaded env.
            # For now, we'll just emit a "started" event and wait for completion.
            
            await self.emit_event("compilation:progress", {
                "job_id": job_id,
                "status": "starting",
                "progress": 0,
                "current_clip": 0,
                "total_clips": len(content_paths),
                "message": "Starting assembly..."
            }, channel="progress")

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, 
                lambda: assemble_compilation(
                    Path(config.intro_custom_path) if config.intro_custom_path else None,
                    content_paths,
                    output_path,
                    temp_dir,
                    width=config.width,
                    height=config.height,
                    fps=config.target_fps,
                    pause_seconds=config.pause_seconds,
                    use_crf=True,
                    crf=23,
                    bitrate="8M",
                    audio_bitrate="192k",
                    preset=config.encoder_preset,
                    video_codec=config.video_codec
                )
            )
            
            job.status = "completed"
            job.progress = 100
            job.output_path = str(output_path)
            job.completed_at = datetime.utcnow()
            
            await self.emit_event("compilation:completed", {
                "job_id": job_id,
                "output_path": str(output_path),
                "duration": 0 # Would need to calculate
            }, channel="progress")
            
        except Exception as e:
            job.status = "failed"
            job.error = str(e)
            await self.emit_event("compilation:error", {
                "job_id": job_id,
                "error_message": str(e)
            }, channel="progress")

    async def get_job(self, job_id: str) -> Optional[CompilationJob]:
        return self.jobs.get(job_id)

    async def list_jobs(self) -> List[CompilationJob]:
        return list(self.jobs.values())

    async def cancel_job(self, job_id: str) -> bool:
        if job_id in self.jobs and self.jobs[job_id].status == "running":
            # Real cancellation is hard with the current synchronous assemble_compilation
            self.jobs[job_id].status = "failed"
            self.jobs[job_id].error = "Cancelled by user"
            return True
        return False

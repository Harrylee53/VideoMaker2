"""Persistent campaign planning and managed generation/upload orchestration."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


FINAL_CAMPAIGN_STATES = {"queued", "completed", "cancelled", "failed", "interrupted"}


class CampaignService:
    """Store campaign documents in SQLite and run their managed background work."""

    def __init__(self, video_service: Any, upload_workflow: Any, credential_store: Any) -> None:
        data_override = os.getenv("VIDEOMAKER2_DATA_DIR")
        if data_override:
            data_root = Path(data_override).expanduser().resolve()
        else:
            from backend.utils.user_data import resolve_user_data_paths

            data_root = resolve_user_data_paths().data_dir
        data_root.mkdir(parents=True, exist_ok=True)
        self.database_path = data_root / "campaigns.sqlite3"
        self.video_service = video_service
        self.upload_workflow = upload_workflow
        self.credential_store = credential_store
        self._lock = threading.RLock()
        self._tasks: Dict[str, asyncio.Task] = {}
        self._initialize_database()
        self._recover_interrupted()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS campaigns (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    document TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_campaign_status ON campaigns(status)")

    def _recover_interrupted(self) -> None:
        """Make an unsafe in-flight process explicit after a backend restart."""
        for campaign in self.list_campaigns():
            if campaign["status"] in {"generating", "preparing_uploads"}:
                campaign["status"] = "interrupted"
                campaign["last_error"] = "Backend restarted during generation. Retry to continue safely."
                self._save(campaign)

    def _save(self, document: Dict[str, Any]) -> Dict[str, Any]:
        document["updated_at"] = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as connection:
            connection.execute(
                """INSERT INTO campaigns(id, name, status, created_at, updated_at, document)
                   VALUES(?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     name=excluded.name, status=excluded.status,
                     updated_at=excluded.updated_at, document=excluded.document""",
                (
                    document["id"], document["name"], document["status"],
                    document["created_at"], document["updated_at"],
                    json.dumps(document, separators=(",", ":")),
                ),
            )
        return document

    def list_campaigns(self) -> list[Dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute("SELECT document FROM campaigns ORDER BY created_at DESC").fetchall()
        return [self._reconcile(json.loads(row["document"])) for row in rows]

    def get_campaign(self, campaign_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as connection:
            row = connection.execute("SELECT document FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        return self._reconcile(json.loads(row["document"])) if row else None

    def _reconcile(self, document: Dict[str, Any]) -> Dict[str, Any]:
        """Reflect persisted upload job transitions in campaign/item status."""
        if document.get("status") not in {"queued", "completed"}:
            return document
        changed = False
        for item in document.get("items", []):
            job_ids = item.get("upload_job_ids", [])
            if not job_ids:
                continue
            jobs = [self.upload_workflow.manager.get_job(job_id) for job_id in job_ids]
            statuses = {job.status.value for job in jobs if job is not None}
            next_status = item.get("status")
            if "failed" in statuses:
                next_status = "failed"
            elif statuses and statuses <= {"completed"}:
                next_status = "completed"
            elif statuses & {"uploading", "processing", "authenticating", "preparing"}:
                next_status = "publishing"
            elif statuses:
                next_status = "queued"
            if next_status != item.get("status"):
                item["status"] = next_status
                changed = True
        if document.get("items") and all(item["status"] in {"completed", "ready"} for item in document["items"]):
            if document["status"] != "completed":
                document["status"] = "completed"
                changed = True
        elif any(item["status"] == "failed" for item in document.get("items", [])):
            if document["status"] != "failed":
                document["status"] = "failed"
                document["last_error"] = "One or more scheduled uploads failed."
                changed = True
        if changed:
            self._save(document)
        return document

    @staticmethod
    def _timezone(name: str) -> ZoneInfo:
        try:
            return ZoneInfo(name)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"Unknown timezone: {name}") from error

    @classmethod
    def _planned_times(cls, start_at: datetime, count: int, cadence: str, timezone_name: str) -> Iterable[datetime]:
        zone = cls._timezone(timezone_name)
        current = start_at.replace(tzinfo=zone) if start_at.tzinfo is None else start_at.astimezone(zone)
        produced = 0
        while produced < count:
            if cadence != "weekdays" or current.weekday() < 5:
                yield current
                produced += 1
            current += timedelta(days=7 if cadence == "weekly" else 1)

    def create_campaign(self, values: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        campaign_id = uuid.uuid4().hex
        planned = list(self._planned_times(
            values["start_at"], values["video_count"], values["cadence"], values["timezone"]
        ))
        document = {
            **values,
            "start_at": values["start_at"].isoformat(),
            "id": campaign_id,
            "status": "planned",
            "created_at": now,
            "updated_at": now,
            "generation_job_id": None,
            "last_error": None,
            "items": [
                {
                    "id": f"{campaign_id}:{index}",
                    "index": index,
                    "scheduled_at": scheduled.astimezone(timezone.utc).isoformat(),
                    "status": "planned",
                    "video_id": None,
                    "video_path": None,
                    "upload_job_ids": [],
                    "error": None,
                }
                for index, scheduled in enumerate(planned, start=1)
            ],
        }
        return self._save(document)

    def update_campaign(self, campaign_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        document = self.get_campaign(campaign_id)
        if document is None:
            raise KeyError(campaign_id)
        if document["status"] not in {"planned", "failed", "interrupted", "cancelled"}:
            raise ValueError("Only planned or stopped campaigns can be edited")
        document.update({key: value for key, value in updates.items() if value is not None})
        return self._save(document)

    def delete_campaign(self, campaign_id: str) -> bool:
        document = self.get_campaign(campaign_id)
        if not document:
            return False
        if document["status"] not in FINAL_CAMPAIGN_STATES | {"planned"}:
            raise ValueError("Cancel the campaign before deleting it")
        with self._connect() as connection:
            connection.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))
        return True

    def _resolve_accounts(self, document: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        catalog = self.credential_store.list_accounts()
        resolved: Dict[str, Dict[str, Any]] = {}
        for platform in document["platforms"]:
            requested = document.get("accounts", {}).get(platform)
            account = next((item for item in catalog.get(platform, []) if item["configured"] and (
                item["id"] == requested if requested else item["is_default"]
            )), None)
            if not account:
                raise ValueError(f"Configure a valid {platform} account before running this campaign")
            resolved[platform] = account
        return resolved

    async def start_campaign(self, campaign_id: str) -> Dict[str, Any]:
        document = self.get_campaign(campaign_id)
        if document is None:
            raise KeyError(campaign_id)
        if document["status"] not in {"planned", "failed", "interrupted"}:
            raise ValueError("Campaign is already running or queued")
        accounts = self._resolve_accounts(document) if document["platforms"] else {}
        response = await self.video_service.generate_video(
            video_id=f"campaign_{campaign_id}",
            subreddit=document["subreddit"],
            times_to_run=len(document["items"]),
            max_parallel=document["max_parallel"],
            hardware_acceleration=document.get("hardware_acceleration", "auto"),
        )
        document["status"] = "generating"
        document["generation_job_id"] = response["job_id"]
        document["last_error"] = None
        for item in document["items"]:
            item.update({"status": "generating", "error": None, "upload_job_ids": []})
        self._save(document)
        task = asyncio.create_task(self._monitor_generation(campaign_id, accounts))
        self._tasks[campaign_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(campaign_id, None))
        return document

    def _result_paths(self, record: Dict[str, Any], started_at: datetime) -> list[Path]:
        paths = []
        for video in record.get("videos", []):
            raw = video.get("path")
            if raw and Path(raw).is_file() and Path(raw) not in paths:
                paths.append(Path(raw))
        if len(paths) < len(record.get("videos", [])):
            candidates = [
                path for path in self.video_service.results_dir.rglob("*.mp4")
                if datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) >= started_at
            ]
            for path in sorted(candidates, key=lambda item: item.stat().st_mtime):
                if path not in paths:
                    paths.append(path)
        return paths

    async def _monitor_generation(self, campaign_id: str, accounts: Dict[str, Dict[str, Any]]) -> None:
        document = self.get_campaign(campaign_id)
        if not document:
            return
        started_at = datetime.now(timezone.utc) - timedelta(seconds=2)
        try:
            while True:
                await asyncio.sleep(2)
                record = self.video_service._find_generation(document["generation_job_id"])
                if not record or record.get("status") == "running":
                    continue
                if record.get("status") != "success":
                    raise RuntimeError(f"Generation ended with status {record.get('status', 'unknown')}")
                paths = self._result_paths(record, started_at)
                if len(paths) < len(document["items"]):
                    raise RuntimeError("Generation completed but not all output videos could be identified")
                document["status"] = "preparing_uploads"
                self._save(document)
                for item, path in zip(document["items"], paths):
                    relative = path.resolve().relative_to(self.video_service.results_dir.resolve())
                    item["video_path"] = str(path)
                    item["video_id"] = f"{relative.parent.as_posix()}:{path.stem}"
                    title = document["title_template"].format(
                        index=item["index"], subreddit=document["subreddit"]
                    )
                    description = document["description_template"].format(
                        index=item["index"], subreddit=document["subreddit"]
                    )
                    jobs = self.upload_workflow.queue_video_for_platforms(
                        video_path=str(path),
                        reddit_obj={"thread_title": title, "subreddit": document["subreddit"], "thread_id": item["video_id"]},
                        platform_list=document["platforms"],
                        schedule_time=datetime.fromisoformat(item["scheduled_at"]),
                        account_map=accounts,
                        job_metadata={"campaign_id": campaign_id, "campaign_item_id": item["id"], "video_id": item["video_id"]},
                    ) if document["platforms"] else []
                    for job in jobs:
                        job.title = title
                        job.description = description
                        job.tags = document["tags"]
                    item["upload_job_ids"] = [job.job_id for job in jobs]
                    item["status"] = "queued" if jobs else "ready"
                    self._save(document)
                self.upload_workflow.manager.save_state()
                if document["auto_start_uploads"] and document["platforms"] and not self.upload_workflow.manager.running:
                    self.upload_workflow.start_upload_workers(min(2, len(document["platforms"])))
                document["status"] = "queued" if document["platforms"] else "completed"
                self._save(document)
                return
        except asyncio.CancelledError:
            return
        except Exception as error:
            document = self.get_campaign(campaign_id) or document
            document["status"] = "failed"
            document["last_error"] = str(error)
            for item in document["items"]:
                if item["status"] in {"planned", "generating"}:
                    item["status"] = "failed"
                    item["error"] = str(error)
            self._save(document)

    async def cancel_campaign(self, campaign_id: str) -> Dict[str, Any]:
        document = self.get_campaign(campaign_id)
        if document is None:
            raise KeyError(campaign_id)
        task = self._tasks.pop(campaign_id, None)
        if task:
            task.cancel()
        job_id = document.get("generation_job_id")
        if job_id and job_id in self.video_service._jobs:
            await self.video_service.cancel_generation(job_id)
        for item in document["items"]:
            for upload_id in item.get("upload_job_ids", []):
                self.upload_workflow.manager.cancel_job(upload_id)
            if item["status"] not in {"ready", "completed"}:
                item["status"] = "cancelled"
        document["status"] = "cancelled"
        return self._save(document)

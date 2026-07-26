"""WebSocket connection manager.

This module provides a resilient, typed WebSocket manager used by the FastAPI
server for real-time updates (status, logs, progress).

Key features:
- Multiple connection channels ("status", "logs", "progress")
- Broadcast helpers for common message shapes
- Backlog/history so reconnecting clients can catch up
- Thread-safe publishing for background worker threads
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections import defaultdict, deque
from datetime import datetime
from typing import Any, Deque, Dict, Optional, Set

try:
    from fastapi import WebSocket
except Exception:  # pragma: no cover
    WebSocket = Any  # type: ignore

logger = logging.getLogger("backend.websocket")


DEFAULT_CONNECTION_TYPES = ("status", "logs", "progress")


class ConnectionManager:
    def __init__(self, backlog_size: int = 200) -> None:
        self.active_connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._backlog: Dict[str, Deque[Dict[str, Any]]] = defaultdict(
            lambda: deque(maxlen=backlog_size)
        )

        self._connections_lock = threading.Lock()
        self._backlog_lock = threading.Lock()

        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _ensure_loop(self) -> Optional[asyncio.AbstractEventLoop]:
        if self._loop and self._loop.is_running():
            return self._loop

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return self._loop

        self._loop = loop
        return loop

    async def connect(self, websocket: WebSocket, connection_type: str) -> None:
        """Register a new WebSocket connection and replay backlog."""

        self._ensure_loop()

        with self._connections_lock:
            self.active_connections[connection_type].add(websocket)
            count = len(self.active_connections[connection_type])

        logger.debug("Client connected to %s. Total: %s", connection_type, count)

        with self._backlog_lock:
            backlog_snapshot = list(self._backlog[connection_type])

        for item in backlog_snapshot:
            try:
                await websocket.send_json(item)
            except Exception:
                break

    async def disconnect(self, websocket: WebSocket, connection_type: str) -> None:
        """Unregister a WebSocket connection."""

        with self._connections_lock:
            self.active_connections[connection_type].discard(websocket)
            count = len(self.active_connections[connection_type])

        logger.debug("Client disconnected from %s. Total: %s", connection_type, count)

    async def broadcast(self, message: Dict[str, Any], connection_type: str) -> None:
        """Broadcast a message to all clients of a specific type."""

        self._ensure_loop()

        with self._backlog_lock:
            self._backlog[connection_type].append(message)

        with self._connections_lock:
            connections = list(self.active_connections[connection_type])

        if not connections:
            return

        stale: list[WebSocket] = []
        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as exc:
                logger.debug(
                    "Error sending to %s connection; dropping client: %s",
                    connection_type,
                    exc,
                )
                stale.append(connection)

        if stale:
            with self._connections_lock:
                for connection in stale:
                    self.active_connections[connection_type].discard(connection)

    def publish(self, message: Dict[str, Any], connection_type: str) -> None:
        """Thread-safe broadcast.

        Upload processing runs in background threads. This helper schedules the
        broadcast onto the ASGI event loop when possible.
        """

        loop = self._ensure_loop()
        if loop and loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast(message, connection_type), loop)
            return

        with self._backlog_lock:
            self._backlog[connection_type].append(message)

    async def broadcast_status(
        self,
        upload_id: str,
        status: str,
        progress: int = 0,
        message: str = "",
        platform: Optional[str] = None,
        event_type: Optional[str] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "status_update",
            "data": {
                "upload_id": upload_id,
                "status": status,
                "progress": int(progress),
                "message": message,
            },
        }
        if platform is not None:
            payload["data"]["platform"] = platform
        if event_type is not None:
            payload["data"]["event_type"] = event_type

        await self.broadcast(payload, "status")

    async def broadcast_upload_event(self, event: Dict[str, Any]) -> None:
        """Broadcast upload-specific event to 'uploads' channel."""
        payload = {
            "type": "upload_event",
            "data": event
        }
        await self.broadcast(payload, "uploads")

    def publish_upload_event(self, event: Dict[str, Any]) -> None:
        """Thread-safe upload event broadcast."""
        payload = {
            "type": "upload_event",
            "data": event
        }
        self.publish(payload, "uploads")

    def publish_status(
        self,
        upload_id: str,
        status: str,
        progress: int = 0,
        message: str = "",
        platform: Optional[str] = None,
        event_type: Optional[str] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "status_update",
            "data": {
                "upload_id": upload_id,
                "status": status,
                "progress": int(progress),
                "message": message,
            },
        }
        if platform is not None:
            payload["data"]["platform"] = platform
        if event_type is not None:
            payload["data"]["event_type"] = event_type

        self.publish(payload, "status")

    async def broadcast_log(
        self,
        level: str,
        message: str,
        timestamp: Optional[str] = None,
        module: Optional[str] = None,
        stack_trace: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "log_entry",
            "data": {
                "level": level.upper(),
                "message": message,
                "timestamp": timestamp or datetime.now().isoformat(),
            },
        }
        if module is not None:
            payload["data"]["module"] = module
        if stack_trace is not None:
            payload["data"]["stack_trace"] = stack_trace
        if extra:
            payload["data"]["extra"] = extra

        await self.broadcast(payload, "logs")

    def publish_log(
        self,
        level: str,
        message: str,
        timestamp: Optional[str] = None,
        module: Optional[str] = None,
        stack_trace: Optional[str] = None,
        source: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "log_entry",
            "data": {
                "level": level.upper(),
                "message": message,
                "timestamp": timestamp or datetime.now().isoformat(),
            },
        }
        if module is not None:
            payload["data"]["module"] = module
        if stack_trace is not None:
            payload["data"]["stack_trace"] = stack_trace
        if source is not None:
            payload["data"]["source"] = source
        if extra:
            payload["data"]["extra"] = extra

        self.publish(payload, "logs")

    async def broadcast_progress(
        self,
        task_id: str,
        operation: str,
        percentage: int,
        message: str = "",
        results: Optional[Dict[str, Any]] = None,
        step: Optional[str] = None,
        details: Optional[str] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "progress_update",
            "data": {
                "task_id": task_id,
                "operation": operation,
                "percentage": int(percentage),
                "message": message,
            },
        }
        if results is not None:
            payload["data"]["results"] = results
        if step is not None:
            payload["data"]["step"] = step
        if details is not None:
            payload["data"]["details"] = details

        await self.broadcast(payload, "progress")

    def publish_progress(
        self,
        task_id: str,
        operation: str,
        percentage: int,
        message: str = "",
        results: Optional[Dict[str, Any]] = None,
        step: Optional[str] = None,
        details: Optional[str] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "progress_update",
            "data": {
                "task_id": task_id,
                "operation": operation,
                "percentage": int(percentage),
                "message": message,
            },
        }
        if results is not None:
            payload["data"]["results"] = results
        if step is not None:
            payload["data"]["step"] = step
        if details is not None:
            payload["data"]["details"] = details

        self.publish(payload, "progress")

    async def broadcast_queue_update(self) -> None:
        await self.broadcast({"type": "queue_update"}, "status")

    def publish_queue_update(self) -> None:
        self.publish({"type": "queue_update"}, "status")

    def get_connection_count(self, connection_type: str) -> int:
        return len(self.active_connections[connection_type])

    def reset_for_tests(self) -> None:  # pragma: no cover
        with self._backlog_lock:
            self._backlog.clear()
        with self._connections_lock:
            self.active_connections.clear()
        self._loop = None


# Global instance used across the backend.
manager = ConnectionManager()

# Backwards-compatible alias.
WebSocketManager = ConnectionManager

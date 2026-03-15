"""Logs service - in-memory log buffer and optional WebSocket broadcasting."""

from __future__ import annotations

import logging
import traceback
from collections import deque
from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.utils.websocket_manager import manager

logger = logging.getLogger("backend.logs_service")


class LogsService:
    """Service for log retrieval."""

    def __init__(self, max_buffer_size: int = 1000):
        self.log_buffer: deque[Dict[str, Any]] = deque(maxlen=max_buffer_size)

    async def get_recent_logs(self, level: Optional[str] = None, source: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent logs from buffer."""
        logs = list(self.log_buffer)

        if level:
            level_upper = level.upper()
            logs = [log for log in logs if log.get("level") == level_upper]

        if source:
            logs = [log for log in logs if log.get("source") == source]

        return logs[-limit:]

    def add_log_entry(self, level: str, message: str, **kwargs: Any) -> None:
        """Add a log entry to the buffer."""
        entry = {
            "level": level.upper(),
            "message": message,
            "timestamp": kwargs.get("timestamp"),
            **kwargs,
        }
        self.log_buffer.append(entry)


class WebSocketLogHandler(logging.Handler):
    """Logging handler that captures records, buffers them, and broadcasts via WebSocket."""

    def __init__(self, logs_service: LogsService):
        super().__init__()
        self._logs_service = logs_service

    def emit(self, record: logging.LogRecord) -> None:
        if record.name.startswith("backend.websocket") or record.name.startswith("backend.logs_service"):
            return

        try:
            message = record.getMessage()
            timestamp = datetime.fromtimestamp(record.created).isoformat()

            stack_trace: Optional[str] = None
            if record.exc_info:
                stack_trace = "".join(traceback.format_exception(*record.exc_info))

            source = getattr(record, "source", "application")

            extra: Dict[str, Any] = {}
            # Preserve structured extras when present (our middleware uses `extra={...}`)
            for key in ("method", "path", "status", "duration_ms"):
                if hasattr(record, key):
                    extra[key] = getattr(record, key)

            entry: Dict[str, Any] = {
                "level": record.levelname,
                "message": message,
                "timestamp": timestamp,
                "module": record.name,
                "source": source,
            }
            if stack_trace:
                entry["stack_trace"] = stack_trace
            if extra:
                entry["extra"] = extra

            self._logs_service.add_log_entry(**entry)
            manager.publish_log(
                level=record.levelname,
                message=message,
                timestamp=timestamp,
                module=record.name,
                stack_trace=stack_trace,
                source=source,
                extra=extra or None,
            )
        except Exception:
            # Never let logging break the app.
            return

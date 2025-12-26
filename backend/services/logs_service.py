"""Logs service - reads and serves log files."""

import logging
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("backend.logs_service")


class LogsService:
    """Service for log retrieval."""

    def __init__(self, max_buffer_size: int = 1000):
        self.log_buffer: deque[Dict[str, Any]] = deque(maxlen=max_buffer_size)

    async def get_recent_logs(
        self, 
        level: Optional[str] = None, 
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent logs from buffer."""
        logs = list(self.log_buffer)

        # Filter by level if specified
        if level:
            level_upper = level.upper()
            logs = [log for log in logs if log.get("level") == level_upper]

        # Apply limit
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

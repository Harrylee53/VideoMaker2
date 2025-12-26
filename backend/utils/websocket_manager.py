"""WebSocket connection manager."""

import asyncio
import json
import logging
from typing import Any, Dict, Optional, Set

try:
    from fastapi import WebSocket
except Exception:  # pragma: no cover
    WebSocket = Any  # type: ignore


logger = logging.getLogger("backend.websocket")


class WebSocketManager:
    """Manage WebSocket connections and broadcast messages."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        logger.info("WebSocket connected (%s clients)", len(self._connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)
        logger.info("WebSocket disconnected (%s clients)", len(self._connections))

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Broadcast a JSON message to all clients."""
        payload = json.dumps(message, default=str)

        async with self._lock:
            connections = list(self._connections)

        if not connections:
            return

        stale: list[WebSocket] = []
        for ws in connections:
            try:
                await ws.send_text(payload)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)

    async def broadcast_status(
        self,
        event_type: str,
        data: Dict[str, Any],
        source: Optional[str] = None,
    ) -> None:
        """Broadcast status update message."""
        message = {
            "type": "status",
            "event": event_type,
            "source": source or "backend",
            "data": data,
        }
        await self.broadcast(message)

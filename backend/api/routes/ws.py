"""WebSocket endpoints."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.utils.websocket_manager import manager

router = APIRouter(tags=["websocket"])
logger = logging.getLogger("backend.ws")


def _parse_incoming_message(raw: str) -> Dict[str, Any]:
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    return {"type": raw}


async def _ws_loop(websocket: WebSocket, connection_type: str) -> None:
    await websocket.accept()
    await manager.connect(websocket, connection_type)

    # Send periodic pings to keep connection alive
    import asyncio
    
    async def send_periodic_pings():
        try:
            while True:
                await asyncio.sleep(25)  # Send ping every 25 seconds
                await websocket.send_json({"type": "ping"})
        except Exception:
            # Connection closed or error, stop sending pings
            pass
    
    # Start the ping task
    ping_task = asyncio.create_task(send_periodic_pings())
    
    try:
        while True:
            raw = await websocket.receive_text()
            data = _parse_incoming_message(raw)

            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket error (%s): %s", connection_type, exc)
    finally:
        # Cancel the ping task when the loop ends
        ping_task.cancel()
        try:
            await ping_task
        except asyncio.CancelledError:
            pass
        await manager.disconnect(websocket, connection_type)


@router.websocket("/ws/status")
@router.websocket("/api/v1/ws/status")
async def websocket_status(websocket: WebSocket):
    """Real-time upload/video status updates."""

    await _ws_loop(websocket, "status")


@router.websocket("/ws/logs")
@router.websocket("/api/v1/ws/logs")
async def websocket_logs(websocket: WebSocket):
    """Real-time log streaming."""

    await _ws_loop(websocket, "logs")


@router.websocket("/ws/progress")
@router.websocket("/api/v1/ws/progress")
async def websocket_progress(websocket: WebSocket):
    """Real-time progress updates (diagnostics/video generation/etc)."""

    await _ws_loop(websocket, "progress")


@router.websocket("/ws/uploads")
@router.websocket("/api/v1/ws/uploads")
async def websocket_uploads(websocket: WebSocket):
    """Real-time upload queue events."""
    await _ws_loop(websocket, "uploads")

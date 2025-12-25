"""WebSocket endpoints."""

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(tags=["websocket"])
logger = logging.getLogger("backend.ws")


@router.websocket("/ws/status")
async def websocket_status(websocket: WebSocket):
    """Real-time status updates via WebSocket."""
    manager = websocket.app.state.ws_manager
    await manager.connect(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            logger.debug(f"Received from client: {data}")
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await manager.disconnect(websocket)


@router.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    """Real-time logs via WebSocket."""
    manager = websocket.app.state.ws_manager
    await manager.connect(websocket)

    try:
        while True:
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await manager.disconnect(websocket)

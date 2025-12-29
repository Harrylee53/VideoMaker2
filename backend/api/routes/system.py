"""System control endpoints (shutdown, status, etc)."""

import logging
import os
import signal
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/system", tags=["system"])


class ShutdownRequest(BaseModel):
    """Request to shutdown the server."""
    confirm: bool = False


@router.post("/shutdown")
async def shutdown_server(request: ShutdownRequest):
    """Shutdown the server gracefully."""
    if not request.confirm:
        raise HTTPException(
            status_code=400,
            detail="Must set confirm=true to shutdown"
        )
    
    logger.info("Shutdown requested via API")
    
    # Schedule shutdown after response is sent
    import asyncio
    
    def _shutdown():
        try:
            logger.info("Initiating server shutdown...")
            # Send SIGTERM to own process for graceful shutdown
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    # Delay shutdown to allow response to be sent
    asyncio.get_event_loop().call_later(0.5, _shutdown)
    
    return {
        "success": True,
        "message": "Server shutdown initiated"
    }


@router.get("/paths")
async def get_system_paths(request: Request):
    """Return key filesystem paths used by the backend."""

    video_service = request.app.state.video_service
    config_service = request.app.state.config_service

    return {
        "results_dir": str(getattr(video_service, "results_dir", "")),
        "config_path": str(getattr(config_service, "config_path", "")),
    }


@router.get("/status")
async def get_system_status():
    """Get system status information."""
    return {
        "status": "running",
        "version": "3.3.0"
    }

"""System control endpoints."""

import logging
import os
import signal

from fastapi import APIRouter, Request

router = APIRouter(prefix="/system", tags=["system"])

logger = logging.getLogger("backend.system")


@router.post("/shutdown")
async def shutdown(request: Request) -> dict:
    """Graceful shutdown of the backend server."""
    try:
        logger.info("Shutdown requested via API")
        
        # Send SIGTERM to self after response is sent
        def trigger_shutdown():
            import time
            time.sleep(1)  # Give time for response to be sent
            os.kill(os.getpid(), signal.SIGTERM)
        
        # Schedule shutdown in background
        import threading
        threading.Thread(target=trigger_shutdown, daemon=True).start()
        
        return {
            "success": True,
            "message": "Server shutdown initiated"
        }
    except Exception as exc:
        logger.error(f"Error during shutdown: {exc}")
        return {
            "success": False,
            "message": str(exc)
        }

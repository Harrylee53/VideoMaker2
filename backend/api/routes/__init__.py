"""API route handlers.

Routes import FastAPI decorators at module level, so they can only be imported
when FastAPI is installed. This module defers those imports to avoid errors.
"""

from __future__ import annotations


def _get_routers():
    """Get all route routers (requires FastAPI)."""
    from .videos import router as videos_router
    from .upload import router as upload_router
    from .config import router as config_router
    from .diagnostics import router as diagnostics_router
    from .logs import router as logs_router
    from .ws import router as ws_router
    from .backgrounds import router as backgrounds_router
    from .tts import router as tts_router
    from .compilation import router as compilation_router
    from .music import router as music_router
    from .subreddit import router as subreddit_router

    return {
        "videos_router": videos_router,
        "upload_router": upload_router,
        "config_router": config_router,
        "diagnostics_router": diagnostics_router,
        "logs_router": logs_router,
        "ws_router": ws_router,
        "backgrounds_router": backgrounds_router,
        "tts_router": tts_router,
        "compilation_router": compilation_router,
        "music_router": music_router,
        "subreddit_router": subreddit_router,
    }


# Only export when FastAPI available (called from app.py)
__all__ = [
    "videos_router",
    "upload_router",
    "config_router",
    "diagnostics_router",
    "logs_router",
    "ws_router",
    "backgrounds_router",
    "tts_router",
    "compilation_router",
    "music_router",
    "subreddit_router",
]

"""FastAPI application entry point.

This module is designed to be importable even when the backend dependencies
(FastAPI, Pydantic, etc.) are not installed. The real FastAPI app is only
constructed when those dependencies are available.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any, Dict

logger = logging.getLogger("backend.app")

try:
    from fastapi import APIRouter, FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from fastapi.staticfiles import StaticFiles

    _FASTAPI_AVAILABLE = True
except ImportError:  # pragma: no cover
    APIRouter = None  # type: ignore
    FastAPI = None  # type: ignore
    Request = None  # type: ignore
    CORSMiddleware = None  # type: ignore
    JSONResponse = None  # type: ignore
    StaticFiles = None  # type: ignore
    _FASTAPI_AVAILABLE = False


def create_app() -> Any:
    """Create and configure the FastAPI app (requires backend dependencies)."""

    if not _FASTAPI_AVAILABLE:  # pragma: no cover
        raise RuntimeError(
            "FastAPI is not installed. Install backend dependencies with: "
            "pip install -r backend/requirements.txt"
        )

    app = FastAPI(
        title="Reddit Video Maker Bot API",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_url, "http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            logger.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": getattr(response, "status_code", None),
                    "duration_ms": round(duration_ms, 2),
                },
            )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception):
        logger.exception("Unhandled exception", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"error": "internal_server_error", "detail": str(exc)},
        )

    @app.get("/api/health")
    async def health_check() -> Dict[str, Any]:
        return {"status": "ok"}

    from backend.api.routes.videos import router as videos_router
    from backend.api.routes.upload import router as upload_router
    from backend.api.routes.config import router as config_router
    from backend.api.routes.diagnostics import router as diagnostics_router
    from backend.api.routes.logs import router as logs_router
    from backend.api.routes.changelog import router as changelog_router
    from backend.api.routes.ws import router as ws_router

    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(videos_router)
    api_v1.include_router(upload_router)
    api_v1.include_router(config_router)
    api_v1.include_router(diagnostics_router)
    api_v1.include_router(logs_router)
    api_v1.include_router(changelog_router)

    app.include_router(api_v1)
    app.include_router(ws_router)

    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.isdir(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    from backend.services.config_service import ConfigService
    from backend.services.diagnostics_service import DiagnosticsService
    from backend.services.logs_service import LogsService, WebSocketLogHandler
    from backend.services.upload_service import UploadService
    from backend.services.video_service import VideoService
    from backend.services.changelog_service import ChangelogService
    from backend.utils.websocket_manager import manager as ws_manager

    app.state.video_service = VideoService()
    app.state.upload_service = UploadService()
    app.state.config_service = ConfigService()
    app.state.diagnostics_service = DiagnosticsService()

    logs_service = LogsService()
    app.state.logs_service = logs_service

    app.state.changelog_service = ChangelogService()
    app.state.ws_manager = ws_manager

    root_logger = logging.getLogger()
    if not any(isinstance(handler, WebSocketLogHandler) for handler in root_logger.handlers):
        root_logger.addHandler(WebSocketLogHandler(logs_service))

    return app


async def _dependency_error_asgi_app(scope, receive, send):  # pragma: no cover
    if scope.get("type") != "http":
        return

    body = (
        b"Backend dependencies are not installed. "
        b"Run: pip install -r backend/requirements.txt"
    )

    await send(
        {
            "type": "http.response.start",
            "status": 500,
            "headers": [(b"content-type", b"text/plain; charset=utf-8")],
        }
    )
    await send({"type": "http.response.body", "body": body})


if _FASTAPI_AVAILABLE:
    app = create_app()
else:
    app = _dependency_error_asgi_app

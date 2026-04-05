"""FastAPI application entry point.

This module is designed to be importable even when the backend dependencies
(FastAPI, Pydantic, etc.) are not installed. The real FastAPI app is only
constructed when those dependencies are available.

When running from a bundled single-file executable (PyInstaller), static
resources (React build output, bundled assets) are extracted to a temporary
folder (``sys._MEIPASS``). The app resolves frontend/static paths accordingly.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict

logger = logging.getLogger("backend.app")

try:
    from fastapi import APIRouter, FastAPI, HTTPException, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse, Response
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
    async def request_logging_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]):
        start = time.perf_counter()
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            if response is not None:
                status_code = response.status_code
                logger.info(
                    f"Request: {request.method} {request.url.path} - Status: {status_code} - Duration: {duration_ms:.2f}ms"
                )
            else:
                logger.info(
                    f"Request: {request.method} {request.url.path} - Status: error - Duration: {duration_ms:.2f}ms"
                )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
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
    from backend.api.routes.system import router as system_router
    from backend.api.routes.ws import router as ws_router
    from backend.api.routes.backgrounds import router as backgrounds_router
    from backend.api.routes.tts import router as tts_router
    from backend.api.routes.compilation import router as compilation_router
    from backend.api.routes.music import router as music_router
    from backend.api.routes.subreddit import router as subreddit_router
    from backend.api.routes.results import router as results_router
    from backend.api.routes.llm import router as llm_router
    from backend.api.routes.materials import router as materials_router
    from backend.api.routes.ffmpeg import router as ffmpeg_router

    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(videos_router)
    api_v1.include_router(upload_router)
    api_v1.include_router(config_router)
    api_v1.include_router(diagnostics_router)
    api_v1.include_router(logs_router)
    api_v1.include_router(changelog_router)
    api_v1.include_router(system_router)
    api_v1.include_router(backgrounds_router)
    api_v1.include_router(tts_router)
    api_v1.include_router(compilation_router)
    api_v1.include_router(music_router)
    api_v1.include_router(subreddit_router)
    api_v1.include_router(results_router)
    api_v1.include_router(llm_router)
    api_v1.include_router(materials_router)
    api_v1.include_router(ffmpeg_router)

    app.include_router(api_v1)
    app.include_router(ws_router)

    # Log all registered routes at startup
    logger.info("=" * 60)
    logger.info("Registered API Routes:")
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            methods = ','.join(sorted(route.methods)) if route.methods else ''
            logger.info(f"  {methods:10} {route.path}")
    logger.info("=" * 60)

    @app.get("/api/{path:path}", include_in_schema=False)
    async def _api_not_found(_: str):
        raise HTTPException(status_code=404, detail="Not Found")

    from backend.utils.runtime import resolve_backend_static_dir, resolve_frontend_dir

    class SPAStaticFiles(StaticFiles):
        async def get_response(self, path: str, scope):  # type: ignore[override]
            try:
                response = await super().get_response(path, scope)
                if response.status_code == 404:
                    raise HTTPException(status_code=404)
            except HTTPException as exc:
                if exc.status_code != 404:
                    raise

                # Try with static/ prefix if not already present
                if not path.startswith("static/"):
                    try:
                        static_path = f"static/{path}"
                        return await super().get_response(static_path, scope)
                    except HTTPException as static_exc:
                        if static_exc.status_code != 404:
                            raise

                # Fallback to index.html for SPA routing
                index = Path(self.directory) / "index.html"
                if index.exists():
                    return await super().get_response("index.html", scope)
                
                raise exc

            return response

    backend_static_dir = resolve_backend_static_dir()
    frontend_dir = resolve_frontend_dir()

    if backend_static_dir is not None:
        # Create previews dir if it doesn't exist
        previews_dir = Path(backend_static_dir) / "previews"
        previews_dir.mkdir(parents=True, exist_ok=True)
        
        # Always mount backend-static for internal use (previews, etc.)
        app.mount(
            "/backend-static",
            StaticFiles(directory=str(backend_static_dir)),
            name="backend-static",
        )
        
        # Specifically mount previews under /static/previews to avoid shadowing
        app.mount(
            "/static/previews",
            StaticFiles(directory=str(previews_dir)),
            name="static-previews",
        )

    # Mount /static - preferring frontend build if available
    if frontend_dir is not None and (frontend_dir / "static").exists():
        app.mount(
            "/static",
            StaticFiles(directory=str(frontend_dir / "static")),
            name="static",
        )
    elif backend_static_dir is not None:
        app.mount(
            "/static",
            StaticFiles(directory=str(backend_static_dir)),
            name="static",
        )

    # Mount results directory to serve generated videos
    results_dir = os.getenv("VIDEOMAKER2_RESULTS_DIR")
    if results_dir:
        results_path = Path(results_dir).expanduser().resolve()
    else:
        results_path = (Path.cwd() / "results").resolve()
    
    logger.info(f"Preparing to mount results directory at {results_path}")
    try:
        if not results_path.exists():
            results_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"Created results directory: {results_path}")
        
        app.mount(
            "/results",
            StaticFiles(directory=str(results_path)),
            name="results",
        )
        logger.info(f"Successfully mounted /results to {results_path}")
    except Exception as exc:
        logger.error(f"Failed to mount results directory: {exc}")
        # Continue without mounting - graceful degradation

    if frontend_dir is not None:
        app.mount(
            "/",
            SPAStaticFiles(directory=str(frontend_dir), html=True),
            name="frontend",
        )

    from backend.services.config_service import ConfigService
    from backend.services.diagnostics_service import DiagnosticsService
    from backend.services.logs_service import LogsService, WebSocketLogHandler
    from backend.services.upload_service import UploadService
    from backend.services.video_service import VideoService
    from backend.services.changelog_service import ChangelogService
    from backend.services.background_service import BackgroundService
    from backend.services.tts_service import TTSService
    from backend.services.compilation_service import CompilationService
    from backend.services.music_service import MusicService
    from backend.services.subreddit_service import SubredditService
    from backend.services.llm_service import LLMService
    from backend.services.material_service import MaterialService
    from backend.services.ffmpeg_service import FFmpegService
    from backend.utils.websocket_manager import manager as ws_manager

    # Create a single ConfigService instance to avoid circular imports and multiple instances
    config_service = ConfigService()
    
    # Create services with dependency injection to share the single config instance
    app.state.config_service = config_service
    app.state.video_service = VideoService(config_service=config_service)
    app.state.upload_service = UploadService()
    app.state.diagnostics_service = DiagnosticsService()
    app.state.background_service = BackgroundService(config_service=config_service)
    app.state.tts_service = TTSService(config_service=config_service)
    app.state.compilation_service = CompilationService(config_service=config_service)
    app.state.music_service = MusicService(config_service=config_service)
    app.state.subreddit_service = SubredditService(config_service=config_service)
    
    # New free services
    app.state.llm_service = LLMService(config_service=config_service)
    app.state.material_service = MaterialService(config_service=config_service)
    app.state.ffmpeg_service = FFmpegService(config_service=config_service)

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

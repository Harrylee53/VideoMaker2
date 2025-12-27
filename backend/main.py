"""Backend startup and configuration."""

from __future__ import annotations
import sys
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import logging
import os
from pathlib import Path
from typing import Optional


if getattr(sys, 'frozen', False):
    FRONTEND_DIR = Path(sys._MEIPASS) / 'frontend' / 'build'
else:
    FRONTEND_DIR = Path(__file__).parent.parent / 'frontend' / 'build'
try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

logger = logging.getLogger("backend.main")


def configure_logging() -> None:
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=getattr(logging, log_level, logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler()],
    )


def load_environment() -> None:
    if load_dotenv is None:
        return

    try:
        from backend.utils.runtime import resource_path
        env_file = resource_path("backend", ".env")
    except ImportError:
        env_file = Path(__file__).parent / ".env"
    
    if env_file.exists():
        load_dotenv(env_file)


def _wait_for_port(host: str, port: int, timeout_s: float = 10.0) -> bool:
    import socket
    import time

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.25)
            try:
                sock.connect((host, port))
                return True
            except OSError:
                time.sleep(0.1)

    return False


def start_server(*, host: Optional[str] = None, port: Optional[int] = None, open_browser: bool = False) -> None:
    try:
        import fastapi  # noqa: F401
        import uvicorn
    except ImportError as exc:
        print(f"Error: backend dependency not installed: {exc}")
        print("Install backend dependencies with:")
        print("  pip install -r backend/requirements.txt")
        return

    load_environment()
    configure_logging()

    resolved_host = host or os.getenv("API_HOST", "127.0.0.1")
    resolved_port = port or int(os.getenv("API_PORT", "8000"))
    log_level = os.getenv("LOG_LEVEL", "info").lower()

    logger.info("Starting FastAPI server on %s:%s", resolved_host, resolved_port)
    logger.info("Docs: http://%s:%s/docs", resolved_host, resolved_port)

    config = uvicorn.Config(
        "backend.app:app",
        host=resolved_host,
        port=resolved_port,
        log_level=log_level,
        reload=False,
    )
    server = uvicorn.Server(config)

    if not open_browser:
        server.run()
        return

    import threading
    import webbrowser

    thread = threading.Thread(target=server.run, name="uvicorn", daemon=False)
    thread.start()

    if _wait_for_port(resolved_host, resolved_port, timeout_s=15.0):
        webbrowser.open(f"http://{resolved_host}:{resolved_port}")

    try:
        thread.join()
    except KeyboardInterrupt:  # pragma: no cover
        server.should_exit = True
        thread.join()

if __name__ == "__main__":
    start_server()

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

    # Create socket with SO_REUSEADDR option to prevent binding issues after restart
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((resolved_host, resolved_port))
    sock.listen(128)
    
    # Build uvicorn Config - sock parameter requires uvicorn >= 0.23.0
    config_kwargs = {
        "app": "backend.app:app",
        "log_level": log_level,
        "reload": False,
        "timeout_graceful_shutdown": 5.0,
        # Disable access log to reduce WebSocket connection noise
        "access_log": False,
    }
    
    # Try to use sock parameter (uvicorn >= 0.23.0), fall back to host/port for older versions
    try:
        # Test if sock parameter is supported by creating a minimal config
        # We don't actually use this test config, just check if it raises TypeError
        uvicorn.Config(app="dummy", sock=sock)
        config_kwargs["sock"] = sock
    except TypeError:
        # sock parameter not supported (uvicorn < 0.23.0)
        # Close our socket and let uvicorn create its own
        sock.close()
        config_kwargs["host"] = resolved_host
        config_kwargs["port"] = resolved_port
    
    config = uvicorn.Config(**config_kwargs)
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

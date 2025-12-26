"""Backend startup and configuration."""

from __future__ import annotations

import logging
import os
from pathlib import Path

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

    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        load_dotenv(env_file)


def start_server() -> None:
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

    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8000"))

    logger.info("Starting FastAPI server on %s:%s", host, port)
    logger.info("Docs: http://%s:%s/docs", host, port)

    uvicorn.run(
        "backend.app:app",
        host=host,
        port=port,
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
        reload=False,
    )


if __name__ == "__main__":
    start_server()

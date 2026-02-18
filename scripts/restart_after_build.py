#!/usr/bin/env python
"""Restart script that runs after the parent process exits.

This script is spawned by the build-restart endpoint to:
1. Wait for the parent process (backend server) to exit
2. Run build.py to build the latest version
3. Restart the server with launcher.py --mode web

Usage:
    python scripts/restart_after_build.py <parent_pid>
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("restart_after_build.log", mode="a")
    ]
)
logger = logging.getLogger(__name__)

# Get the project root directory (parent of scripts directory)
PROJECT_ROOT = Path(__file__).parent.parent.resolve()


def is_process_running(pid: int) -> bool:
    """Check if a process with the given PID is still running."""
    try:
        # On Windows, os.kill with signal 0 doesn't work the same way
        # Instead, we use tasklist to check if the process exists
        if sys.platform == "win32":
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            # If the process exists, the output will contain the PID
            return str(pid) in result.stdout
        else:
            # On Unix-like systems, we can use os.kill with signal 0
            os.kill(pid, 0)
            return True
    except (OSError, ProcessLookupError):
        return False
    except Exception as e:
        logger.warning(f"Error checking process status: {e}")
        return False


def wait_for_parent_exit(parent_pid: int, timeout: float = 30.0) -> bool:
    """Wait for the parent process to exit.
    
    Args:
        parent_pid: PID of the parent process to wait for
        timeout: Maximum time to wait in seconds
        
    Returns:
        True if parent exited, False if timeout reached
    """
    logger.info(f"Waiting for parent process (PID {parent_pid}) to exit...")
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        if not is_process_running(parent_pid):
            logger.info("Parent process has exited.")
            return True
        time.sleep(0.5)
    
    logger.warning(f"Timeout waiting for parent process after {timeout}s")
    return False


def run_build() -> bool:
    """Run build.py to build the latest version.
    
    Returns:
        True if build succeeded, False otherwise
    """
    logger.info("Starting build process...")
    
    build_script = PROJECT_ROOT / "build.py"
    if not build_script.exists():
        logger.error(f"Build script not found: {build_script}")
        return False
    
    try:
        # Run build.py and capture output
        # NOTE: Don't use CREATE_NO_WINDOW here as it can cause the process to hang
        result = subprocess.run(
            [sys.executable, str(build_script)],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True
        )
        
        # Log the output
        if result.stdout:
            for line in result.stdout.strip().split("\n"):
                logger.info(f"[build] {line}")
        if result.stderr:
            for line in result.stderr.strip().split("\n"):
                logger.warning(f"[build] {line}")
        
        if result.returncode != 0:
            logger.error(f"Build failed with return code {result.returncode}")
            return False
        
        logger.info("Build completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Error running build: {e}")
        return False


def restart_server() -> bool:
    """Restart the server using launcher.py.
    
    Returns:
        True if restart was initiated, False otherwise
    """
    logger.info("Starting server restart...")
    
    launcher_script = PROJECT_ROOT / "launcher.py"
    if not launcher_script.exists():
        logger.error(f"Launcher script not found: {launcher_script}")
        return False
    
    try:
        # On Windows, use DETACHED_PROCESS to ensure the child continues after parent exits
        # The server should run in the background without a console window
        if sys.platform == "win32":
            creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            creationflags = 0
        
        subprocess.Popen(
            [sys.executable, str(launcher_script), "--mode", "web"],
            cwd=str(PROJECT_ROOT),
            creationflags=creationflags,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        
        logger.info("Server restart initiated successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Error restarting server: {e}")
        return False


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        logger.error("Usage: python scripts/restart_after_build.py <parent_pid>")
        sys.exit(1)
    
    try:
        parent_pid = int(sys.argv[1])
    except ValueError:
        logger.error(f"Invalid PID: {sys.argv[1]}")
        sys.exit(1)
    
    logger.info(f"Restart script started. Parent PID: {parent_pid}")
    logger.info(f"Project root: {PROJECT_ROOT}")
    
    # Step 1: Wait for parent process to exit
    if not wait_for_parent_exit(parent_pid):
        logger.error("Parent process did not exit in time. Aborting.")
        sys.exit(1)
    
    # Small delay to ensure all resources are released
    time.sleep(2.0)
    
    # Step 2: Run build
    if not run_build():
        logger.error("Build failed. Server will not restart.")
        sys.exit(1)
    
    # Step 3: Restart server
    if not restart_server():
        logger.error("Failed to restart server.")
        sys.exit(1)
    
    logger.info("Restart script completed successfully!")
    sys.exit(0)


if __name__ == "__main__":
    main()
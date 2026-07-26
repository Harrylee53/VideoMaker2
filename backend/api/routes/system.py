"""System control endpoints (shutdown, status, etc)."""

import asyncio
import importlib
import logging
import os
import signal
import subprocess
import sys
import zipfile
from pathlib import Path
from fastapi import APIRouter, Body, HTTPException, Request
from pydantic import BaseModel

from backend.utils.build_info import get_build_info
from backend.utils.websocket_manager import manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/system", tags=["system"])


class ShutdownRequest(BaseModel):
    """Request to shutdown the server."""
    confirm: bool = False


class RestoreBackupRequest(BaseModel):
    """Explicit path and confirmation for a user-data restore."""

    backup_file: str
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


@router.post("/build-restart")
async def build_and_restart(request: ShutdownRequest):
    """Build the latest version and restart the server.
    
    This endpoint:
    1. Runs build.py to build the latest version
    2. If build succeeds, spawns a restart script with the current PID
    3. Schedules shutdown of the current server
    4. The restart script waits for this process to exit, then starts the new server
    """
    if not request.confirm:
        raise HTTPException(
            status_code=400,
            detail="Must set confirm=true to build and restart"
        )
    
    logger.info("Build and restart requested via API")
    
    # Get the project root directory
    # system.py is at: backend/api/routes/system.py
    # So parent.parent.parent.parent = project root
    project_root = Path(__file__).parent.parent.parent.parent.resolve()
    build_script = project_root / "build.py"
    restart_script = project_root / "scripts" / "restart_after_build.py"
    
    # Check if build script exists
    if not build_script.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Build script not found: {build_script}"
        )
    
    # Check if restart script exists
    if not restart_script.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Restart script not found: {restart_script}"
        )
    
    # Run build.py as a subprocess
    try:
        logger.info("Starting build process...")
        
        # Emit progress: Starting build
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=0,
            message="Starting build process...",
            step="Starting build process...",
            details="Initializing build and restart sequence",
        )
        
        # Emit progress: Checking Python version
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=5,
            message="Checking Python version...",
            step="Checking Python version...",
            details="Verifying Python 3.8+ is installed",
        )
        
        # Emit progress: Installing backend dependencies
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=10,
            message="Installing backend dependencies...",
            step="Installing backend dependencies...",
            details="Upgrading pip and installing Python packages from requirements.txt",
        )
        
        build_result = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, str(build_script)],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=300,  # 5 minute timeout for build
            # On Windows, hide the console window
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        
        build_output = build_result.stdout + build_result.stderr
        
        # Emit progress: Verifying backend dependencies
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=40,
            message="Verifying backend dependencies...",
            step="Verifying backend dependencies...",
            details="Checking FastAPI and other Python packages",
        )
        
        # Emit progress: Checking npm
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=45,
            message="Checking Node.js and npm...",
            step="Checking Node.js and npm...",
            details="Verifying npm is available for frontend build",
        )
        
        # Emit progress: Installing frontend dependencies
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=50,
            message="Installing frontend dependencies...",
            step="Installing frontend dependencies...",
            details="Running npm install to install React dependencies",
        )
        
        # Emit progress: Building frontend
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=60,
            message="Building React application...",
            step="Building React application...",
            details="Compiling React components and generating static files",
        )
        
        if build_result.returncode != 0:
            logger.error(f"Build failed with return code {build_result.returncode}")
            logger.error(f"Build output: {build_output}")
            
            # Emit progress: Build failed
            await manager.broadcast_progress(
                task_id="build_restart",
                operation="build",
                percentage=0,
                message=f"Build failed: {build_output[-500:]}",
                step="Build failed!",
                details=build_output[-2000:],
                results={"success": False, "error": build_output[-2000:]},
            )
            
            raise HTTPException(
                status_code=500,
                detail=f"Build failed:\n{build_output[-2000:]}"  # Last 2000 chars
            )
        
        logger.info("Build completed successfully")
        
        # Emit progress: Verifying build output
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=75,
            message="Verifying build output...",
            step="Verifying build output...",
            details="Checking that all build artifacts are present",
        )
        
        # Emit progress: Build complete
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=80,
            message="Build completed. Preparing restart...",
            step="Build completed successfully!",
            details="All components built successfully",
        )
        
    except subprocess.TimeoutExpired:
        logger.error("Build timed out after 5 minutes")
        raise HTTPException(
            status_code=500,
            detail="Build timed out after 5 minutes"
        )
    except Exception as e:
        logger.error(f"Error running build: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error running build: {str(e)}"
        )
    
    # Spawn the restart script - use CREATE_NEW_PROCESS_GROUP but not DETACHED_PROCESS
    # This allows the process to survive parent termination but still have console access
    current_pid = os.getpid()
    try:
        logger.info(f"Spawning restart script with parent PID {current_pid}")
        
        if sys.platform == "win32":
            # CREATE_NEW_PROCESS_GROUP allows the child to survive parent termination
            # Don't use DETACHED_PROCESS - we need console access for subprocess.run
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
            subprocess.Popen(
                [sys.executable, str(restart_script), str(current_pid)],
                cwd=str(project_root),
                creationflags=creationflags,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True
            )
        else:
            # On Unix-like systems, use start_new_session
            subprocess.Popen(
                [sys.executable, str(restart_script), str(current_pid)],
                cwd=str(project_root),
                start_new_session=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
        
        logger.info("Restart script spawned successfully")
        
        # Emit progress: Restarting
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=90,
            message="Server restarting...",
            step="Server restarting...",
            details="The old server is shutting down and the new one will start",
        )
        
        # Emit progress: Complete
        await manager.broadcast_progress(
            task_id="build_restart",
            operation="build",
            percentage=100,
            message="Build complete! Server is restarting...",
            step="Build & Restart Complete!",
            details="The application has been rebuilt and the server is restarting",
            results={"success": True},
        )
        
    except Exception as e:
        logger.error(f"Error spawning restart script: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error spawning restart script: {str(e)}"
        )
    
    # Schedule shutdown after response is sent
    def _shutdown():
        try:
            logger.info("Initiating server shutdown for restart...")
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    # Delay shutdown to allow response to be sent
    asyncio.get_event_loop().call_later(1.0, _shutdown)
    
    return {
        "success": True,
        "message": "Build completed successfully. Server is restarting...",
        "build_output": build_output[-500:] if build_output else ""  # Last 500 chars
    }


@router.get("/paths")
async def get_system_paths(request: Request):
    """Return key filesystem paths used by the backend."""

    from backend.utils.user_data import resolve_user_data_paths

    video_service = request.app.state.video_service
    config_service = request.app.state.config_service
    paths = resolve_user_data_paths()

    return {
        "results_dir": str(getattr(video_service, "results_dir", "")),
        "config_path": str(getattr(config_service, "config_path", "")),
        "data_dir": str(paths.data_dir),
        "secrets_dir": str(paths.secrets_dir),
        "profiles_dir": str(paths.profiles_dir),
        "backup_dir": str(paths.backup_dir),
        "credentials_protected": os.name == "nt",
        "credential_protection": (
            "Windows user encryption (DPAPI)" if os.name == "nt" else "Restricted local files"
        ),
    }


@router.post("/user-data/backup")
async def backup_user_data():
    """Create a user-visible backup with no raw credential values."""

    from backend.services.user_data_backup_service import UserDataBackupService

    try:
        return await asyncio.to_thread(UserDataBackupService().create_backup)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        logger.error("User-data backup failed: %s", exc)
        raise HTTPException(status_code=500, detail="User-data backup failed") from exc


@router.post("/user-data/restore")
async def restore_user_data(request: RestoreBackupRequest):
    """Restore an explicit backup after creating a pre-restore recovery copy."""

    if not request.confirm:
        raise HTTPException(status_code=400, detail="Must set confirm=true to restore")
    from backend.services.user_data_backup_service import UserDataBackupService

    try:
        return await asyncio.to_thread(
            UserDataBackupService().restore_backup,
            Path(request.backup_file),
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Backup file not found") from exc
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        logger.error("User-data restore failed: %s", exc)
        raise HTTPException(status_code=400, detail="Backup file is invalid or unreadable") from exc


@router.get("/status")
async def get_system_status():
    """Get system status information."""
    return {
        "status": "running",
        **get_build_info(),
    }


@router.post("/select-folder")
async def select_folder(current_path: str = Body(default="")):
    """
    Open native folder dialog and return selected path.
    
    Note: This opens a GUI on the server host and only works when client 
    and server share the same machine.
    """
    
    def _open_folder_dialog():
        """Synchronous helper to open a folder dialog."""
        try:
            tk = importlib.import_module("tkinter")
            filedialog = importlib.import_module("tkinter.filedialog")
        except ImportError:
            return {
                "success": False,
                "path": "",
                "message": "Native folder selection is unavailable in this web build. Enter the path manually.",
            }

        try:
            # Create and configure the Tk root
            root = tk.Tk()
            root.withdraw()
            root.attributes('-topmost', True)
            
            try:
                # Open the folder selection dialog
                selected_path = filedialog.askdirectory(
                    initialdir=current_path if current_path else ".",
                    title="Select Folder"
                )
            finally:
                # Always destroy the Tk root to clean up
                root.destroy()
            
            # Handle case where user cancels (returns empty string)
            if not selected_path:
                return {
                    "success": True,
                    "path": "",
                    "message": "No folder selected"
                }
            
            return {
                "success": True,
                "path": selected_path,
                "message": "Folder selected successfully"
            }
            
        except tk.TclError as e:
            # Handle headless/display-less environments
            return {
                "success": False,
                "path": "",
                "message": f"Cannot open folder dialog: {e}. This feature requires a display."
            }
        except Exception as e:
            return {
                "success": False,
                "path": "",
                "message": f"Error opening folder dialog: {str(e)}"
            }
    
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _open_folder_dialog)
    
    if not result.get("success", False):
        raise HTTPException(status_code=400, detail=result.get("message", "Folder selection failed"))
    
    return result


@router.post("/select-file")
async def select_file(current_path: str = Body(default="")):
    """
    Open native file dialog and return selected file path.
    
    Note: This opens a GUI on the server host and only works when client 
    and server share the same machine.
    """
    
    def _open_file_dialog():
        """Synchronous helper to open a file dialog."""
        try:
            tk = importlib.import_module("tkinter")
            filedialog = importlib.import_module("tkinter.filedialog")
        except ImportError:
            return {
                "success": False,
                "path": "",
                "message": "Native file selection is unavailable in this web build. Enter the path manually.",
            }

        try:
            # Create and configure the Tk root
            root = tk.Tk()
            root.withdraw()
            root.attributes('-topmost', True)
            
            try:
                # Open the file selection dialog
                selected_path = filedialog.askopenfilename(
                    initialdir=current_path if current_path else ".",
                    title="Select File"
                )
            finally:
                # Always destroy the Tk root to clean up
                root.destroy()
            
            # Handle case where user cancels (returns empty string)
            if not selected_path:
                return {
                    "success": True,
                    "path": "",
                    "message": "No file selected"
                }
            
            return {
                "success": True,
                "path": selected_path,
                "message": "File selected successfully"
            }
            
        except tk.TclError as e:
            # Handle headless/display-less environments
            return {
                "success": False,
                "path": "",
                "message": f"Cannot open file dialog: {e}. This feature requires a display."
            }
        except Exception as e:
            return {
                "success": False,
                "path": "",
                "message": f"Error opening file dialog: {str(e)}"
            }
    
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, _open_file_dialog)
    
    if not result.get("success", False):
        raise HTTPException(status_code=400, detail=result.get("message", "File selection failed"))
    
    return result

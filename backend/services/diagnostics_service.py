"""Diagnostics service - wrapper around existing diagnostics module."""

import logging
import platform
import shutil
import sys
from pathlib import Path
from typing import Any, Dict

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

logger = logging.getLogger("backend.diagnostics_service")


class DiagnosticsService:
    """Service for system diagnostics."""

    async def run_diagnostics(self) -> Dict[str, Any]:
        """Run full diagnostics."""
        results: Dict[str, Any] = {
            "python": {
                "version": sys.version,
                "executable": sys.executable,
            },
            "system": {
                "platform": platform.platform(),
                "machine": platform.machine(),
                "processor": platform.processor(),
            },
            "dependencies": {
                "ffmpeg": shutil.which("ffmpeg") is not None,
            },
        }

        try:
            from diagnostics.orchestrator import run_diagnostics as run_existing_diagnostics

            existing = run_existing_diagnostics()
            results["app_diagnostics"] = existing
        except Exception as e:
            logger.info(f"Existing diagnostics module not available: {e}")
            results["app_diagnostics"] = None

        return results

    async def get_system_info(self) -> Dict[str, Any]:
        """Get system information."""
        return {
            "python_version": sys.version,
            "os": platform.system(),
            "os_version": platform.version(),
            "architecture": platform.architecture(),
            "hostname": platform.node(),
        }

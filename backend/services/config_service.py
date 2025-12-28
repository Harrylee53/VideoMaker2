"""Configuration service - wrapper around config.toml.

In a bundled build (PyInstaller), the extracted app resources live in a temporary
folder (sys._MEIPASS). User-editable configuration should *not* be stored there.

This service therefore reads/writes config relative to the current working
directory by default, with an override via `VIDEOMAKER2_CONFIG_PATH`.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict

from backend.utils.runtime import app_root

project_root = app_root()
sys.path.insert(0, str(project_root))

logger = logging.getLogger("backend.config_service")


class ConfigService:
    """Service for configuration management."""

    def __init__(self):
        override = os.getenv("VIDEOMAKER2_CONFIG_PATH")
        if override:
            self.config_path = Path(override).expanduser().resolve()
        else:
            self.config_path = (Path.cwd() / "config.toml").resolve()

    async def get_config(self) -> Dict[str, Any]:
        """Get current configuration."""
        try:
            from utils import settings
            import toml

            # Read full config.toml for comprehensive settings
            if not self.config_path.exists():
                logger.warning(f"Config file not found: {self.config_path}")
                return {
                    "version": "3.3.0",
                    "settings": {},
                    "credentials_configured": {},
                }

            with open(self.config_path, "r") as f:
                full_config = toml.load(f)

            # Extract all major sections with defaults
            config_data = {
                "app": {
                    "allow_nsfw": full_config.get("settings", {}).get("allow_nsfw", False),
                    "theme": full_config.get("settings", {}).get("theme", "transparent"),
                    "opacity": full_config.get("settings", {}).get("opacity", 1.0),
                    "channel_name": full_config.get("settings", {}).get("channel_name", ""),
                    "times_to_run": full_config.get("settings", {}).get("times_to_run", 1),
                    "storymode": full_config.get("settings", {}).get("storymode", True),
                    "storymodemethod": full_config.get("settings", {}).get("storymodemethod", 1),
                    "storymode_max_length": full_config.get("settings", {}).get("storymode_max_length", 5000),
                    "resolution_w": full_config.get("settings", {}).get("resolution_w", 1080),
                    "resolution_h": full_config.get("settings", {}).get("resolution_h", 1920),
                    "zoom": full_config.get("settings", {}).get("zoom", 1.0),
                },
                "reddit": {
                    "creds": full_config.get("reddit", {}).get("creds", {}),
                    "thread": full_config.get("reddit", {}).get("thread", {}),
                },
                "tts": full_config.get("settings", {}).get("tts", {}),
                "background": full_config.get("settings", {}).get("background", {}),
                "compilations": full_config.get("compilations", {}),
                "playwright": full_config.get("settings", {}).get("playwright", {}),
                "gpu": full_config.get("settings", {}).get("gpu", {}),
                "upload": settings.get_upload_settings(),
                "ai": full_config.get("ai", {}),
            }

            # Check which credentials are configured
            credentials_status = {}
            upload_settings = config_data.get("upload", {})
            for platform, platform_config in upload_settings.items():
                if isinstance(platform_config, dict):
                    enabled = platform_config.get("enabled", False)
                    has_creds = bool(platform_config.get("credentials"))
                    credentials_status[platform] = enabled and has_creds

            return {
                "version": "3.3.0",
                "settings": config_data,
                "credentials_configured": credentials_status,
            }

        except Exception as e:
            logger.error(f"Error getting config: {e}", exc_info=True)
            return {
                "version": "unknown",
                "settings": {},
                "credentials_configured": {},
            }

    async def update_config(self, section: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update configuration section.

        Supports dot-notation section paths (e.g., "settings.background", "reddit.thread",
        "uploads.tiktok").
        """
        try:
            import toml

            if not self.config_path.exists():
                return {"success": False, "message": "Config file not found"}

            with open(self.config_path, "r") as f:
                config: Dict[str, Any] = toml.load(f)

            # Navigate/create nested sections using dot notation
            parts = [p for p in section.split(".") if p]
            if not parts:
                return {"success": False, "message": "Invalid section"}

            cursor: Dict[str, Any] = config
            for key in parts[:-1]:
                if key not in cursor or not isinstance(cursor[key], dict):
                    cursor[key] = {}
                cursor = cursor[key]

            leaf = parts[-1]
            if leaf not in cursor or not isinstance(cursor[leaf], dict):
                cursor[leaf] = {}

            if isinstance(cursor[leaf], dict):
                cursor[leaf].update(data)
            else:
                cursor[leaf] = data

            with open(self.config_path, "w") as f:
                toml.dump(config, f)

            return {"success": True, "message": f"Section '{section}' updated"}

        except Exception as e:
            logger.error(f"Error updating config: {e}", exc_info=True)
            return {"success": False, "message": str(e)}

    async def set_credentials(self, platform: str, credentials: Dict[str, str]) -> Dict[str, Any]:
        """Set platform credentials."""
        try:
            # Delegate to update_config
            section = f"upload.{platform}"
            return await self.update_config(section, {"credentials": credentials})

        except Exception as e:
            logger.error(f"Error setting credentials: {e}")
            return {"success": False, "message": str(e)}

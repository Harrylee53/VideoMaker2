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
from datetime import datetime
from typing import Any, Dict, List
from backend.utils.runtime import app_root
from backend.utils.websocket_manager import manager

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

            logger.info(f"[ConfigService] [INFO] Loading config from disk: {self.config_path}")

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

            logger.debug(f"[ConfigService] [DEBUG] Config loaded from disk successfully")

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

            logger.info(f"[ConfigService] [INFO] Returning config with sections: {list(config_data.keys())}")
            logger.debug(f"[ConfigService] [DEBUG] Credentials status: {credentials_status}")

            return {
                "version": "3.3.0",
                "settings": config_data,
                "credentials_configured": credentials_status,
            }

        except Exception as e:
            logger.error(f"[ConfigService] [ERROR] Error getting config: {e}", exc_info=True)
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

            logger.info(f"[ConfigService] [INFO] Updating section: {section}")
            logger.debug(f"[ConfigService] [DEBUG] Section data: {data}")

            if not self.config_path.exists():
                logger.error(f"[ConfigService] [ERROR] Config file not found: {self.config_path}")
                return {"success": False, "message": "Config file not found"}

            logger.debug(f"[ConfigService] [DEBUG] Loading current config from disk")
            with open(self.config_path, "r") as f:
                config: Dict[str, Any] = toml.load(f)

            # Navigate/create nested sections using dot notation
            parts = [p for p in section.split(".") if p]
            if not parts:
                logger.error(f"[ConfigService] [ERROR] Invalid section: {section}")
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

            logger.info(f"[ConfigService] [INFO] Persisting {section} to config.toml")
            logger.debug(f"[ConfigService] [DEBUG] Writing config to: {self.config_path}")
            with open(self.config_path, "w") as f:
                toml.dump(config, f)

            logger.info(f"[ConfigService] [INFO] Successfully persisted {section} to config.toml")

            # Emit WebSocket event for config update
            import asyncio
            payload = {
                "type": "config_updated",
                "data": {"section": section}
            }
            try:
                loop = asyncio.get_running_loop()
                if loop.is_running():
                    asyncio.create_task(manager.broadcast(payload, "status"))
                    logger.debug(f"[ConfigService] [DEBUG] Broadcasted config_updated event")
            except RuntimeError:
                logger.debug(f"[ConfigService] [DEBUG] Could not broadcast WebSocket event")

            return {"success": True, "message": f"Section '{section}' updated"}

        except Exception as e:
            logger.error(f"[ConfigService] [ERROR] Error updating config: {e}", exc_info=True)
            return {"success": False, "message": str(e)}

    async def set_credentials(self, platform: str, credentials: Dict[str, str]) -> Dict[str, Any]:
        """Set platform credentials."""
        try:
            # Delegate to update_config
            section = f"upload.{platform}"
            res = await self.update_config(section, {"credentials": credentials})
            
            if res.get("success"):
                payload = {
                    "type": "credentials:status:updated",
                    "data": {
                        "platform": platform,
                        "connected": True,
                        "last_updated": datetime.now().isoformat()
                    }
                }
                await manager.broadcast(payload, "status")
            return res

        except Exception as e:
            logger.error(f"Error setting credentials: {e}")
            return {"success": False, "message": str(e)}

    async def get_config_section(self, section: str) -> Dict[str, Any]:
        """Get a specific configuration section."""
        config = await self.get_config()
        # Full config is in config["settings"] based on get_config implementation
        settings = config.get("settings", {})
        
        parts = section.split(".")
        cursor = settings
        for part in parts:
            if isinstance(cursor, dict):
                cursor = cursor.get(part, {})
            else:
                return {}
        return cursor

    async def validate_config(self) -> Dict[str, Any]:
        """Validate current configuration."""
        # Simple validation for now
        return {"valid": True, "errors": []}

    async def backup_config(self) -> Dict[str, Any]:
        """Create a backup of the current config.toml."""
        import shutil
        from datetime import datetime
        
        if not self.config_path.exists():
            return {"success": False, "message": "Config file not found"}
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.config_path.with_suffix(f".{timestamp}.bak")
        shutil.copy2(self.config_path, backup_path)
        
        return {"success": True, "backup_file": str(backup_path)}

    async def list_profiles(self) -> List[str]:
        """List all saved config profiles."""
        profiles_dir = self.config_path.parent / "profiles"
        if not profiles_dir.exists():
            return []
        return [p.stem for p in profiles_dir.glob("*.toml")]

    async def save_profile(self, name: str) -> Dict[str, Any]:
        """Save current config as a profile."""
        import shutil
        profiles_dir = self.config_path.parent / "profiles"
        profiles_dir.mkdir(parents=True, exist_ok=True)
        profile_path = profiles_dir / f"{name}.toml"
        shutil.copy2(self.config_path, profile_path)
        return {"success": True, "profile": name}

    async def load_profile(self, name: str) -> Dict[str, Any]:
        """Load a config profile."""
        import shutil
        profile_path = self.config_path.parent / "profiles" / f"{name}.toml"
        if not profile_path.exists():
            return {"success": False, "message": f"Profile '{name}' not found"}
        
        # Backup current first
        await self.backup_config()
        shutil.copy2(profile_path, self.config_path)
        return {"success": True, "profile": name}

    async def delete_profile(self, name: str) -> Dict[str, Any]:
        """Delete a config profile."""
        profile_path = self.config_path.parent / "profiles" / f"{name}.toml"
        if not profile_path.exists():
            return {"success": False, "message": f"Profile '{name}' not found"}
        
        try:
            profile_path.unlink()
            return {"success": True, "profile": name}
        except Exception as e:
            return {"success": False, "message": str(e)}

    async def export_config(self) -> str:
        """Return the raw config.toml content for export."""
        if not self.config_path.exists():
            return ""
        with open(self.config_path, "r") as f:
            return f.read()

    async def import_config(self, content: str) -> Dict[str, Any]:
        """Import config.toml content."""
        # Validate TOML first
        import toml
        try:
            toml.loads(content)
            with open(self.config_path, "w") as f:
                f.write(content)
            return {"success": True}
        except Exception as e:
            return {"success": False, "message": f"Invalid TOML: {e}"}

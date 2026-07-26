"""Configuration service - wrapper around config.toml.

In a bundled build (PyInstaller), the extracted app resources live in a temporary
folder (sys._MEIPASS). User-editable configuration should *not* be stored there.

This service therefore reads/writes config relative to the current working
directory by default, with an override via `VIDEOMAKER2_CONFIG_PATH`.

Important: The frontend configuration UI uses simplified top-level section names
(app, tts, background, reddit, upload, etc). Those must be mapped back to the
actual config.toml structure (e.g. settings.tts) when persisting updates.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from backend.utils.runtime import app_root
from backend.utils.websocket_manager import manager
from backend.services.credential_store import (
    CredentialStore,
    contains_sensitive_keys,
    redact_sensitive,
)

project_root = app_root()
sys.path.insert(0, str(project_root))

logger = logging.getLogger("backend.config_service")

UPLOAD_PLATFORM_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "youtube": {
        "enabled": False,
        "api_key_path": "secrets/youtube_api_key.txt",
        "client_id": "",
        "client_secret": "",
        "refresh_token_path": "secrets/youtube_refresh_token.txt",
        "channel_id": "",
        "channel_title": "",
        "output_profile": "youtube_1080p",
        "visibility": "private",
        "schedule_offset_minutes": 0,
        "schedule_datetime": "",
        "retry_limit": 3,
        "playlist_id": "",
        "tags": ["reddit", "stories"],
        "category": "Entertainment",
    },
    "tiktok": {
        "enabled": False,
        "upload_mode": "browser_assisted",
        "access_token_path": "secrets/tiktok_access_token.txt",
        "profile_dir": "profiles/tiktok",
        "browser_channel": "msedge",
        "browser_login_timeout_seconds": 600,
        "browser_review_timeout_seconds": 1800,
        "output_profile": "tiktok_1080x1920",
        "visibility": "public",
        "schedule_offset_minutes": 0,
        "schedule_datetime": "",
        "retry_limit": 3,
        "max_hashtags": 8,
        "default_hashtags": ["reddit", "redditstories", "fyp"],
        "auto_captions": True,
        "duet_enabled": False,
        "stitch_enabled": False,
        "is_aigc": True,
    },
    "instagram": {
        "enabled": False,
        "business_account_id": "",
        "username": "",
        "password": "",
        "auth_token_path": "secrets/instagram_auth_token.txt",
        "auth_token_updated_at": "",
        "output_profile": "instagram_1080x1350",
        "visibility": "public",
        "schedule_offset_minutes": 0,
        "schedule_datetime": "",
        "retry_limit": 3,
        "caption_hashtags": ["reddit", "stories", "redditstories"],
        "use_stories": False,
        "carousel_enabled": False,
        "enable_comments": True,
        "enable_likes": True,
    },
    "facebook": {
        "enabled": False,
        "app_id": "",
        "app_secret": "",
        "app_secret_path": "secrets/facebook_app_secret.txt",
        "access_token_path": "secrets/facebook_access_token.txt",
        "user_access_token_path": "secrets/facebook_user_access_token.txt",
        "page_id": "",
        "page_name": "",
        "access_token_updated_at": "",
        "output_profile": "facebook_1080x1920",
        "visibility": "EVERYONE",
        "schedule_offset_minutes": 0,
        "schedule_datetime": "",
        "retry_limit": 3,
        "post_type": "video",
        "enable_comments": True,
        "enable_shares": True,
        "allow_unknown_users": True,
    },
}


def _deep_merge(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = dict(base)
    for key, value in (updates or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)  # type: ignore[arg-type]
        else:
            merged[key] = value
    return merged


def _merge_upload_defaults(upload_config: Any) -> Dict[str, Dict[str, Any]]:
    raw_uploads = upload_config if isinstance(upload_config, dict) else {}
    merged: Dict[str, Dict[str, Any]] = {}

    for platform, defaults in UPLOAD_PLATFORM_DEFAULTS.items():
        merged[platform] = dict(defaults)
        if isinstance(raw_uploads.get(platform), dict):
            merged[platform].update(raw_uploads[platform])

    for platform, cfg in raw_uploads.items():
        if platform not in merged and isinstance(cfg, dict):
            merged[platform] = dict(cfg)

    return merged


class ConfigService:
    """Service for configuration management."""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, background_service=None, music_service=None):
        """
        Singleton pattern to ensure only one ConfigService instance exists.
        This prevents multiple stateful config instances and helps avoid circular imports.
        Uses double-checked locking for thread safety.
        """
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(ConfigService, cls).__new__(cls)
        return cls._instance

    def __init__(self, background_service=None, music_service=None):
        # Only initialize once to prevent re-initialization in singleton pattern
        if not hasattr(self, 'config_path'):
            override = os.getenv("VIDEOMAKER2_CONFIG_PATH")
            if override:
                self.config_path = Path(override).expanduser().resolve()
            else:
                from backend.utils.user_data import resolve_user_data_paths

                self.config_path = resolve_user_data_paths().config_path
            
            # Store services or use lazy initialization
            self._background_service = background_service
            self._music_service = music_service
            self.credential_store = CredentialStore()

    @classmethod
    def get_instance(cls, background_service=None, music_service=None):
        """
        Get or create the singleton instance of ConfigService.
        This method can be used to ensure dependency injection while maintaining singleton behavior.
        
        Args:
            background_service: Optional BackgroundService instance for dependency injection
            music_service: Optional MusicService instance for dependency injection
            
        Returns:
            ConfigService: The singleton instance
        """
        if cls._instance is None:
            cls._instance = cls(background_service, music_service)
        else:
            # If instance exists but services weren't injected, update them
            if background_service is not None:
                cls._instance._background_service = background_service
            if music_service is not None:
                cls._instance._music_service = music_service
        return cls._instance

    def _get_background_service(self):
        """Lazy initialization for background service."""
        if self._background_service is None:
            from backend.services.background_service import BackgroundService
            self._background_service = BackgroundService()
        return self._background_service

    def _get_music_service(self):
        """Lazy initialization for music service."""
        if self._music_service is None:
            from backend.services.music_service import MusicService
            self._music_service = MusicService()
        return self._music_service

    def _load_raw_config(self) -> Dict[str, Any]:
        import toml

        if not self.config_path.exists():
            return {}

        with open(self.config_path, "r", encoding="utf-8") as f:
            return toml.load(f)

    def _write_raw_config(self, config: Dict[str, Any]) -> None:
        import toml

        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.config_path.with_suffix(self.config_path.suffix + ".tmp")

        with open(tmp_path, "w", encoding="utf-8") as f:
            toml.dump(config, f)

        os.replace(tmp_path, self.config_path)

    def _normalize_section_path(self, section: str) -> str:
        cleaned = (section or "").strip().strip(".")
        if not cleaned:
            return ""

        if cleaned == "upload":
            return "uploads"
        if cleaned.startswith("upload."):
            return f"uploads.{cleaned[len('upload.'):]}"

        if cleaned in {"tts", "background", "playwright", "gpu"}:
            return f"settings.{cleaned}"

        if cleaned in {"edge_tts", "openrouter", "external_media", "ffmpeg", "ai_text", "video_quality", "audio_mixing"}:
            return f"settings.{cleaned}"

        if cleaned == "app":
            return "settings"

        return cleaned

    def _log_section_label(self, requested_section: str, normalized_section: str) -> str:
        cleaned = (requested_section or "").strip().strip(".")
        if cleaned in {
            "app",
            "tts",
            "background",
            "reddit",
            "paths",
            "compilations",
            "upload",
            "playwright",
            "gpu",
            "ai",
            "edge_tts",
            "openrouter",
            "external_media",
            "ffmpeg",
            "ai_text",
            "video_quality",
            "audio_mixing",
        }:
            return cleaned

        if cleaned.startswith("upload."):
            return cleaned

        return normalized_section

    async def get_config(self) -> Dict[str, Any]:
        """Get current configuration from disk (never cached)."""

        try:
            logger.info(f"[ConfigService] [INFO] Loading config from disk: {self.config_path}")

            full_config = self._load_raw_config()

            if not full_config:
                logger.warning(f"Config file not found or empty: {self.config_path}")
                return {
                    "version": "3.3.0",
                    "settings": {},
                    "credentials_configured": {},
                }

            settings_section = full_config.get("settings", {}) if isinstance(full_config.get("settings"), dict) else {}

            tts_section = settings_section.get("tts")
            if not isinstance(tts_section, dict) or not tts_section:
                legacy_tts = full_config.get("tts")
                tts_section = legacy_tts if isinstance(legacy_tts, dict) else {}

            upload_section = _merge_upload_defaults(full_config.get("uploads"))

            ai_section: Dict[str, Any] = {}
            if isinstance(full_config.get("ai"), dict):
                ai_section.update(full_config.get("ai", {}))
            for key in ("ai_similarity_enabled", "ai_similarity_keywords"):
                if key in full_config:
                    ai_section[key] = full_config.get(key)

            config_data = {
                "app": {
                    "allow_nsfw": settings_section.get("allow_nsfw", False),
                    "theme": settings_section.get("theme", "transparent"),
                    "opacity": settings_section.get("opacity", 1.0),
                    "channel_name": settings_section.get("channel_name", ""),
                    "times_to_run": settings_section.get("times_to_run", 1),
                    "storymode": settings_section.get("storymode", True),
                    "storymodemethod": settings_section.get("storymodemethod", 1),
                    "storymode_max_length": settings_section.get("storymode_max_length", 5000),
                    "resolution_w": settings_section.get("resolution_w", 1080),
                    "resolution_h": settings_section.get("resolution_h", 1920),
                    "zoom": settings_section.get("zoom", 1.0),
                },
                "paths": full_config.get("paths", {}) if isinstance(full_config.get("paths"), dict) else {},
                "reddit": {
                    "creds": full_config.get("reddit", {}).get("creds", {})
                    if isinstance(full_config.get("reddit"), dict)
                    else {},
                    "thread": full_config.get("reddit", {}).get("thread", {})
                    if isinstance(full_config.get("reddit"), dict)
                    else {},
                },
                "tts": tts_section,
                "background": settings_section.get("background", {})
                if isinstance(settings_section.get("background"), dict)
                else {},
                "compilations": full_config.get("compilations", {})
                if isinstance(full_config.get("compilations"), dict)
                else {},
                "playwright": settings_section.get("playwright", {})
                if isinstance(settings_section.get("playwright"), dict)
                else {},
                "gpu": settings_section.get("gpu", {}) if isinstance(settings_section.get("gpu"), dict) else {},
                "upload": upload_section,
                "ai": ai_section,
                "edge_tts": settings_section.get("edge_tts", {})
                if isinstance(settings_section.get("edge_tts"), dict)
                else {},
                "openrouter": settings_section.get("openrouter", {})
                if isinstance(settings_section.get("openrouter"), dict)
                else {},
                "external_media": settings_section.get("external_media", {})
                if isinstance(settings_section.get("external_media"), dict)
                else {},
                "ffmpeg": settings_section.get("ffmpeg", {})
                if isinstance(settings_section.get("ffmpeg"), dict)
                else {},
                "ai_text": settings_section.get("ai_text", {})
                if isinstance(settings_section.get("ai_text"), dict)
                else {},
                "video_quality": settings_section.get("video_quality", {})
                if isinstance(settings_section.get("video_quality"), dict)
                else {},
                "audio_mixing": settings_section.get("audio_mixing", {})
                if isinstance(settings_section.get("audio_mixing"), dict)
                else {},
            }

            credentials_status: Dict[str, bool] = {}
            for platform, platform_config in (upload_section or {}).items():
                if not isinstance(platform_config, dict):
                    continue
                enabled = bool(platform_config.get("enabled", False))
                has_creds = self.credential_store.is_configured(platform, platform_config)
                credentials_status[platform] = enabled and has_creds

            # Get background video and audio options
            try:
                background_service = self._get_background_service()
                background_videos = await background_service.list_backgrounds()
                background_video_options = [
                    {
                        "key": video.key,
                        "label": video.key.replace("-", " ").title(),
                        "filename": video.filename,
                        "credit": video.citation,
                        "downloaded": video.downloaded
                    }
                    for video in background_videos
                ]
            except Exception as e:
                logger.warning(f"Failed to load background video options: {e}")
                background_video_options = []

            try:
                music_service = self._get_music_service()
                background_audios = await music_service.list_background_audios()
                background_audio_options = [
                    {
                        "key": audio.key,
                        "label": audio.key.replace("-", " ").title(),
                        "filename": audio.filename,
                        "credit": audio.credit,
                        "downloaded": audio.downloaded,
                        "duration": audio.duration
                    }
                    for audio in background_audios
                ]
            except Exception as e:
                logger.warning(f"Failed to load background audio options: {e}")
                background_audio_options = []

            logger.info(
                f"[ConfigService] [INFO] Returning config with sections: {list(config_data.keys())}"
            )

            return {
                "version": "3.3.0",
                "settings": redact_sensitive(config_data),
                "credentials_configured": credentials_status,
                "background_video_options": background_video_options,
                "background_audio_options": background_audio_options
            }

        except Exception as e:
            logger.error(f"[ConfigService] [ERROR] Error getting config: {e}", exc_info=True)
            return {
                "version": "unknown",
                "settings": {},
                "credentials_configured": {},
            }

    def is_credential_configured(self, platform: str) -> bool:
        """Return credential readiness without exposing credential values."""

        raw = self._load_raw_config()
        if platform == "reddit":
            reddit = raw.get("reddit", {}) if isinstance(raw.get("reddit"), dict) else {}
            legacy = reddit.get("creds", {}) if isinstance(reddit.get("creds"), dict) else {}
        else:
            uploads = raw.get("uploads", {}) if isinstance(raw.get("uploads"), dict) else {}
            legacy = uploads.get(platform, {}) if isinstance(uploads.get(platform), dict) else {}
        return self.credential_store.is_configured(platform, legacy)

    async def update_config(self, section: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a configuration section and persist the full config back to disk.

        Supports:
        - UI section names (app, tts, background, reddit, upload, etc)
        - dot-notation paths for advanced callers (settings.tts, reddit.thread, uploads.youtube)

        This method always:
        1) Loads full config from disk
        2) Updates only the specified section/path
        3) Writes the full config back to disk atomically
        """

        try:
            normalized_section = self._normalize_section_path(section)
            if not normalized_section:
                logger.error(f"[ConfigService] [ERROR] Invalid section: {section}")
                return {"success": False, "message": "Invalid section"}

            if contains_sensitive_keys(data):
                logger.warning(
                    "[ConfigService] Rejected secret fields submitted to generic config API"
                )
                return {
                    "success": False,
                    "message": "Secret fields must be submitted through the credentials endpoint",
                }

            section_label = self._log_section_label(section, normalized_section)
            logger.info(f"[ConfigService] [INFO] Updating section: {section_label}")
            logger.debug(f"[ConfigService] [DEBUG] Section data: {redact_sensitive(data)}")

            full_config = self._load_raw_config()

            parts = [p for p in normalized_section.split(".") if p]
            cursor: Dict[str, Any] = full_config
            for key in parts[:-1]:
                if key not in cursor or not isinstance(cursor[key], dict):
                    cursor[key] = {}
                cursor = cursor[key]

            leaf = parts[-1]
            existing = cursor.get(leaf)
            if isinstance(existing, dict) and isinstance(data, dict):
                cursor[leaf] = _deep_merge(existing, data)
            else:
                cursor[leaf] = data

            # Backward-compatible mirroring for legacy root-level sections.
            if normalized_section == "settings.tts" and isinstance(data, dict):
                legacy_tts = full_config.get("tts")
                if isinstance(legacy_tts, dict):
                    full_config["tts"] = _deep_merge(legacy_tts, data)
                else:
                    full_config["tts"] = dict(data)

            logger.info(f"[ConfigService] [INFO] Persisting {section_label} section to config.toml")
            logger.debug(f"[ConfigService] [DEBUG] Writing config to: {self.config_path}")

            self._write_raw_config(full_config)

            if not self.config_path.exists():
                logger.error(
                    f"[ConfigService] [ERROR] Config write reported success but file not found: {self.config_path}"
                )
                return {"success": False, "message": "Failed to persist config"}

            logger.info(
                f"[ConfigService] [INFO] Successfully persisted {section_label} to config.toml"
            )

            # Emit WebSocket event for config update.
            import asyncio

            payload = {"type": "config_updated", "data": {"section": section_label}}
            try:
                loop = asyncio.get_running_loop()
                if loop.is_running():
                    asyncio.create_task(manager.broadcast(payload, "status"))
                    logger.debug("[ConfigService] [DEBUG] Broadcasted config_updated event")
            except RuntimeError:
                logger.debug("[ConfigService] [DEBUG] Could not broadcast WebSocket event")

            return {"success": True, "message": f"Section '{section_label}' updated", "section": section_label}

        except Exception as e:
            logger.error(f"[ConfigService] [ERROR] Error updating config: {e}", exc_info=True)
            return {"success": False, "message": str(e)}

    async def set_credentials(self, platform: str, credentials: Dict[str, str]) -> Dict[str, Any]:
        """Persist write-only platform credentials outside config.toml."""

        try:
            self.credential_store.save(platform, credentials)
            configured = bool(credentials)
            res = {
                "success": True,
                "message": f"Credentials {'stored' if configured else 'cleared'} for {platform}",
                "configured": configured,
            }

            if res.get("success"):
                payload = {
                    "type": "credentials:status:updated",
                    "data": {
                        "platform": platform,
                        "connected": configured,
                        "last_updated": datetime.now().isoformat(),
                    },
                }
                await manager.broadcast(payload, "status")
            return res
        except Exception as e:
            logger.error(f"Error setting credentials: {e}")
            return {"success": False, "message": str(e)}

    async def save_account(
        self,
        platform: str,
        name: str,
        credentials: Dict[str, str],
        *,
        account_id: str | None = None,
        make_default: bool = False,
    ) -> Dict[str, Any]:
        """Create or update a named write-only platform account."""
        try:
            account = self.credential_store.save_account(
                platform,
                name,
                credentials,
                account_id=account_id,
                make_default=make_default,
            )
            await manager.broadcast(
                {"type": "credentials:accounts:updated", "data": {"platform": platform}},
                "status",
            )
            return {"success": True, "account": account}
        except ValueError as error:
            return {"success": False, "message": str(error)}

    async def set_default_account(self, platform: str, account_id: str) -> Dict[str, Any]:
        """Select the default named account without returning credentials."""
        try:
            account = self.credential_store.set_default_account(platform, account_id)
            await manager.broadcast(
                {"type": "credentials:accounts:updated", "data": {"platform": platform}},
                "status",
            )
            return {"success": True, "account": account}
        except ValueError as error:
            return {"success": False, "message": str(error)}

    async def delete_account(self, platform: str, account_id: str) -> Dict[str, Any]:
        """Delete one named account and broadcast redacted status."""
        try:
            self.credential_store.delete_account(platform, account_id)
            await manager.broadcast(
                {"type": "credentials:accounts:updated", "data": {"platform": platform}},
                "status",
            )
            return {"success": True}
        except ValueError as error:
            return {"success": False, "message": str(error)}

    async def get_config_section(self, section: str) -> Dict[str, Any]:
        """Get a specific configuration section."""

        config = await self.get_config()
        settings = config.get("settings", {})

        parts = section.split(".")
        cursor: Any = settings
        for part in parts:
            if isinstance(cursor, dict):
                cursor = cursor.get(part, {})
            else:
                return {}
        return cursor if isinstance(cursor, dict) else {}

    async def validate_config(self) -> Dict[str, Any]:
        """Validate current configuration using validation rules."""

        try:
            from config.validation import module_checks_map

            config = await self.get_config()
            settings = config.get("settings", {})
            errors = []
            warnings = []

            for module, checks in module_checks_map.items():
                module_data = settings.get(module, {})
                if not module_data and module not in ("upload", "compilations"):
                    continue

                for field_path, rules in checks.items():
                    parts = field_path.split(".")
                    cursor: Any = settings
                    for part in parts:
                        if isinstance(cursor, dict):
                            cursor = cursor.get(part)
                        else:
                            cursor = None
                            break

                    if cursor is None and rules.get("optional", False):
                        continue

                    error = self._validate_field(cursor, rules, field_path)
                    if error:
                        errors.append(error)

            return {
                "valid": len(errors) == 0,
                "errors": errors,
                "warnings": warnings,
                "score": self._calculate_config_score(errors),
            }
        except Exception as e:
            logger.error(f"Validation error: {e}", exc_info=True)
            return {"valid": False, "errors": [{"field": "system", "error": f"Validation failed: {str(e)}"}], "warnings": [], "score": 0}

    def _validate_field(self, value: Any, rules: Dict[str, Any], field_path: str) -> Dict[str, str] | None:
        """Validate a single field against its rules."""

        if value is None and rules.get("optional", False):
            return None

        if value is None:
            return {"field": field_path, "error": "Required field is missing"}

        field_type = rules.get("type")
        if field_type:
            type_map = {"int": int, "float": (int, float), "bool": bool, "str": str}
            expected = type_map.get(field_type)
            if expected and not isinstance(value, expected):
                return {"field": field_path, "error": rules.get("input_error", f"Expected type: {field_type}")}

        if "options" in rules and value not in rules["options"]:
            return {"field": field_path, "error": f"Invalid value. Options: {rules['options']}"}

        if "nmin" in rules and isinstance(value, (int, float)):
            if value < rules["nmin"]:
                return {"field": field_path, "error": rules.get("oob_error", f"Value below minimum: {rules['nmin']}")}

        if "nmax" in rules and isinstance(value, (int, float)):
            if value > rules["nmax"]:
                return {"field": field_path, "error": rules.get("oob_error", f"Value above maximum: {rules['nmax']}")}

        if "regex" in rules and isinstance(value, str):
            import re
            if not re.match(rules["regex"], value):
                return {"field": field_path, "error": rules.get("input_error", "Invalid format")}

        return None

    def _calculate_config_score(self, errors: List[Dict[str, str]]) -> int:
        """Calculate a configuration health score (0-100)."""

        if not errors:
            return 100

        error_weight = max(0, 100 - (len(errors) * 10))
        return max(0, min(100, error_weight))

    async def backup_config(self) -> Dict[str, Any]:
        """Create a backup of the current config.toml."""

        import shutil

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
        with open(self.config_path, "r", encoding="utf-8") as f:
            return f.read()

    async def import_config(self, content: str) -> Dict[str, Any]:
        """Import config.toml content."""

        import toml

        try:
            toml.loads(content)
            with open(self.config_path, "w", encoding="utf-8") as f:
                f.write(content)
            return {"success": True}
        except Exception as e:
            return {"success": False, "message": f"Invalid TOML: {e}"}

"""Write-only local credential storage and response redaction helpers."""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping

SENSITIVE_KEY_PARTS = (
    "api_key",
    "app_secret",
    "access_token",
    "refresh_token",
    "client_secret",
    "password",
    "session_id",
    "cookie",
)


def is_sensitive_key(key: str) -> bool:
    """Return whether a configuration key contains credential material."""

    lowered = key.lower()
    if lowered.endswith("_path") or lowered.endswith("_updated_at"):
        return False
    return lowered == "credentials" or any(part in lowered for part in SENSITIVE_KEY_PARTS)


def redact_sensitive(value: Any) -> Any:
    """Return a deep copy with credential values removed."""

    if isinstance(value, dict):
        redacted: Dict[str, Any] = {}
        for key, child in value.items():
            if is_sensitive_key(str(key)):
                redacted[key] = {} if isinstance(child, dict) else ""
            else:
                redacted[key] = redact_sensitive(child)
        return redacted
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    return value


def contains_sensitive_keys(value: Any) -> bool:
    """Return whether a nested configuration payload contains secret fields."""

    if isinstance(value, dict):
        return any(
            is_sensitive_key(str(key)) or contains_sensitive_keys(child)
            for key, child in value.items()
        )
    if isinstance(value, list):
        return any(contains_sensitive_keys(item) for item in value)
    return False


class CredentialStore:
    """Persist per-platform credentials outside tracked configuration files."""

    def __init__(self, root: Path | None = None) -> None:
        configured_root = os.getenv("VIDEOMAKER2_SECRETS_DIR")
        config_path = os.getenv("VIDEOMAKER2_CONFIG_PATH")
        if root is not None:
            self.root = root
        elif configured_root:
            self.root = Path(configured_root).expanduser()
        elif config_path:
            self.root = Path(config_path).expanduser().resolve().parent / "secrets"
        else:
            # Keep credentials beside the user-editable config. In a PyInstaller
            # build app_root() points at the temporary _MEIPASS extraction folder,
            # which is deleted after every launch.
            self.root = Path.cwd() / "secrets"

    def _platform_path(self, platform: str) -> Path:
        normalized = re.sub(r"[^a-z0-9_-]", "", platform.lower())
        if not normalized or normalized != platform.lower():
            raise ValueError("Invalid platform name")
        return self.root / f"{normalized}.json"

    def _normalize_platform(self, platform: str) -> str:
        normalized = re.sub(r"[^a-z0-9_-]", "", platform.lower())
        if not normalized or normalized != platform.lower():
            raise ValueError("Invalid platform name")
        return normalized

    def _normalize_account_id(self, account_id: str) -> str:
        normalized = re.sub(r"[^a-z0-9_-]", "", account_id.lower())
        if not normalized or normalized != account_id.lower():
            raise ValueError("Invalid account identifier")
        return normalized

    @property
    def _accounts_index_path(self) -> Path:
        return self.root / "accounts" / "index.json"

    def _account_path(self, platform: str, account_id: str) -> Path:
        return self.root / "accounts" / self._normalize_platform(platform) / f"{self._normalize_account_id(account_id)}.json"

    @staticmethod
    def _atomic_json_write(target: Path, value: Mapping[str, Any]) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        os.replace(temporary, target)

    def _load_accounts_index(self) -> Dict[str, Any]:
        target = self._accounts_index_path
        if not target.exists():
            return {"version": 1, "platforms": {}}
        try:
            value = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(value, dict) and isinstance(value.get("platforms"), dict):
                return value
        except (OSError, ValueError, TypeError):
            pass
        return {"version": 1, "platforms": {}}

    def _save_accounts_index(self, index: Mapping[str, Any]) -> None:
        self._atomic_json_write(self._accounts_index_path, index)

    def _migrate_legacy_account(self, platform: str) -> None:
        """Move a legacy single-account file into the account-aware store once."""

        platform = self._normalize_platform(platform)
        index = self._load_accounts_index()
        platform_index = index["platforms"].get(platform, {})
        if platform_index.get("accounts"):
            return
        legacy_path = self._platform_path(platform)
        if not legacy_path.exists():
            return
        try:
            credentials = json.loads(legacy_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return
        if not isinstance(credentials, dict) or not any(credentials.values()):
            return
        self._atomic_json_write(self._account_path(platform, "default"), credentials)
        now = datetime.now(timezone.utc).isoformat()
        index["platforms"][platform] = {
            "default_account_id": "default",
            "accounts": [{"id": "default", "name": "Default", "created_at": now, "updated_at": now}],
        }
        self._save_accounts_index(index)
        migrated_path = legacy_path.with_suffix(".json.migrated")
        os.replace(legacy_path, migrated_path)

    def list_accounts(self, platform: str | None = None) -> Dict[str, list[Dict[str, Any]]]:
        """Return redacted account metadata, never stored credential fields."""

        platforms = [self._normalize_platform(platform)] if platform else ["reddit", "youtube", "tiktok", "instagram", "facebook"]
        for item in platforms:
            self._migrate_legacy_account(item)
        index = self._load_accounts_index()
        result: Dict[str, list[Dict[str, Any]]] = {}
        for item in platforms:
            platform_index = index["platforms"].get(item, {})
            default_id = platform_index.get("default_account_id")
            accounts = []
            for account in platform_index.get("accounts", []):
                account_id = str(account.get("id", ""))
                if not account_id:
                    continue
                accounts.append({
                    "id": account_id,
                    "name": str(account.get("name") or "Account"),
                    "configured": self._account_path(item, account_id).exists(),
                    "is_default": account_id == default_id,
                    "created_at": account.get("created_at"),
                    "updated_at": account.get("updated_at"),
                })
            prefix = f"VIDEOMAKER2_{item.upper()}_"
            has_environment_credentials = any(key.startswith(prefix) and value for key, value in os.environ.items())
            if not accounts and has_environment_credentials:
                accounts.append({
                    "id": "environment",
                    "name": "Environment",
                    "configured": True,
                    "is_default": True,
                    "created_at": None,
                    "updated_at": None,
                })
            result[item] = accounts
        return result

    def save_account(
        self,
        platform: str,
        name: str,
        credentials: Mapping[str, str],
        *,
        account_id: str | None = None,
        make_default: bool = False,
    ) -> Dict[str, Any]:
        """Create or update one write-only platform account."""

        platform = self._normalize_platform(platform)
        self._migrate_legacy_account(platform)
        cleaned_name = str(name).strip()
        if not cleaned_name:
            raise ValueError("Account name is required")
        index = self._load_accounts_index()
        platform_index = index["platforms"].setdefault(platform, {"default_account_id": None, "accounts": []})
        existing = None
        if account_id:
            account_id = self._normalize_account_id(account_id)
            existing = next((item for item in platform_index["accounts"] if item.get("id") == account_id), None)
            if existing is None:
                raise ValueError("Account not found")
        else:
            account_id = uuid.uuid4().hex[:12]
        cleaned_credentials = {str(key): str(value) for key, value in credentials.items() if value is not None and str(value).strip()}
        target = self._account_path(platform, account_id)
        if cleaned_credentials:
            current = {}
            if target.exists():
                try:
                    current = json.loads(target.read_text(encoding="utf-8"))
                except (OSError, ValueError, TypeError):
                    current = {}
            current.update(cleaned_credentials)
            self._atomic_json_write(target, current)
        elif not target.exists():
            raise ValueError("Credentials are required for a new account")
        now = datetime.now(timezone.utc).isoformat()
        if existing is None:
            existing = {"id": account_id, "created_at": now}
            platform_index["accounts"].append(existing)
        existing.update({"name": cleaned_name, "updated_at": now})
        if make_default or not platform_index.get("default_account_id"):
            platform_index["default_account_id"] = account_id
        self._save_accounts_index(index)
        return next(item for item in self.list_accounts(platform)[platform] if item["id"] == account_id)

    def set_default_account(self, platform: str, account_id: str) -> Dict[str, Any]:
        platform = self._normalize_platform(platform)
        account_id = self._normalize_account_id(account_id)
        accounts = self.list_accounts(platform)[platform]
        if not any(item["id"] == account_id and item["configured"] for item in accounts):
            raise ValueError("Configured account not found")
        index = self._load_accounts_index()
        index["platforms"][platform]["default_account_id"] = account_id
        self._save_accounts_index(index)
        return next(item for item in self.list_accounts(platform)[platform] if item["id"] == account_id)

    def delete_account(self, platform: str, account_id: str) -> None:
        platform = self._normalize_platform(platform)
        account_id = self._normalize_account_id(account_id)
        index = self._load_accounts_index()
        platform_index = index["platforms"].get(platform, {})
        accounts = platform_index.get("accounts", [])
        remaining = [item for item in accounts if item.get("id") != account_id]
        if len(remaining) == len(accounts):
            raise ValueError("Account not found")
        target = self._account_path(platform, account_id)
        if target.exists():
            target.unlink()
        platform_index["accounts"] = remaining
        if platform_index.get("default_account_id") == account_id:
            platform_index["default_account_id"] = remaining[0]["id"] if remaining else None
        self._save_accounts_index(index)

    def load_account(self, platform: str, account_id: str | None = None) -> Dict[str, str]:
        """Load credentials for a selected account, defaulting deterministically."""

        platform = self._normalize_platform(platform)
        if account_id == "environment":
            prefix = f"VIDEOMAKER2_{platform.upper()}_"
            values = {
                key[len(prefix):].lower(): value
                for key, value in os.environ.items()
                if key.startswith(prefix) and value
            }
            if not values:
                raise ValueError("Configured account not found")
            return values
        self._migrate_legacy_account(platform)
        index = self._load_accounts_index()
        platform_index = index["platforms"].get(platform, {})
        resolved_id = account_id or platform_index.get("default_account_id")
        stored: Dict[str, str] = {}
        if resolved_id:
            target = self._account_path(platform, self._normalize_account_id(str(resolved_id)))
            if target.exists():
                try:
                    raw = json.loads(target.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        stored = {str(key): str(value) for key, value in raw.items() if value is not None}
                except (OSError, ValueError, TypeError):
                    stored = {}
        if account_id and not stored:
            raise ValueError("Configured account not found")
        if not account_id:
            prefix = f"VIDEOMAKER2_{platform.upper()}_"
            for key, value in os.environ.items():
                if key.startswith(prefix) and value:
                    stored[key[len(prefix):].lower()] = value
        return stored

    def save(self, platform: str, credentials: Mapping[str, str]) -> None:
        """Atomically save string credential fields for a platform."""
        accounts = self.list_accounts(platform)[self._normalize_platform(platform)]
        default = next((item for item in accounts if item["is_default"]), None)
        if not credentials:
            if default:
                self.delete_account(platform, default["id"])
            return
        self.save_account(platform, default["name"] if default else "Default", credentials, account_id=default["id"] if default else None, make_default=True)

    def load(self, platform: str) -> Dict[str, str]:
        """Load stored fields and apply environment-variable overrides."""

        return self.load_account(platform)

    def is_configured(self, platform: str, legacy_config: Mapping[str, Any] | None = None) -> bool:
        """Return whether stored, environment, or legacy credentials exist."""

        if any(value for value in self.load(platform).values()):
            return True
        legacy = legacy_config or {}
        nested = legacy.get("credentials") if isinstance(legacy, dict) else None
        if isinstance(nested, dict) and any(nested.values()):
            return True
        return any(value for key, value in legacy.items() if is_sensitive_key(str(key)) and value)

    def overlay(self, platform: str, config: Mapping[str, Any]) -> Dict[str, Any]:
        """Overlay write-only stored credentials onto runtime platform config."""

        merged = dict(config)
        merged.update(self.load(platform))
        return merged


def overlay_upload_credentials(
    config: Mapping[str, Any], store: CredentialStore | None = None
) -> Dict[str, Any]:
    """Overlay stored credentials onto every upload platform configuration."""

    store = store or CredentialStore()
    return {
        str(platform): store.overlay(str(platform), values if isinstance(values, dict) else {})
        for platform, values in config.items()
    }

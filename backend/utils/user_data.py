"""Stable per-user storage paths and non-destructive legacy migration.

Release files are replaceable. User configuration, catalogue/history databases,
browser profiles, upload state, and credentials are not. This module keeps
those concerns separate and gives both source and frozen runs the same paths.
"""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable

APP_DIR_NAME = "VideoMaker2"
MIGRATION_MARKER = ".legacy-migration-v1.json"


@dataclass(frozen=True)
class UserDataPaths:
    """Resolved locations for replaceable-release-independent user state."""

    root: Path
    config_path: Path
    data_dir: Path
    secrets_dir: Path
    profiles_dir: Path
    results_dir: Path
    backup_dir: Path

    @property
    def upload_state_path(self) -> Path:
        return self.data_dir / "upload_state.json"

    @property
    def media_index_path(self) -> Path:
        return self.data_dir / "media_index.sqlite3"

    @property
    def image_cache_dir(self) -> Path:
        return self.data_dir / "cache" / "images"

    def as_environment(self) -> Dict[str, str]:
        """Return the canonical environment-variable contract."""

        return {
            "VIDEOMAKER2_USER_HOME": str(self.root),
            "VIDEOMAKER2_CONFIG_PATH": str(self.config_path),
            "VIDEOMAKER2_DATA_DIR": str(self.data_dir),
            "VIDEOMAKER2_SECRETS_DIR": str(self.secrets_dir),
            "VIDEOMAKER2_PROFILES_DIR": str(self.profiles_dir),
            "VIDEOMAKER2_RESULTS_DIR": str(self.results_dir),
            "VIDEOMAKER2_BACKUP_DIR": str(self.backup_dir),
            "VIDEOMAKER2_UPLOAD_STATE": str(self.upload_state_path),
            "VIDEOMAKER2_MEDIA_INDEX": str(self.media_index_path),
            "VIDEOMAKER2_IMAGE_CACHE": str(self.image_cache_dir),
        }


def _default_user_root() -> Path:
    explicit = os.getenv("VIDEOMAKER2_USER_HOME")
    if explicit:
        return Path(explicit).expanduser().resolve()

    roaming = os.getenv("APPDATA")
    if roaming:
        return (Path(roaming).expanduser() / APP_DIR_NAME).resolve()

    xdg_data = os.getenv("XDG_DATA_HOME")
    if xdg_data:
        return (Path(xdg_data).expanduser() / APP_DIR_NAME).resolve()

    return (Path.home() / ".local" / "share" / APP_DIR_NAME).resolve()


def _default_backup_dir() -> Path:
    override = os.getenv("VIDEOMAKER2_BACKUP_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / "Documents" / f"{APP_DIR_NAME} Backups").resolve()


def _default_results_dir(root: Path, project_root: Path | None) -> Path:
    override = os.getenv("VIDEOMAKER2_RESULTS_DIR")
    if override:
        return Path(override).expanduser().resolve()

    # Keep an existing library visible without copying potentially many GB.
    # New installations use the user's Videos folder.
    if project_root is not None:
        legacy_results = project_root / "results"
        try:
            if legacy_results.is_dir() and any(legacy_results.iterdir()):
                return legacy_results.resolve()
        except OSError:
            pass

    videos = Path.home() / "Videos"
    if videos.parent.exists():
        return (videos / APP_DIR_NAME).resolve()
    return (root / "results").resolve()


def resolve_user_data_paths(project_root: Path | None = None) -> UserDataPaths:
    """Resolve user-state paths, honoring explicit deployment overrides."""

    root = _default_user_root()
    config_path = Path(
        os.getenv("VIDEOMAKER2_CONFIG_PATH", root / "settings" / "config.toml")
    ).expanduser().resolve()
    data_dir = Path(
        os.getenv("VIDEOMAKER2_DATA_DIR", root / "data")
    ).expanduser().resolve()
    secrets_dir = Path(
        os.getenv("VIDEOMAKER2_SECRETS_DIR", root / "secrets")
    ).expanduser().resolve()
    profiles_dir = Path(
        os.getenv("VIDEOMAKER2_PROFILES_DIR", root / "profiles")
    ).expanduser().resolve()

    return UserDataPaths(
        root=root,
        config_path=config_path,
        data_dir=data_dir,
        secrets_dir=secrets_dir,
        profiles_dir=profiles_dir,
        results_dir=_default_results_dir(root, project_root),
        backup_dir=_default_backup_dir(),
    )


def _copy_if_missing(source: Path, target: Path, migrated: list[str]) -> None:
    if not source.is_file() or target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    migrated.append(str(source))


def _copy_tree_if_missing(source: Path, target: Path, migrated: list[str]) -> None:
    if not source.is_dir() or target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, copy_function=shutil.copy2)
    migrated.append(str(source))


def _persistent_data_files(source: Path) -> Iterable[Path]:
    if not source.is_dir():
        return ()
    names = (
        "backgrounds_videos.json",
        "backgrounds_videos.json.bak",
        "campaigns.sqlite3",
        "generation_history.json",
        "media_index.sqlite3",
    )
    return tuple(source / name for name in names)


def migrate_legacy_user_data(project_root: Path, paths: UserDataPaths) -> Dict[str, object]:
    """Copy legacy user state into stable storage without removing originals."""

    marker = paths.data_dir / MIGRATION_MARKER
    if marker.exists():
        try:
            return json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return {"completed": True, "migrated": []}

    migrated: list[str] = []
    paths.config_path.parent.mkdir(parents=True, exist_ok=True)
    paths.data_dir.mkdir(parents=True, exist_ok=True)
    paths.secrets_dir.mkdir(parents=True, exist_ok=True)
    paths.profiles_dir.parent.mkdir(parents=True, exist_ok=True)

    _copy_if_missing(project_root / "config.toml", paths.config_path, migrated)
    _copy_if_missing(
        project_root / "config.toml.backup",
        paths.config_path.with_suffix(".toml.backup"),
        migrated,
    )

    for source in _persistent_data_files(project_root / "data"):
        _copy_if_missing(source, paths.data_dir / source.name, migrated)

    legacy_secrets = project_root / "secrets"
    _copy_if_missing(
        legacy_secrets / "upload_state.json",
        paths.upload_state_path,
        migrated,
    )
    _copy_if_missing(
        legacy_secrets / "upload_state.json.backup",
        paths.upload_state_path.with_suffix(".json.backup"),
        migrated,
    )
    _copy_tree_if_missing(project_root / "profiles", paths.profiles_dir, migrated)

    # Import account credentials through CredentialStore so plaintext legacy
    # JSON becomes Windows-DPAPI-protected data in the new location.
    try:
        from backend.services.credential_store import CredentialStore

        imported = CredentialStore(root=paths.secrets_dir).import_legacy_root(legacy_secrets)
        if imported:
            migrated.append(str(legacy_secrets / "accounts"))
    except (OSError, ValueError, TypeError):
        # Never make startup destructive or unusable because one old credential
        # file is malformed. The original remains untouched for recovery.
        pass

    result: Dict[str, object] = {
        "completed": True,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "source": str(project_root),
        "migrated": migrated,
        "legacy_preserved": True,
    }
    marker.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def configure_user_environment(
    project_root: Path,
    *,
    migrate: bool = True,
) -> UserDataPaths:
    """Set stable defaults once, while preserving administrator overrides."""

    paths = resolve_user_data_paths(project_root)
    for key, value in paths.as_environment().items():
        os.environ.setdefault(key, value)

    # Re-resolve after setdefault so a partial explicit deployment contract is
    # represented consistently.
    paths = resolve_user_data_paths(project_root)
    if migrate:
        migrate_legacy_user_data(project_root, paths)
    return paths

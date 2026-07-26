"""Safe export and restore for release-independent VideoMaker2 user state."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Dict, Iterable, Tuple

from backend.utils.user_data import UserDataPaths, resolve_user_data_paths

BACKUP_SCHEMA_VERSION = 1


class UserDataBackupService:
    """Create and restore backups without ever placing secrets in a release."""

    def __init__(self, paths: UserDataPaths | None = None) -> None:
        self.paths = paths or resolve_user_data_paths()

    def _normal_files(self) -> Iterable[Tuple[Path, str]]:
        if self.paths.config_path.is_file():
            yield self.paths.config_path, "settings/config.toml"

        config_backup = self.paths.config_path.with_suffix(".toml.backup")
        if config_backup.is_file():
            yield config_backup, "settings/config.toml.backup"

        if self.paths.data_dir.is_dir():
            for source in sorted(self.paths.data_dir.iterdir()):
                if source.is_file() and source.name != ".legacy-migration-v1.json":
                    yield source, f"data/{source.name}"

    @staticmethod
    def _protected_secret(source: Path) -> bool:
        if source.name == "index.json":
            return True
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return False
        return (
            isinstance(payload, dict)
            and payload.get("version") == 2
            and payload.get("protection") in {"windows-dpapi-user", "restricted-file"}
            and isinstance(payload.get("payload"), str)
        )

    def _secret_files(self) -> Iterable[Tuple[Path, str]]:
        if not self.paths.secrets_dir.is_dir():
            return
        for source in sorted(self.paths.secrets_dir.rglob("*.json")):
            if source.is_file() and self._protected_secret(source):
                relative = source.relative_to(self.paths.secrets_dir).as_posix()
                yield source, f"secrets/{relative}"

    def create_backup(self, *, prefix: str = "VideoMaker2-backup") -> Dict[str, object]:
        """Create a ZIP containing settings/data and protected credential blobs."""

        self.paths.backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        target = self.paths.backup_dir / f"{prefix}-{timestamp}.zip"
        files = [*self._normal_files(), *self._secret_files()]
        manifest = {
            "schema_version": BACKUP_SCHEMA_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "app": "VideoMaker2",
            "contains_raw_secrets": False,
            "credential_note": (
                "Windows DPAPI-protected credentials can only be restored by "
                "the same Windows user account."
            ),
            "results_included": False,
            "browser_profiles_included": False,
            "files": [archive for _, archive in files],
        }
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("backup-manifest.json", json.dumps(manifest, indent=2) + "\n")
            for source, archive_name in files:
                archive.write(source, archive_name)
        return {
            "success": True,
            "backup_file": str(target),
            "file_count": len(files),
            "contains_raw_secrets": False,
        }

    @staticmethod
    def _validate_member(name: str) -> PurePosixPath:
        path = PurePosixPath(name)
        if (
            path.is_absolute()
            or ".." in path.parts
            or not path.parts
            or path.parts[0] not in {"settings", "data", "secrets", "backup-manifest.json"}
        ):
            raise ValueError(f"Unsafe backup member: {name}")
        return path

    def restore_backup(self, backup_file: Path) -> Dict[str, object]:
        """Restore an explicit backup after first creating a recovery snapshot."""

        backup_file = Path(backup_file).expanduser().resolve()
        if not backup_file.is_file():
            raise FileNotFoundError(f"Backup not found: {backup_file}")

        recovery = self.create_backup(prefix="VideoMaker2-pre-restore")
        restored = 0
        with tempfile.TemporaryDirectory(prefix="videomaker2-restore-") as temporary:
            temporary_root = Path(temporary)
            with zipfile.ZipFile(backup_file, "r") as archive:
                names = archive.namelist()
                for name in names:
                    self._validate_member(name)
                try:
                    manifest = json.loads(archive.read("backup-manifest.json"))
                except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
                    raise ValueError("Backup manifest is missing or invalid") from exc
                if manifest.get("schema_version") != BACKUP_SCHEMA_VERSION:
                    raise ValueError("Unsupported backup version")
                archive.extractall(temporary_root)

            mappings = (
                (temporary_root / "settings" / "config.toml", self.paths.config_path),
                (
                    temporary_root / "settings" / "config.toml.backup",
                    self.paths.config_path.with_suffix(".toml.backup"),
                ),
            )
            for source, target in mappings:
                if source.is_file():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    restored += 1

            for section, target_root in (
                ("data", self.paths.data_dir),
                ("secrets", self.paths.secrets_dir),
            ):
                source_root = temporary_root / section
                if not source_root.is_dir():
                    continue
                for source in source_root.rglob("*"):
                    if not source.is_file():
                        continue
                    target = target_root / source.relative_to(source_root)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    try:
                        os.chmod(target, 0o600)
                    except OSError:
                        pass
                    restored += 1

        return {
            "success": True,
            "restored_files": restored,
            "pre_restore_backup": recovery["backup_file"],
            "restart_required": True,
        }

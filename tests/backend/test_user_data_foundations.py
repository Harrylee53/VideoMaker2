"""Regression coverage for stable storage, backups, and release guardrails."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from backend.services.credential_store import CredentialStore
from backend.services.user_data_backup_service import UserDataBackupService
from backend.utils.release_guard import evaluate_release, load_release_policy
from backend.utils.user_data import configure_user_environment


def _clear_storage_overrides(monkeypatch) -> None:
    for key in (
        "VIDEOMAKER2_USER_HOME",
        "VIDEOMAKER2_CONFIG_PATH",
        "VIDEOMAKER2_DATA_DIR",
        "VIDEOMAKER2_SECRETS_DIR",
        "VIDEOMAKER2_PROFILES_DIR",
        "VIDEOMAKER2_RESULTS_DIR",
        "VIDEOMAKER2_BACKUP_DIR",
        "VIDEOMAKER2_UPLOAD_STATE",
        "VIDEOMAKER2_MEDIA_INDEX",
        "VIDEOMAKER2_IMAGE_CACHE",
    ):
        monkeypatch.delenv(key, raising=False)


def test_legacy_user_state_is_copied_and_credentials_are_protected(tmp_path, monkeypatch):
    _clear_storage_overrides(monkeypatch)
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("VIDEOMAKER2_BACKUP_DIR", str(tmp_path / "backups"))
    project = tmp_path / "release"
    (project / "data").mkdir(parents=True)
    (project / "secrets" / "accounts" / "youtube").mkdir(parents=True)
    (project / "config.toml").write_text("[settings]\ntheme = \"dark\"\n", encoding="utf-8")
    (project / "data" / "generation_history.json").write_text("[]", encoding="utf-8")
    secret = "must-not-remain-readable"
    account_id = "main"
    (project / "secrets" / "accounts" / "index.json").write_text(
        json.dumps(
            {
                "version": 1,
                "platforms": {
                    "youtube": {
                        "default_account_id": account_id,
                        "accounts": [{"id": account_id, "name": "Main"}],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    legacy_account = project / "secrets" / "accounts" / "youtube" / f"{account_id}.json"
    legacy_account.write_text(json.dumps({"refresh_token": secret}), encoding="utf-8")

    paths = configure_user_environment(project)

    assert paths.config_path.read_text(encoding="utf-8").startswith("[settings]")
    assert (paths.data_dir / "generation_history.json").exists()
    protected_account = paths.secrets_dir / "accounts" / "youtube" / f"{account_id}.json"
    protected_text = protected_account.read_text(encoding="utf-8")
    assert secret not in protected_text
    assert json.loads(protected_text)["version"] == 2
    assert CredentialStore(paths.secrets_dir).load_account("youtube")["refresh_token"] == secret
    assert legacy_account.read_text(encoding="utf-8").find(secret) >= 0


def test_backup_contains_no_raw_secret_and_restore_requires_explicit_file(tmp_path, monkeypatch):
    _clear_storage_overrides(monkeypatch)
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("VIDEOMAKER2_BACKUP_DIR", str(tmp_path / "backups"))
    paths = configure_user_environment(tmp_path / "empty-release")
    paths.config_path.parent.mkdir(parents=True, exist_ok=True)
    paths.config_path.write_text("[settings]\ntheme = \"dark\"\n", encoding="utf-8")
    store = CredentialStore(paths.secrets_dir)
    store.save("youtube", {"refresh_token": "private-refresh-token"})

    result = UserDataBackupService(paths).create_backup()
    backup_path = Path(str(result["backup_file"]))

    assert result["contains_raw_secrets"] is False
    assert b"private-refresh-token" not in backup_path.read_bytes()
    with zipfile.ZipFile(backup_path) as archive:
        manifest = json.loads(archive.read("backup-manifest.json"))
        assert manifest["contains_raw_secrets"] is False
        assert "settings/config.toml" in archive.namelist()


def test_release_policy_blocks_april_snapshot_and_approves_current_build():
    policy = load_release_policy(
        Path(__file__).resolve().parents[2] / "release_policy.json"
    )
    april = evaluate_release(
        {
            "version": "1.0.0",
            "build_id": "april",
            "built_at": "2026-04-15T12:00:00Z",
            "packaged": True,
        },
        policy,
    )
    current = evaluate_release(
        {
            "version": "3.3.0",
            "build_id": "20260724.062232",
            "built_at": "2026-07-24T06:22:32.509952Z",
            "packaged": True,
        },
        policy,
    )

    assert april["stale"] is True
    assert april["release_status"] == "blocked"
    assert current["known_good"] is True
    assert current["release_status"] == "known-good"

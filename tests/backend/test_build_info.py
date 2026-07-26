import json

from backend.utils import build_info


def test_source_build_is_clearly_identified(monkeypatch):
    monkeypatch.setattr(build_info, "is_frozen", lambda: False)
    monkeypatch.setattr(build_info, "_app_version", lambda: "3.3.0")
    build_info.get_build_info.cache_clear()

    result = build_info.get_build_info()

    assert result["version"] == "3.3.0"
    assert result["build_id"] == "source"
    assert result["packaged"] is False
    assert result["display"] == "v3.3.0 (source)"


def test_packaged_build_reads_embedded_metadata(tmp_path, monkeypatch):
    metadata = {
        "version": "3.3.0",
        "build_id": "20260724.123456",
        "built_at": "2026-07-24T12:34:56Z",
    }
    (tmp_path / "build_info.json").write_text(json.dumps(metadata), encoding="utf-8")
    monkeypatch.setattr(build_info, "is_frozen", lambda: True)
    monkeypatch.setattr(build_info, "resource_path", lambda *parts: tmp_path.joinpath(*parts))
    build_info.get_build_info.cache_clear()

    result = build_info.get_build_info()

    assert result["packaged"] is True
    assert result["build_id"] == "20260724.123456"
    assert result["display"] == "v3.3.0 \u00b7 build 20260724.123456"

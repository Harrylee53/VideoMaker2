import pytest
from pathlib import Path

from backend.utils.runtime import (
    app_root,
    resource_path,
    resolve_backend_static_dir,
    resolve_frontend_dir,
    is_frozen,
)


class TestAppRoot:
    def test_app_root_returns_valid_path(self):
        root = app_root()
        assert root.exists()
        assert root.is_dir()

    def test_app_root_has_backend_directory(self):
        root = app_root()
        backend_dir = root / "backend"
        assert backend_dir.exists()
        assert backend_dir.is_dir()

    def test_app_root_has_config_directory(self):
        root = app_root()
        config_dir = root / "config"
        assert config_dir.exists()
        assert config_dir.is_dir()


class TestResourcePath:
    def test_resource_path_returns_valid_path(self):
        path = resource_path("backend", "app.py")
        assert path.exists()
        assert path.is_file()

    def test_resource_path_constructs_config_path(self):
        path = resource_path("config")
        assert path.exists()
        assert path.is_dir()

    def test_resource_path_handles_single_argument(self):
        path = resource_path("main.py")
        assert path.name == "main.py"


class TestResolveBackendStaticDir:
    def test_resolve_backend_static_dir_returns_valid_path_or_none(self):
        result = resolve_backend_static_dir()
        if result is not None:
            assert result.exists()
            assert result.is_dir()


class TestResolveFrontendDir:
    def test_resolve_frontend_dir_returns_valid_path_or_none(self):
        result = resolve_frontend_dir()
        if result is not None:
            assert result.exists()
            assert result.is_dir()

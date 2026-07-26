"""Regression checks for files required by the frozen application."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_generation_config_template_is_bundled() -> None:
    """The frozen generator must contain its hidden validation template."""
    template = PROJECT_ROOT / "utils" / ".config.template.toml"
    spec_text = (PROJECT_ROOT / "pyinstaller_config.spec").read_text(encoding="utf-8")

    assert template.is_file()
    assert 'project_root / "utils" / ".config.template.toml"' in spec_text


def test_dynamic_web_and_generation_modules_are_collected() -> None:
    """Launcher modes loaded through imports/runpy must be explicit."""
    spec_text = (PROJECT_ROOT / "pyinstaller_config.spec").read_text(encoding="utf-8")

    assert "sys.path.insert(0, str(project_root))" in spec_text
    assert '"main"' in spec_text
    assert '"video_creation"' in spec_text
    assert '"tkinter"' in spec_text
    assert '"_tkinter"' in spec_text
    assert 'copy_metadata(distribution_name)' in spec_text
    assert '"imageio"' in spec_text


def test_distribution_uses_fast_starting_one_folder_layout() -> None:
    """Generation children must not re-extract the full one-file bundle."""
    spec_text = (PROJECT_ROOT / "pyinstaller_config.spec").read_text(encoding="utf-8")

    assert "exclude_binaries=True" in spec_text
    assert "coll = COLLECT(" in spec_text

import re
from pathlib import Path
from typing import Dict, Optional, Tuple

import toml
from rich.console import Console

from utils.console import handle_input
from config.manager import ConfigManager
from config.validation import all_checks as checks, module_checks_map


def _safe_type_convert(type_name: str, value):
    """Safely convert value to the specified type without using eval()."""
    if type_name == "int":
        return int(value)
    elif type_name == "str":
        return str(value)
    elif type_name == "bool":
        return True if value in ("True", "true", "1") else False
    elif type_name == "float":
        return float(value)
    else:
        raise ValueError(f"Unknown type: {type_name}")


console = Console()
config = {}  # Initialize as empty dict, not dict type
config_manager: Optional[ConfigManager] = None


def get_tts_settings() -> Dict:
    """Get TTS configuration section."""
    if config_manager and config_manager.unified_config:
        return config_manager.get_section("settings.tts") or {}
    return config.get("settings", {}).get("tts", {})


def get_reddit_settings() -> Dict:
    """Get Reddit configuration section."""
    if config_manager and config_manager.unified_config:
        reddit_config = {}
        creds = config_manager.get_section("reddit.creds")
        thread = config_manager.get_section("reddit.thread")
        if creds:
            reddit_config["creds"] = creds
        if thread:
            reddit_config["thread"] = thread
        return reddit_config
    return config.get("reddit", {})


def get_app_settings() -> Dict:
    """Get general settings configuration."""
    if config_manager and config_manager.unified_config:
        return config_manager.get_section("settings") or {}
    return config.get("settings", {})


def get_background_settings() -> Dict:
    """Get background configuration section."""
    if config_manager and config_manager.unified_config:
        return config_manager.get_section("settings.background") or {}
    return config.get("settings", {}).get("background", {})


def get_playwright_settings() -> Dict:
    """Get Playwright configuration section."""
    if config_manager and config_manager.unified_config:
        return config_manager.get_section("settings.playwright") or {}
    return config.get("settings", {}).get("playwright", {})


def get_video_quality_settings() -> Dict:
    """Get output quality settings, including the configured frame rate."""
    if config_manager and config_manager.unified_config:
        module = config_manager.get_module("video_quality") or {}
        if module:
            return module
        return config_manager.get_section("settings.video_quality") or {}
    return config.get("settings", {}).get("video_quality", {})


def get_ai_settings() -> Dict:
    """Get AI configuration section."""
    if config_manager and config_manager.unified_config:
        return config_manager.get_section("ai") or {}
    return config.get("ai", {})


def get_upload_settings() -> Dict:
    """Get upload configuration with per-platform defaults."""
    if config_manager and config_manager.unified_config:
        upload_config = config_manager.get_module("upload") or {}
    else:
        # Use legacy "uploads" key for backward compatibility with legacy config
        if isinstance(config, dict):
            upload_config = config.get("uploads", {})
        else:
            upload_config = {}
    
    # Ensure platform sections exist with defaults
    platforms = {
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
            "session_id_path": "secrets/tiktok_session.txt",
            "username": "",
            "password": "",
            "profile_dir": "profiles/tiktok",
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
    
    # Merge with actual config, preserving user settings
    result = {}
    for platform, defaults in platforms.items():
        result[platform] = {**defaults}
        if platform in upload_config:
            result[platform].update(upload_config[platform])
    
    return result


def get_config_manager() -> Optional[ConfigManager]:
    """Return the active ConfigManager instance."""
    return config_manager


def get_section(section_path: str, default=None):
    """Retrieve a specific configuration section using dot notation."""
    manager = get_config_manager()
    if manager and manager.unified_config:
        result = manager.get_section(section_path)
        if result is not None:
            return result
    
    # Fallback to legacy dictionary access
    parts = section_path.split('.')
    current = config
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def update_config_value(section_path: str, value) -> bool:
    """
    Update a configuration value and persist to disk.
    
    Args:
        section_path: Dot-separated path to config value (e.g., "settings.tts.random_voice")
        value: New value to set
        
    Returns:
        True if successful, False otherwise
    """
    manager = get_config_manager()
    if not manager:
        return False
        
    # Navigate to the right location in the unified config
    parts = section_path.split('.')
    current = config
    for part in parts[:-1]:
        if part not in current:
            current[part] = {}
        current = current[part]
    
    # Set the value
    current[parts[-1]] = value
    
    # Save via config manager
    manager.unified_config = config
    return manager.save(config)


def crawl(obj: dict, func=None, path=None):
    if func is None:
        return
    if path is None:
        path = []
    for key in obj.keys():
        if type(obj[key]) is dict:
            crawl(obj[key], func, path + [key])
            continue
        func(path + [key], obj[key])


def check(value, checks, name):
    print(f"Debug: Checking {name}, value = {value}, checks = {checks}")
    def get_check_value(key, default_result):
        return checks[key] if key in checks else default_result

    incorrect = False
    if value == {}:
        incorrect = True
    if not incorrect and "type" in checks:
        try:
            value = _safe_type_convert(checks["type"], value)
        except (ValueError, TypeError):
            incorrect = True

    # Normalize post_lang and voice_choice case
    if name == "reddit.thread.post_lang" and isinstance(value, str):
        value = value.replace('Us', 'US').replace('us', 'US').replace('Uk', 'UK').replace('uk', 'UK')
    if name == "settings.tts.voice_choice" and isinstance(value, str):
        value = value.lower()

    if (
        not incorrect and "options" in checks and value not in checks["options"]
    ):
        incorrect = True
    if (
        not incorrect
        and "regex" in checks
        and (
            (isinstance(value, str) and re.match(checks["regex"], value) is None)
            or not isinstance(value, str)
        )
    ):
        incorrect = True

    if (
        not incorrect
        and not hasattr(value, "__iter__")
        and (
            ("nmin" in checks and checks["nmin"] is not None and value < checks["nmin"])
            or ("nmax" in checks and checks["nmax"] is not None and value > checks["nmax"])
        )
    ):
        incorrect = True
    if (
        not incorrect
        and hasattr(value, "__iter__")
        and (
            ("nmin" in checks and checks["nmin"] is not None and len(value) < checks["nmin"])
            or ("nmax" in checks and checks["nmax"] is not None and len(value) > checks["nmax"])
        )
    ):
        incorrect = True

    if incorrect:
        if name == "reddit.thread.post_lang":
            value = "en-US"
            print(f"Set default post_lang to 'en-US' for {name}")
        elif name == "settings.tts.voice_choice":
            value = "googletranslate"
            print(f"Set default voice_choice to 'googletranslate' for {name}")
        else:
            value = handle_input(
                message=f"{name}=",
                default=get_check_value("default", ""),
                optional=get_check_value("optional", False),
                extra_info=get_check_value("explanation", ""),
                options=get_check_value("options", None),
                check_type=get_check_value("type", False),
                match=get_check_value("regex", ""),
                err_message=get_check_value("input_error", ""),
                nmin=get_check_value("nmin", None),
                nmax=get_check_value("nmax", None),
                oob_error=get_check_value("oob_error", ""),
            )
    return value


def crawl_and_check(toml_dict: dict, path: list, checks: dict):
    for key in toml_dict:
        new_path = path + [key]
        new_key = ".".join(new_path)
        if type(toml_dict[key]) is dict:
            crawl_and_check(toml_dict[key], new_path, checks)
        else:
            if new_key in checks:
                toml_dict[key] = check(toml_dict[key], checks[new_key], new_key)


def ensure_tts_defaults(config_dict: Dict) -> None:
    settings_dict = config_dict.setdefault("settings", {})
    tts_dict = settings_dict.setdefault("tts", {})
    tts_dict.setdefault("parallel_synthesis", False)
    tts_dict.setdefault("max_workers", 4)
    tts_dict.setdefault("retry_attempts", 3)
    tts_dict.setdefault("random_voice", False)
    tts_dict.setdefault("no_emojis", False)
    tts_dict.setdefault("silence_duration", 0.5)


def ensure_playwright_defaults(config_dict: Dict) -> None:
    settings_dict = config_dict.setdefault("settings", {})
    playwright_dict = settings_dict.setdefault("playwright", {})
    playwright_dict.setdefault("reuse_browser", False)
    playwright_dict.setdefault("launch_timeout", 30000)


def restore_from_backup(config_file: str) -> bool:
    """Attempt to restore config from backup file."""
    import shutil
    from pathlib import Path
    
    config_path = Path(config_file)
    backup_path = config_path.with_suffix('.toml.backup')
    
    if backup_path.exists():
        try:
            shutil.copy2(backup_path, config_path)
            console.print(f"[green]Config restored from backup: {backup_path}")
            return True
        except Exception as e:
            console.print(f"[red]Failed to restore from backup: {e}")
            return False
    return False


def check_toml(template_file, config_file) -> Dict:
    """
    Load and validate configuration using ConfigManager.
    
    Supports both legacy (single config.toml) and modular (multiple config files) modes.
    Falls back to legacy behavior when needed for backward compatibility.
    
    Args:
        template_file: Path to template file (used for validation)
        config_file: Path to config file or directory
        
    Returns:
        Configuration dictionary or False on failure
    """
    global config, config_manager
    config = None
    
    # Load template for validation
    try:
        template = toml.load(template_file)
    except Exception as error:
        console.print(f"[red bold]Encountered error when trying to load {template_file}: {error}")
        return False
    
    # Initialize ConfigManager
    try:
        config_manager = ConfigManager(config_file)
        console.print(f"[blue]Using {'modular' if config_manager.is_modular else 'legacy'} configuration mode")
    except Exception as e:
        console.print(f"[red bold]Failed to initialize ConfigManager: {e}")
        return False
    
    # Load configuration
    try:
        config = config_manager.load()
        if config is None:
            config = {}
        ensure_tts_defaults(config)
        ensure_playwright_defaults(config)
        print(f"Debug: Loaded voice_choice: {config.get('settings', {}).get('tts', {}).get('voice_choice', 'Not found')}")
        print(f"Debug: Loaded post_lang: {config.get('reddit', {}).get('thread', {}).get('post_lang', 'Not found')}")
    except toml.TomlDecodeError:
        console.print(f"[red bold]Config file {config_file} is corrupted or invalid.")
        
        # Try to restore from backup (legacy mode)
        if not config_manager.is_modular and restore_from_backup(config_file):
            console.print("[green]Attempting to reload restored config...")
            try:
                config = config_manager.load()
                ensure_tts_defaults(config)
                ensure_playwright_defaults(config)
                console.print("[green]Config successfully restored from backup!")
                return config
            except Exception as e:
                console.print(f"[red]Restored backup is also corrupted: {e}")
        
        console.print(
            f"""[blue]Couldn't read {config_file} and no valid backup found.
Overwrite it?(y/n)"""
        )
        if not input().startswith("y"):
            print("Unable to read config, and not allowed to overwrite it. Giving up.")
            return False
        else:
            if not config_manager.is_modular:
                try:
                    with open(config_file, "w") as f:
                        f.write("")
                    config = {}
                    ensure_tts_defaults(config)
                except OSError:
                    console.print(
                        f"[red bold]Failed to overwrite {config_file}. Giving up.\nSuggestion: check {config_file} permissions for the user."
                    )
                    return False
            else:
                console.print("[yellow]Modular mode: creating default templates")
                config = {}
                ensure_tts_defaults(config)
    except FileNotFoundError:
        console.print(
            f"""[blue]Couldn't find {config_file}
Creating it now."""
        )
        try:
            if not config_manager.is_modular:
                with open(config_file, "x") as f:
                    f.write("")
            config = {}
            ensure_tts_defaults(config)
            ensure_playwright_defaults(config)
        except OSError:
            console.print(
                f"[red bold]Failed to write to {config_file}. Giving up.\nSuggestion: check the folder's permissions for the user."
            )
            return False

    console.print(
        """\
[blue bold]###############################
#                             #
# Checking TOML configuration #
#                             #
###############################
If you see any prompts, that means that you have unset/incorrectly set variables, please input the correct values.\
"""
    )
    crawl(template, check_vars)
    
    # Save using ConfigManager
    config_manager.unified_config = config
    config_manager.save(config)
    
    return config


def check_vars(path: list, value):
    global config
    crawl_and_check(config, path, checks)


if __name__ == "__main__":
    directory = Path().absolute()
    check_toml(f"{directory}/utils/.config.template.toml", "config.toml")

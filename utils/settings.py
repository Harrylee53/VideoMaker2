import re
from pathlib import Path
from typing import Dict, Optional, Tuple

import toml
from rich.console import Console

from utils.console import handle_input
from config.manager import ConfigManager
from config.validation import all_checks as checks, module_checks_map

console = Console()
config = dict  # autocomplete
config_manager: Optional[ConfigManager] = None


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
            value = eval(checks["type"])(value)
        except:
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
                except:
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
        except:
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

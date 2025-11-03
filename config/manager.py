"""
ConfigManager: Handles modular configuration loading and backward compatibility.

This module manages both the new modular configuration system (split into multiple TOML files)
and the legacy monolithic config.toml for backward compatibility.

Module Mapping:
- App.toml: General settings (settings.*) + paths
- VideoGeneratorConfig.toml: Playwright and GPU settings
- TTSConfig.toml: All TTS settings and engine configurations
- RedditConfig.toml: Reddit credentials, thread settings, and AI similarity
- BackgroundConfig.toml: Background video/audio settings
- CompilationsConfig.toml: Compilation settings
- UploadConfig.toml: Upload platform configurations
"""

import shutil
from pathlib import Path
from typing import Dict, Optional
import toml
from rich.console import Console

console = Console()

# Module file names
MODULE_FILES = {
    "app": "App.toml",
    "video_generator": "VideoGeneratorConfig.toml",
    "tts": "TTSConfig.toml",
    "reddit": "RedditConfig.toml",
    "background": "BackgroundConfig.toml",
    "compilations": "CompilationsConfig.toml",
    "upload": "UploadConfig.toml",
}

APP_SETTING_KEYS = [
    "allow_nsfw",
    "theme",
    "times_to_run",
    "opacity",
    "storymode",
    "storymodemethod",
    "storymode_max_length",
    "resolution_w",
    "resolution_h",
    "zoom",
    "channel_name",
]


class ConfigManager:
    """Manages modular and legacy configuration loading/saving."""
    
    def __init__(self, config_path: str = "config.toml"):
        """
        Initialize ConfigManager.
        
        Args:
            config_path: Path to config file or directory. If a file, uses legacy mode.
                        If a directory or if modular files exist, uses modular mode.
        """
        self.config_path = Path(config_path)
        self.is_modular = self._detect_mode()
        self.config_dir = self._get_config_dir()
        self.unified_config: Dict = {}
        self.modules: Dict[str, Dict] = {}
        
    def _detect_mode(self) -> bool:
        """
        Detect whether to use modular or legacy mode.
        
        Returns:
            True if modular mode should be used, False for legacy mode.
        """
        # If path is explicitly a directory
        if self.config_path.is_dir():
            return True
            
        # If path points to a file and it exists, use legacy mode
        if self.config_path.is_file():
            return False
            
        # If modular files exist in config/ directory, use modular mode
        config_dir = Path("config")
        if config_dir.exists() and config_dir.is_dir():
            for module_file in MODULE_FILES.values():
                if (config_dir / module_file).exists():
                    return True
                    
        # Default to legacy mode for backward compatibility
        return False
        
    def _get_config_dir(self) -> Path:
        """Get the configuration directory path."""
        if self.is_modular:
            if self.config_path.is_dir():
                return self.config_path
            return Path("config")
        return self.config_path.parent
        
    def load(self) -> Dict:
        """
        Load configuration in either modular or legacy mode.
        
        Returns:
            Unified configuration dictionary matching legacy structure.
        """
        if self.is_modular:
            self.unified_config = self._load_modular()
        else:
            self.unified_config = self._load_legacy()
            
        return self.unified_config
        
    def _load_legacy(self) -> Dict:
        """Load configuration from legacy config.toml file."""
        try:
            if self.config_path.exists():
                config = toml.load(self.config_path)
                console.print(f"[green]Loaded legacy config from {self.config_path}")
                return config
            else:
                console.print(f"[yellow]Legacy config file {self.config_path} not found, returning empty config")
                return {}
        except Exception as e:
            console.print(f"[red]Error loading legacy config: {e}")
            return {}
            
    def _load_modular(self) -> Dict:
        """
        Load all modular configuration files and merge into unified structure.
        
        Returns:
            Merged configuration dictionary.
        """
        merged = {}
        self.modules = {}
        
        # Load each module
        app_config = self._load_module("app")
        self.modules["app"] = app_config
        tts_config = self._load_module("tts")
        self.modules["tts"] = tts_config
        reddit_config = self._load_module("reddit")
        self.modules["reddit"] = reddit_config
        background_config = self._load_module("background")
        self.modules["background"] = background_config
        video_gen_config = self._load_module("video_generator")
        self.modules["video_generator"] = video_gen_config
        compilations_config = self._load_module("compilations")
        self.modules["compilations"] = compilations_config
        upload_config = self._load_module("upload")
        self.modules["upload"] = upload_config
        
        # Merge App.toml (settings + paths)
        if app_config:
            if "settings" in app_config:
                merged.setdefault("settings", {}).update(app_config["settings"])
            if "paths" in app_config:
                merged["paths"] = app_config["paths"]
                
        # Merge VideoGeneratorConfig.toml (settings.playwright, settings.gpu)
        if video_gen_config:
            if "playwright" in video_gen_config:
                merged.setdefault("settings", {})["playwright"] = video_gen_config["playwright"]
            if "gpu" in video_gen_config:
                merged.setdefault("settings", {})["gpu"] = video_gen_config["gpu"]
                
        # Merge TTSConfig.toml (settings.tts)
        if tts_config:
            merged.setdefault("settings", {})["tts"] = tts_config
            
        # Merge RedditConfig.toml (reddit.*, ai)
        if reddit_config:
            if "creds" in reddit_config:
                merged.setdefault("reddit", {})["creds"] = reddit_config["creds"]
            if "thread" in reddit_config:
                merged.setdefault("reddit", {})["thread"] = reddit_config["thread"]
            if "ai" in reddit_config:
                merged["ai"] = reddit_config["ai"]
                
        # Merge BackgroundConfig.toml (settings.background)
        if background_config:
            merged.setdefault("settings", {})["background"] = background_config
            
        # Merge CompilationsConfig.toml
        if compilations_config:
            merged["compilations"] = compilations_config
            
        # Merge UploadConfig.toml (uploads.*)
        if upload_config:
            merged["uploads"] = upload_config
            
        return merged
        
    def _load_module(self, module_key: str) -> Optional[Dict]:
        """
        Load a single module configuration file.
        
        Args:
            module_key: Key identifying the module (e.g., 'app', 'tts')
            
        Returns:
            Module configuration dictionary or None if not found.
        """
        module_file = self.config_dir / MODULE_FILES[module_key]
        
        try:
            if module_file.exists():
                config = toml.load(module_file)
                console.print(f"[green]Loaded module: {module_file}")
                return config
            else:
                console.print(f"[yellow]Module file {module_file} not found")
                return None
        except Exception as e:
            console.print(f"[red]Error loading module {module_file}: {e}")
            return None
            
    def save(self, config: Dict) -> bool:
        """
        Save configuration in the appropriate mode.
        
        Args:
            config: Unified configuration dictionary to save.
            
        Returns:
            True if save was successful, False otherwise.
        """
        if self.is_modular:
            return self._save_modular(config)
        else:
            return self._save_legacy(config)
            
    def _save_legacy(self, config: Dict) -> bool:
        """Save configuration to legacy config.toml file."""
        try:
            # Create backup
            if self.config_path.exists():
                backup_path = self.config_path.with_suffix('.toml.backup')
                shutil.copy2(self.config_path, backup_path)
                
            # Write config
            with open(self.config_path, 'w') as f:
                toml.dump(config, f)
                
            console.print(f"[green]Saved legacy config to {self.config_path}")
            return True
        except Exception as e:
            console.print(f"[red]Error saving legacy config: {e}")
            return False
            
    def _save_modular(self, config: Dict) -> bool:
        """
        Save configuration to modular files.
        
        Args:
            config: Unified configuration dictionary.
            
        Returns:
            True if all saves successful, False otherwise.
        """
        success = True
        
        # Ensure config directory exists
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        # Split and save each module
        try:
            # App.toml: general settings + paths
            app_data = {"settings": {}}
            if "settings" in config:
                for key in APP_SETTING_KEYS:
                    if key in config["settings"]:
                        app_data["settings"][key] = config["settings"][key]
            if "paths" in config:
                app_data["paths"] = config["paths"]
            success &= self._save_module("app", app_data)
            
            # VideoGeneratorConfig.toml: playwright + gpu
            video_gen_data = {}
            if "settings" in config:
                if "playwright" in config["settings"]:
                    video_gen_data["playwright"] = config["settings"]["playwright"]
                if "gpu" in config["settings"]:
                    video_gen_data["gpu"] = config["settings"]["gpu"]
            success &= self._save_module("video_generator", video_gen_data)
            
            # TTSConfig.toml: all tts settings
            if "settings" in config and "tts" in config["settings"]:
                success &= self._save_module("tts", config["settings"]["tts"])
                
            # RedditConfig.toml: reddit.* + ai
            reddit_data = {}
            if "reddit" in config:
                if "creds" in config["reddit"]:
                    reddit_data["creds"] = config["reddit"]["creds"]
                if "thread" in config["reddit"]:
                    reddit_data["thread"] = config["reddit"]["thread"]
            if "ai" in config:
                reddit_data["ai"] = config["ai"]
            success &= self._save_module("reddit", reddit_data)
            
            # BackgroundConfig.toml: settings.background
            if "settings" in config and "background" in config["settings"]:
                success &= self._save_module("background", config["settings"]["background"])
                
            # CompilationsConfig.toml
            if "compilations" in config:
                success &= self._save_module("compilations", config["compilations"])
                
            # UploadConfig.toml
            if "uploads" in config:
                success &= self._save_module("upload", config["uploads"])
                
        except Exception as e:
            console.print(f"[red]Error saving modular config: {e}")
            return False
            
        return success
        
    def _save_module(self, module_key: str, data: Dict) -> bool:
        """
        Save a single module configuration file with atomic write and backup.
        
        Args:
            module_key: Key identifying the module.
            data: Configuration data for this module.
            
        Returns:
            True if successful, False otherwise.
        """
        module_file = self.config_dir / MODULE_FILES[module_key]
        
        try:
            # Create backup if file exists
            if module_file.exists():
                backup_path = module_file.with_suffix('.toml.backup')
                shutil.copy2(module_file, backup_path)
                
            # Write to temp file first (atomic write)
            temp_file = module_file.with_suffix('.toml.tmp')
            with open(temp_file, 'w') as f:
                toml.dump(data, f)
                
            # Move temp to actual file
            temp_file.replace(module_file)
            
            console.print(f"[green]Saved module: {module_file}")
            return True
        except Exception as e:
            console.print(f"[red]Error saving module {module_file}: {e}")
            return False
            
    def get_section(self, section_path: str) -> Optional[Dict]:
        """
        Get a specific configuration section.
        
        Args:
            section_path: Dot-separated path (e.g., 'settings.tts', 'reddit.creds')
            
        Returns:
            Configuration section or None if not found.
        """
        parts = section_path.split('.')
        current = self.unified_config
        
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None
                
        return current
        
    def restore_module_from_backup(self, module_key: str) -> bool:
        """
        Restore a module from its backup file.
        
        Args:
            module_key: Key identifying the module.
            
        Returns:
            True if restore was successful, False otherwise.
        """
        module_file = self.config_dir / MODULE_FILES[module_key]
        backup_path = module_file.with_suffix('.toml.backup')
        
        if backup_path.exists():
            try:
                shutil.copy2(backup_path, module_file)
                console.print(f"[green]Restored {module_file} from backup")
                return True
            except Exception as e:
                console.print(f"[red]Failed to restore {module_file}: {e}")
                return False
        else:
            console.print(f"[yellow]No backup found for {module_file}")
            return False
            
    def create_module_from_template(self, module_key: str) -> bool:
        """
        Create a module file from its template with defaults.
        
        Args:
            module_key: Key identifying the module.
            
        Returns:
            True if creation was successful, False otherwise.
        """
        template_dir = Path("config/templates")
        template_file = template_dir / MODULE_FILES[module_key]
        module_file = self.config_dir / MODULE_FILES[module_key]
        
        if template_file.exists():
            try:
                shutil.copy2(template_file, module_file)
                console.print(f"[green]Created {module_file} from template")
                return True
            except Exception as e:
                console.print(f"[red]Failed to create {module_file}: {e}")
                return False
        else:
            console.print(f"[yellow]No template found for {module_file}")
            return False

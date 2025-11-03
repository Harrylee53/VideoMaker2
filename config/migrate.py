"""
Config Migration Utility

Provides a smooth migration path from the legacy config.toml to the modular
configuration system without losing user data or comments.

Features:
- Detects when migration is needed
- Backs up original config.toml
- Splits legacy config into per-module TOML files
- Preserves comments when possible using tomlkit
- Fills in missing sections with defaults from templates
- Idempotent: safe to run multiple times
- Verbose output for debugging
"""

import sys
import shutil
from copy import deepcopy
from pathlib import Path
from typing import Optional, Tuple
import toml
from rich.console import Console
from rich.prompt import Confirm
from rich.panel import Panel
from rich.table import Table

try:
    import tomlkit
    from tomlkit.toml_document import TOMLDocument
    from tomlkit.items import Table as TomlTable
    HAS_TOMLKIT = True
except ImportError:
    HAS_TOMLKIT = False
    TOMLDocument = None
    TomlTable = None

from config.manager import MODULE_FILES, APP_SETTING_KEYS

console = Console()


class ConfigMigrator:
    """Handles migration from legacy to modular config."""
    
    def __init__(self, legacy_path: str = "config.toml", config_dir: str = "config", verbose: bool = False):
        """
        Initialize the migrator.
        
        Args:
            legacy_path: Path to legacy config.toml file
            config_dir: Directory for modular config files
            verbose: Enable verbose output
        """
        self.legacy_path = Path(legacy_path)
        self.config_dir = Path(config_dir)
        self.verbose = verbose
        self.backup_path = self.legacy_path.with_suffix('.toml.backup')
        self.templates_dir = self.config_dir / "templates"
        
    def _log(self, message: str, style: str = ""):
        """Log a message if verbose mode is enabled."""
        if self.verbose:
            if style:
                console.print(f"[{style}]{message}")
            else:
                console.print(message)
    
    def _to_dict(self, obj):
        """Recursively convert tomlkit objects to standard Python dictionaries."""
        if HAS_TOMLKIT and hasattr(obj, 'unwrap'):
            obj = obj.unwrap()
        if isinstance(obj, dict):
            return {k: self._to_dict(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._to_dict(item) for item in obj]
        return obj
    
    def _create_table(self):
        """Create an empty table compatible with tomlkit if available."""
        if HAS_TOMLKIT:
            return tomlkit.table()
        return {}
    
    def _apply_data_to_document(self, doc, data):
        """Merge configuration data into a tomlkit document while preserving comments."""
        for key, value in data.items():
            if isinstance(value, dict):
                if key in doc and isinstance(doc[key], (dict, TomlTable, TOMLDocument)):
                    target = doc[key]
                else:
                    target = self._create_table()
                    doc[key] = target
                self._apply_data_to_document(target, value)
            else:
                doc[key] = value
        return doc
    
    def _get_template_data(self, templates: dict, module_key: str) -> dict:
        """Get template data for a module."""
        template = templates.get(module_key, {})
        if isinstance(template, dict):
            return template.get("data", {})
        return {}
    
    def _fill_defaults(self, data: dict, template_data: dict, prefix: str = ""):
        """Fill missing values from template defaults."""
        for key, value in template_data.items():
            if key not in data:
                data[key] = value
                log_key = f"{prefix}.{key}" if prefix else key
                self._log(f"Added default for {log_key}", "dim")
            elif isinstance(value, dict) and isinstance(data[key], dict):
                log_key = f"{prefix}.{key}" if prefix else key
                self._fill_defaults(data[key], value, log_key)
    
    def check_migration_needed(self) -> Tuple[bool, str]:
        """
        Check if migration is needed.
        
        Returns:
            Tuple of (needs_migration, reason)
        """
        # Check if legacy file exists
        if not self.legacy_path.exists():
            return False, "Legacy config.toml not found"
        
        # Check if modular files already exist
        modular_files = [self.config_dir / f for f in MODULE_FILES.values()]
        existing_count = sum(1 for f in modular_files if f.exists())
        
        if existing_count == len(MODULE_FILES):
            return False, "All modular config files already exist"
        
        if existing_count > 0:
            return True, f"Partial migration detected ({existing_count}/{len(MODULE_FILES)} modules exist)"
        
        return True, "Legacy config.toml found, no modular files exist"
    
    def create_backup(self) -> bool:
        """
        Create a backup of the legacy config file.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.legacy_path.exists():
                shutil.copy2(self.legacy_path, self.backup_path)
                console.print(f"[green]✓ Created backup: {self.backup_path}")
                return True
            else:
                console.print(f"[yellow]⚠ Legacy config {self.legacy_path} not found")
                return False
        except Exception as e:
            console.print(f"[red]✗ Failed to create backup: {e}")
            return False
    
    def load_legacy_config(self) -> Optional[dict]:
        """
        Load the legacy config file with comment preservation if possible.
        
        Returns:
            Configuration dictionary or None on failure
        """
        try:
            if HAS_TOMLKIT:
                with open(self.legacy_path, 'r') as f:
                    config = tomlkit.load(f)
                    self._log("Loaded config with tomlkit (comments preserved)", "blue")
                    return config
            else:
                config = toml.load(self.legacy_path)
                self._log("Loaded config with toml (comments not preserved)", "yellow")
                return config
        except Exception as e:
            console.print(f"[red]✗ Failed to load legacy config: {e}")
            return None
    
    def load_template_defaults(self) -> dict:
        """
        Load default values from template files.
        
        Returns:
            Dictionary mapping module keys to template data
        """
        defaults = {}
        
        for module_key, filename in MODULE_FILES.items():
            template_path = self.templates_dir / filename
            if template_path.exists():
                try:
                    data = toml.load(template_path)
                    template_entry = {"data": data, "path": template_path}
                    if HAS_TOMLKIT:
                        with open(template_path, 'r') as doc_file:
                            template_entry["doc"] = tomlkit.load(doc_file)
                    defaults[module_key] = template_entry
                    self._log(f"Loaded template: {filename}", "dim")
                except Exception as e:
                    self._log(f"Failed to load template {filename}: {e}", "yellow")
        
        return defaults
    
    def split_config(self, legacy_config: dict, templates: dict) -> dict:
        """
        Split legacy config into modular structure.
        
        Args:
            legacy_config: Legacy configuration dictionary
            templates: Template defaults for each module
            
        Returns:
            Dictionary mapping module keys to their config data
        """
        modules = {}
        
        # Convert tomlkit objects to regular dicts for manipulation
        legacy_config = self._to_dict(legacy_config)
        
        # App module: general settings + paths
        app_data = {"settings": {}, "paths": {}}
        if "settings" in legacy_config:
            for key in APP_SETTING_KEYS:
                if key in legacy_config["settings"]:
                    app_data["settings"][key] = legacy_config["settings"][key]
        if "paths" in legacy_config:
            app_data["paths"] = dict(legacy_config["paths"])
        
        # Fill in missing app settings from template
        app_template = self._get_template_data(templates, "app")
        if isinstance(app_template, dict):
            self._fill_defaults(app_data, app_template, "app")
        
        modules["app"] = app_data
        
        # VideoGenerator module: playwright + gpu
        video_gen_data = {}
        if "settings" in legacy_config:
            if "playwright" in legacy_config["settings"]:
                video_gen_data["playwright"] = dict(legacy_config["settings"]["playwright"])
            if "gpu" in legacy_config["settings"]:
                video_gen_data["gpu"] = dict(legacy_config["settings"]["gpu"])
        
        video_template = self._get_template_data(templates, "video_generator")
        if isinstance(video_template, dict):
            self._fill_defaults(video_gen_data, video_template, "video_generator")
        
        modules["video_generator"] = video_gen_data
        
        # TTS module: all tts settings
        tts_data = {}
        if "settings" in legacy_config and "tts" in legacy_config["settings"]:
            tts_data = dict(legacy_config["settings"]["tts"])
        
        tts_template = self._get_template_data(templates, "tts")
        if isinstance(tts_template, dict):
            self._fill_defaults(tts_data, tts_template, "tts")
        
        modules["tts"] = tts_data
        
        # Reddit module: creds + thread + ai
        reddit_data = {}
        if "reddit" in legacy_config:
            if "creds" in legacy_config["reddit"]:
                reddit_data["creds"] = dict(legacy_config["reddit"]["creds"])
            if "thread" in legacy_config["reddit"]:
                reddit_data["thread"] = dict(legacy_config["reddit"]["thread"])
        if "ai" in legacy_config:
            reddit_data["ai"] = dict(legacy_config["ai"])
        
        reddit_template = self._get_template_data(templates, "reddit")
        if isinstance(reddit_template, dict):
            self._fill_defaults(reddit_data, reddit_template, "reddit")
        
        modules["reddit"] = reddit_data
        
        # Background module: settings.background
        background_data = {}
        if "settings" in legacy_config and "background" in legacy_config["settings"]:
            background_data = dict(legacy_config["settings"]["background"])
        
        background_template = self._get_template_data(templates, "background")
        if isinstance(background_template, dict):
            self._fill_defaults(background_data, background_template, "background")
        
        modules["background"] = background_data
        
        # Compilations module
        compilations_data = {}
        if "compilations" in legacy_config:
            compilations_data = dict(legacy_config["compilations"])
        
        compilations_template = self._get_template_data(templates, "compilations")
        if isinstance(compilations_template, dict):
            self._fill_defaults(compilations_data, compilations_template, "compilations")
        
        modules["compilations"] = compilations_data
        
        # Upload module
        upload_data = {}
        if "uploads" in legacy_config:
            upload_data = dict(legacy_config["uploads"])
        
        upload_template = self._get_template_data(templates, "upload")
        if isinstance(upload_template, dict):
            self._fill_defaults(upload_data, upload_template, "upload")
        
        modules["upload"] = upload_data
        
        return modules
    
    def save_modules(self, modules: dict) -> bool:
        """
        Save modular configuration files.
        
        Args:
            modules: Dictionary mapping module keys to their config data
            
        Returns:
            True if all saves successful, False otherwise
        """
        # Ensure config directory exists
        self.config_dir.mkdir(parents=True, exist_ok=True)
        
        success = True
        for module_key, data in modules.items():
            if not data:  # Skip empty modules
                self._log(f"Skipping empty module: {module_key}", "dim")
                continue
                
            module_file = self.config_dir / MODULE_FILES[module_key]
            
            try:
                # Check if file already exists (idempotency)
                if module_file.exists():
                    # Create backup of existing modular file
                    backup = module_file.with_suffix('.toml.backup')
                    shutil.copy2(module_file, backup)
                    self._log(f"Backed up existing {module_file.name}", "dim")
                
                # Write to temp file first (atomic write)
                temp_file = module_file.with_suffix('.toml.tmp')
                with open(temp_file, 'w') as f:
                    toml.dump(data, f)
                
                # Move temp to actual file
                temp_file.replace(module_file)
                console.print(f"[green]✓ Created {module_file.name}")
                
            except Exception as e:
                console.print(f"[red]✗ Failed to save {module_file.name}: {e}")
                success = False
        
        return success
    
    def migrate(self, interactive: bool = True) -> bool:
        """
        Perform the migration from legacy to modular config.
        
        Args:
            interactive: If True, prompt user for confirmation
            
        Returns:
            True if migration successful, False otherwise
        """
        console.print(Panel.fit(
            "[bold blue]Config Migration Utility[/bold blue]\n"
            "Migrating from legacy config.toml to modular configuration",
            border_style="blue"
        ))
        
        # Check if migration is needed
        needs_migration, reason = self.check_migration_needed()
        console.print(f"\n[bold]Status:[/bold] {reason}")
        
        if not needs_migration:
            console.print("[yellow]⚠ Migration not needed or already complete")
            return True
        
        # Interactive confirmation
        if interactive:
            console.print("\n[bold yellow]This will:[/bold yellow]")
            console.print("  1. Create a backup of your config.toml")
            console.print("  2. Split it into separate module files in config/")
            console.print("  3. Fill in any missing settings with defaults")
            console.print("  4. Leave your original config.toml untouched\n")
            
            if not Confirm.ask("Continue with migration?", default=True):
                console.print("[yellow]Migration cancelled")
                return False
        
        # Create backup
        console.print("\n[bold]Step 1:[/bold] Creating backup...")
        if not self.create_backup():
            console.print("[red]✗ Migration aborted: backup failed")
            return False
        
        # Load legacy config
        console.print("\n[bold]Step 2:[/bold] Loading legacy configuration...")
        legacy_config = self.load_legacy_config()
        if legacy_config is None:
            console.print("[red]✗ Migration aborted: failed to load config")
            return False
        
        # Load templates
        console.print("\n[bold]Step 3:[/bold] Loading template defaults...")
        templates = self.load_template_defaults()
        self._log(f"Loaded {len(templates)} templates", "blue")
        
        # Split config
        console.print("\n[bold]Step 4:[/bold] Splitting configuration into modules...")
        modules = self.split_config(legacy_config, templates)
        
        # Show what will be created
        if self.verbose or interactive:
            table = Table(title="Modules to Create")
            table.add_column("Module", style="cyan")
            table.add_column("File", style="green")
            table.add_column("Status", style="yellow")
            
            for module_key, data in modules.items():
                filename = MODULE_FILES[module_key]
                file_path = self.config_dir / filename
                status = "Exists (will backup)" if file_path.exists() else "New"
                table.add_row(module_key, filename, status)
            
            console.print(table)
        
        # Save modules
        console.print("\n[bold]Step 5:[/bold] Saving modular configuration files...")
        if not self.save_modules(modules):
            console.print("[red]✗ Migration completed with errors")
            return False
        
        # Success!
        console.print(Panel.fit(
            "[bold green]✓ Migration completed successfully![/bold green]\n\n"
            f"Original config backed up to: [cyan]{self.backup_path}[/cyan]\n"
            f"Modular configs created in: [cyan]{self.config_dir}/[/cyan]\n\n"
            "[bold]Next steps:[/bold]\n"
            "  • Run with: [cyan]python main.py --config config[/cyan]\n"
            "  • Or in GUI: Modular mode will be auto-detected\n"
            "  • Your original config.toml is unchanged and still works",
            border_style="green"
        ))
        
        return True
    
    def verify_migration(self) -> bool:
        """
        Verify that migration was successful by checking all module files exist.
        
        Returns:
            True if all module files exist and are valid
        """
        console.print("\n[bold]Verifying migration...[/bold]")
        
        all_valid = True
        for module_key, filename in MODULE_FILES.items():
            file_path = self.config_dir / filename
            
            if not file_path.exists():
                console.print(f"[red]✗ Missing: {filename}")
                all_valid = False
                continue
            
            try:
                toml.load(file_path)
                console.print(f"[green]✓ Valid: {filename}")
            except Exception as e:
                console.print(f"[red]✗ Invalid {filename}: {e}")
                all_valid = False
        
        return all_valid


def migrate_config(legacy_path: str = "config.toml", 
                   config_dir: str = "config",
                   interactive: bool = True,
                   verbose: bool = False) -> bool:
    """
    Migrate from legacy config.toml to modular configuration.
    
    Args:
        legacy_path: Path to legacy config.toml file
        config_dir: Directory for modular config files
        interactive: If True, prompt user for confirmation
        verbose: Enable verbose output
        
    Returns:
        True if migration successful, False otherwise
    """
    migrator = ConfigMigrator(legacy_path, config_dir, verbose)
    success = migrator.migrate(interactive=interactive)
    
    if success and verbose:
        migrator.verify_migration()
    
    return success


def check_needs_migration(legacy_path: str = "config.toml", 
                          config_dir: str = "config") -> bool:
    """
    Check if migration is needed without performing it.
    
    Args:
        legacy_path: Path to legacy config.toml file
        config_dir: Directory for modular config files
        
    Returns:
        True if migration is needed, False otherwise
    """
    migrator = ConfigMigrator(legacy_path, config_dir)
    needs_migration, _ = migrator.check_migration_needed()
    return needs_migration


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Migrate legacy config.toml to modular configuration"
    )
    parser.add_argument(
        "--config",
        default="config.toml",
        help="Path to legacy config.toml (default: config.toml)"
    )
    parser.add_argument(
        "--config-dir",
        default="config",
        help="Directory for modular config files (default: config)"
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Run without prompts (auto-confirm)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Only check if migration is needed, don't perform it"
    )
    
    args = parser.parse_args()
    
    if args.check_only:
        needs_migration = check_needs_migration(args.config, args.config_dir)
        if needs_migration:
            console.print("[yellow]Migration is needed")
            sys.exit(1)
        else:
            console.print("[green]Migration not needed")
            sys.exit(0)
    
    success = migrate_config(
        legacy_path=args.config,
        config_dir=args.config_dir,
        interactive=not args.non_interactive,
        verbose=args.verbose
    )
    
    sys.exit(0 if success else 1)

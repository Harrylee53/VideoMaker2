# Modular Configuration System

This directory contains the modular configuration system for the Reddit Video Maker Bot.

## Overview

The modular configuration system splits the monolithic `config.toml` file into separate, logical modules for better organization and maintainability. This system maintains **full backward compatibility** with the existing `config.toml` file.

All tools (CLI, GUI, migration scripts) auto-detect whether to use legacy or modular mode based on the path passed to `--config` or the presence of module files on disk.

## Module Structure

Configuration is split into the following modules:

### 1. **App.toml**
General application settings and directory paths.
- **Settings**: allow_nsfw, theme, times_to_run, opacity, storymode, resolution, zoom, channel_name
- **Paths**: uploaded_dir

### 2. **VideoGeneratorConfig.toml**
Playwright browser and GPU encoding settings.
- **Playwright**: browser reuse, launch timeout
- **GPU**: encoder selection (cpu, nvidia, amd, intel)

### 3. **TTSConfig.toml**
All text-to-speech settings and engine-specific configurations.
- Voice selection and engine settings
- Parallel synthesis options
- Engine-specific configs (ElevenLabs, AWS Polly, TikTok, Piper, etc.)

### 4. **RedditConfig.toml**
Reddit API credentials, thread selection, and AI filtering.
- **Credentials**: client_id, client_secret, username, password, 2FA
- **Thread settings**: subreddit, post selection, comment filtering
- **AI similarity filtering**: enable/disable, keyword matching

### 5. **BackgroundConfig.toml**
Background video and audio settings.
- Video/audio selection
- Volume control
- Thumbnail generation

### 6. **CompilationsConfig.toml**
Video compilation settings.
- Source and output directories
- Video processing parameters
- Encoding settings

### 7. **UploadConfig.toml**
Upload platform configurations.
- TikTok upload settings
- Platform-specific options

## Usage

### Legacy Mode (Default)

By default, the system uses the existing `config.toml`:

```bash
python main.py
# or
python main.py --config config.toml
```

### Modular Mode

To use modular configuration:

1. **Option 1: Point to config directory**
   ```bash
   python main.py --config config
   ```

2. **Option 2: Remove/rename config.toml**
   ```bash
   mv config.toml config.toml.backup
   python main.py  # Will auto-detect modular files in config/
   ```

3. **Option 3: Use a custom path**
   ```bash
   python main.py --config /path/to/your/config
   ```

4. **Stay on legacy without prompts**
   ```bash
   python main.py --no-migration-prompt --config config.toml
   ```

## Daily Workflow

### CLI

- Auto-detect configuration:
  ```bash
  python main.py
  ```
- Run with a specific config directory or legacy file:
  ```bash
  python main.py --config config         # modular directory
  python main.py --config config.toml    # legacy file
  python main.py --config /custom/config # custom directory
  ```
- Trigger migration manually:
  ```bash
  python main.py --migrate-config
  ```
- Copy fresh templates:
  ```bash
  cp config/templates/*.toml config/
  ```

### GUI

- Launch the GUI (auto-detect mode):
  ```bash
  python GUInew_optimized.py
  ```
- Launch with a specific path:
  ```bash
  python GUInew_optimized.py --config config
  python GUInew_optimized.py --config config.toml
  ```
- Migration prompt appears automatically if a legacy file is detected.
- Each tab saves only the module it manages (for example, the **TTS Models** tab writes `TTSConfig.toml`).
- Backups (`.toml.backup`) are created on every save to protect your changes.
- Use **File → Open Config Folder** to inspect or edit module files directly.

## Migration

### Automatic Migration

The built-in migration utility handles converting legacy `config.toml` to modular files:

```bash
# Interactive CLI migration
python main.py --migrate-config

# Or use the migration module directly
python -m config.migrate

# Non-interactive (for automation)
python -m config.migrate --non-interactive

# Check if migration is needed
python -m config.migrate --check-only
```

See [MIGRATION.md](../MIGRATION.md) for detailed migration instructions and options.

### Programmatic Migration

```python
from config.migrate import migrate_config, check_needs_migration

# Check if migration is needed
if check_needs_migration("config.toml", "config"):
    # Perform migration
    success = migrate_config(
        legacy_path="config.toml",
        config_dir="config",
        interactive=False,
        verbose=True
    )
```

### Manual Migration

Copy the template files from `config/templates/` and fill in your settings:

```bash
cp config/templates/*.toml config/
# Edit each file with your settings
```

## API Reference

### ConfigManager

The `ConfigManager` class handles both legacy and modular configurations:

```python
from config.manager import ConfigManager

# Initialize (auto-detects mode)
manager = ConfigManager("config.toml")  # or "config" for modular

# Load configuration
config = manager.load()

# Access specific sections
tts_config = manager.get_section("settings.tts")
reddit_creds = manager.get_section("reddit.creds")

# Save configuration
manager.save(config)
```

#### Key Methods

- `load()` - Load configuration in appropriate mode
- `save(config)` - Save configuration to appropriate location(s)
- `get_module(key)` - Get individual module data
- `update_module(key, data)` - Update module in memory
- `save_module(key, data)` - Persist single module to disk
- `get_section(path)` - Get specific configuration section by dot path (e.g., "settings.tts")
- `restore_module_from_backup(module_key)` - Restore a module from backup
- `create_module_from_template(module_key)` - Create module from template

### Mode Detection

The system automatically detects which mode to use:

1. If config path is a directory → **Modular Mode**
2. If config path is an existing file → **Legacy Mode**
3. If modular files exist in `config/` directory → **Modular Mode**
4. Otherwise → **Legacy Mode** (default)

## Backward Compatibility

The modular system is designed with full backward compatibility:

- ✅ Existing `config.toml` continues to work without changes
- ✅ All existing code accessing `settings.config` works unchanged
- ✅ Legacy validation and defaults are preserved
- ✅ Atomic writes and backups maintained for both modes

## File Structure

```
config/
├── __init__.py              # Package initialization
├── manager.py               # ConfigManager implementation
├── validation.py            # Validation rules split by module
├── README.md               # This file
├── templates/              # Default templates for each module
│   ├── App.toml
│   ├── VideoGeneratorConfig.toml
│   ├── TTSConfig.toml
│   ├── RedditConfig.toml
│   ├── BackgroundConfig.toml
│   ├── CompilationsConfig.toml
│   └── UploadConfig.toml
├── App.toml                # Your app settings (created after migration)
├── VideoGeneratorConfig.toml
├── TTSConfig.toml
├── RedditConfig.toml
├── BackgroundConfig.toml
├── CompilationsConfig.toml
└── UploadConfig.toml
```

## Benefits

### Organization
- Clear separation of concerns
- Easier to find and modify specific settings
- Reduced file size per module

### Maintainability
- Independent validation per module
- Easier to add new configuration sections
- Better version control diffs

### Flexibility
- Can manage modules independently
- Easier to share partial configurations
- Supports future plugin architecture

## Backup Strategy

Each module file has its own backup:

- `App.toml.backup`
- `VideoGeneratorConfig.toml.backup`
- etc.

Backups are automatically created before each save, allowing independent recovery of individual modules.

## Validation

Validation rules are split by module in `config/validation.py`:

- `app_checks` - App module validation
- `background_checks` - Background module validation
- `tts_checks` - TTS module validation
- `video_generator_checks` - Video generator validation
- `reddit_checks` - Reddit module validation

The combined `all_checks` dictionary maintains backward compatibility with the legacy validation system.

## Future Enhancements

Potential future improvements:

- Per-module schema validation with JSON Schema
- Configuration migration tools between versions
- Configuration profiles (development, production, etc.)
- Hot-reload support for configuration changes
- Configuration validation API endpoint

## Troubleshooting

### Missing Module Files

If a module file is missing, the system will:
1. Log a warning
2. Use empty defaults for that module
3. Continue loading other modules

### Corrupted Module Files

To restore from backup:

```python
from config.manager import ConfigManager

manager = ConfigManager("config")
manager.restore_module_from_backup("tts")  # Restore TTSConfig.toml
```

### Switching Between Modes

To switch from modular to legacy:
```bash
# Merge all modules back to single file (manual)
# or just use legacy config
python main.py --config config.toml
```

To switch from legacy to modular:
```bash
# Run migration script or manually split config
python main.py --config config
```

## Contributing

When adding new configuration options:

1. Add to appropriate template file in `config/templates/`
2. Add validation rules to `config/validation.py`
3. Update module's checks dictionary
4. Update this README with new options
5. Test with both legacy and modular modes

## Support

For issues related to the modular configuration system:

1. Check this README
2. Verify file permissions in `config/` directory
3. Check backup files for recovery
4. Test with legacy mode to isolate issues
5. Submit GitHub issue with configuration mode details

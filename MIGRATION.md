# Configuration Migration Guide

This guide explains how to migrate from the legacy `config.toml` file to the new modular configuration system.

## Overview

The migration utility (`config/migrate.py`) provides a smooth transition path from the single `config.toml` file to the modular configuration system without losing any user data or settings.

## Features

- **Automatic Detection**: Detects when migration is needed
- **Safe Backup**: Creates a backup of your original `config.toml`
- **Comment Preservation**: Preserves comments when possible (requires tomlkit)
- **Default Filling**: Adds any missing settings from templates
- **Idempotent**: Safe to run multiple times without corruption
- **Verbose Mode**: Optional detailed output for debugging

## Migration Methods

### Method 1: GUI (Recommended)

When you start the GUI with a legacy `config.toml`:

1. Launch the GUI: `python GUInew_optimized.py`
2. A dialog will appear offering to migrate
3. Click "Yes" to start the migration
4. The GUI will reload with the new modular configuration

### Method 2: CLI Interactive

Run the main script with the migration flag:

```bash
python main.py --migrate-config
```

This will:
1. Show a welcome panel
2. Check if migration is needed
3. Ask for confirmation
4. Create backup
5. Split configuration into modules
6. Display summary of created files

### Method 3: CLI Non-Interactive

For automated scripts or CI/CD:

```bash
python -m config.migrate --non-interactive
```

Or with custom paths:

```bash
python -m config.migrate --config /path/to/config.toml --config-dir /path/to/config --non-interactive
```

### Method 4: Check Only

To check if migration is needed without performing it:

```bash
python -m config.migrate --check-only
```

This exits with code 0 if no migration needed, 1 if migration is needed.

## Command Line Options

```
python -m config.migrate [options]

Options:
  --config PATH           Path to legacy config.toml (default: config.toml)
  --config-dir PATH       Directory for modular files (default: config)
  --non-interactive       Run without prompts (auto-confirm)
  --verbose              Enable verbose output
  --check-only           Only check if migration needed, don't perform it
  -h, --help             Show help message
```

## What Gets Migrated

The migration utility splits your configuration into 7 module files:

| Module File | Contains | Source |
|------------|----------|--------|
| **App.toml** | General settings (theme, resolution, etc.) and paths | `[settings]` (specific keys) + `[paths]` |
| **VideoGeneratorConfig.toml** | Playwright and GPU settings | `[settings.playwright]` + `[settings.gpu]` |
| **TTSConfig.toml** | All TTS engines and voice settings | `[settings.tts]` |
| **RedditConfig.toml** | Reddit credentials, thread settings, AI filtering | `[reddit.*]` + `[ai]` |
| **BackgroundConfig.toml** | Background video/audio settings | `[settings.background]` |
| **CompilationsConfig.toml** | Video compilation settings | `[compilations]` |
| **UploadConfig.toml** | Upload platform configurations | `[uploads.*]` |

## Migration Process

1. **Backup Creation**
   - Original `config.toml` is copied to `config.toml.backup`
   - Existing modular files are backed up with `.toml.backup` extension

2. **Configuration Loading**
   - Legacy config is loaded (with comment preservation if tomlkit available)
   - Template defaults are loaded from `config/templates/`

3. **Configuration Splitting**
   - Config is split according to the module mapping above
   - Missing settings are filled from templates
   - All values are preserved

4. **Module Saving**
   - Each module is written to its own file in `config/`
   - Atomic writes with temp files ensure no corruption
   - Backup files created before overwriting

5. **Verification**
   - All module files are checked for validity
   - Original config.toml remains untouched

## Post-Migration

### Using Modular Configuration

After migration, the bot automatically detects and uses modular config:

```bash
# Will auto-detect modular files in config/
python main.py

# Or explicitly specify directory
python main.py --config config
```

### Rollback to Legacy

Your original `config.toml` is preserved. To use it again:

```bash
python main.py --config config.toml
```

Or simply delete the modular files:

```bash
rm config/*.toml
```

### Skipping Migration Prompt

If you want to use legacy config and skip the migration prompt:

```bash
python main.py --no-migration-prompt
```

## Idempotency

The migration is safe to run multiple times:

- If all modular files exist, migration reports completion
- Running twice won't duplicate or corrupt settings
- Existing modular files are backed up before overwriting
- Original `config.toml` is never modified (only backed up)

## Error Handling

### Migration Failures

If migration fails:

1. Original `config.toml` is untouched
2. Backup files remain intact
3. Error message shows specific failure
4. You can retry migration after fixing issues

### Corrupted Config

If your `config.toml` is corrupted:

```bash
# Restore from automatic backup
cp config.toml.backup config.toml

# Or start fresh from templates
rm config.toml
cp config/templates/*.toml config/
# Edit files with your settings
```

### Partial Migration

If some module files were created but migration failed:

1. Delete partial files: `rm config/*.toml`
2. Restore backup if needed: `cp config.toml.backup config.toml`
3. Fix the issue and retry migration

## Verbose Mode

For debugging or detailed output:

```bash
python -m config.migrate --verbose
```

This shows:
- Template loading details
- Each default value added
- File operation details
- Module content summaries

## Examples

### Example 1: Standard Migration

```bash
$ python main.py --migrate-config

╭──────────────────────────────────────────╮
│   Config Migration Utility               │
│   Migrating from legacy config.toml      │
│   to modular configuration               │
╰──────────────────────────────────────────╯

Status: Legacy config.toml found, no modular files exist

This will:
  1. Create a backup of your config.toml
  2. Split it into separate module files in config/
  3. Fill in any missing settings with defaults
  4. Leave your original config.toml untouched

Continue with migration? [Y/n]: y

Step 1: Creating backup...
✓ Created backup: config.toml.backup

Step 2: Loading legacy configuration...
✓ Loaded config with 8 top-level sections

Step 3: Loading template defaults...
✓ Loaded 7 templates

Step 4: Splitting configuration into modules...
✓ Split into 7 modules

Step 5: Saving modular configuration files...
✓ Created App.toml
✓ Created VideoGeneratorConfig.toml
✓ Created TTSConfig.toml
✓ Created RedditConfig.toml
✓ Created BackgroundConfig.toml
✓ Created CompilationsConfig.toml
✓ Created UploadConfig.toml

╭──────────────────────────────────────────╮
│ ✓ Migration completed successfully!     │
│                                          │
│ Original config backed up to:           │
│   config.toml.backup                    │
│ Modular configs created in:             │
│   config/                               │
│                                          │
│ Next steps:                             │
│   • Run with: python main.py --config config │
│   • Or in GUI: Modular mode will be auto-detected │
│   • Your original config.toml is unchanged and still works │
╰──────────────────────────────────────────╯
```

### Example 2: Check Migration Status

```bash
$ python -m config.migrate --check-only
Migration is needed
$ echo $?
1

# After migration:
$ python -m config.migrate --check-only
Migration not needed
$ echo $?
0
```

### Example 3: Automated Migration

```bash
#!/bin/bash
# For CI/CD or automation

if python -m config.migrate --check-only; then
    echo "Already using modular config"
else
    echo "Migrating to modular config..."
    python -m config.migrate --non-interactive
fi
```

## Best Practices

1. **Review Before Migration**: Check your `config.toml` is valid before migrating
2. **Backup Separately**: Consider making your own backup before migration
3. **Test After Migration**: Run a test video generation after migrating
4. **Keep Original**: Don't delete `config.toml` until you're confident
5. **Version Control**: Exclude `config/*.toml` from git, include templates only

## Troubleshooting

### Issue: "Config file not found"

Make sure you're in the project root directory where `config.toml` exists.

### Issue: "Module file already exists"

The migration backs up existing files. If you want a fresh migration:

```bash
rm config/*.toml config/*.toml.backup
python -m config.migrate
```

### Issue: "Failed to load config"

Your `config.toml` may be corrupted. Try:

```bash
# Validate TOML syntax
python -c "import toml; toml.load('config.toml')"

# If valid, retry migration
python main.py --migrate-config
```

### Issue: Comment preservation not working

Install `tomlkit` for comment preservation:

```bash
pip install tomlkit
```

## Support

For issues or questions:

1. Check this documentation
2. Review error messages for specific guidance
3. Use `--verbose` flag for detailed output
4. Check GitHub Issues for similar problems
5. Submit a new issue with migration logs

## Advanced Usage

### Custom Paths

```bash
# Migrate a config from another location
python -m config.migrate \
  --config /path/to/my-config.toml \
  --config-dir /path/to/output-dir \
  --verbose
```

### Programmatic Usage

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
    
    if success:
        print("Migration completed!")
    else:
        print("Migration failed!")
```

### Batch Migration

```python
from pathlib import Path
from config.migrate import ConfigMigrator

configs = [
    ("config1.toml", "config1"),
    ("config2.toml", "config2"),
]

for legacy, modular in configs:
    migrator = ConfigMigrator(legacy, modular, verbose=True)
    if migrator.migrate(interactive=False):
        print(f"✓ Migrated {legacy}")
    else:
        print(f"✗ Failed to migrate {legacy}")
```

## See Also

- [MODULAR_CONFIG.md](MODULAR_CONFIG.md) - Full modular config documentation
- [config/README.md](config/README.md) - Technical config system details
- [config/templates/](config/templates/) - Default configuration templates

# Configuration Migration Guide

This guide explains how to migrate from the legacy `config.toml` file to the modular configuration system introduced in the Reddit Video Maker Bot. The tooling keeps your data safe, preserves backups, and works with both the command-line interface (CLI) and the GUI.

## Overview

- **Legacy mode** – All settings live in a single `config.toml` file. This mode remains supported.
- **Modular mode** – Settings are split into dedicated TOML files stored in the `config/` directory.
- **Auto detection** – The application selects the right mode based on the path you pass to `--config` or which files are present on disk.
- **Safe migration** – The migrator never destroys your old configuration and creates backups before writing anything new.

## When Migration Is Triggered

- Running `python main.py` with only a legacy `config.toml` present prompts you to migrate (unless you pass `--no-migration-prompt`).
- Starting `python main.py --migrate-config` launches the guided migration utility immediately.
- Launching `python GUInew_optimized.py` with a legacy file displays a migration dialog.
- Running `python -m config.migrate` lets you migrate from scripts or CI pipelines.

If modular files already exist in the target directory, the migrator reports that migration is not needed.

## Migration Pathways

### 1. Guided CLI Migration (Recommended)

```bash
python main.py --migrate-config
```

The CLI wizard walks you through:

1. Detecting whether migration is required.
2. Confirming that you want to proceed.
3. Creating `config.toml.backup` in the project root.
4. Splitting your settings into module files inside `config/`.
5. Writing module-level backups (for example `config/App.toml.backup`) before overwriting existing files.
6. Printing a summary of the created or updated files.

The wizard is safe to run multiple times. If the files already exist, it simply verifies them and exits.

### 2. GUI Migration

1. Start the GUI: `python GUInew_optimized.py`
2. The migration dialog appears when a legacy file is detected.
3. Click **Yes** to migrate.
4. The GUI restarts in modular mode. Each tab now edits and saves only the module it owns (see [Post-Migration Workflow](#post-migration-workflow)).

You can re-open the dialog later via **Settings → Configuration → Migrate**.

### 3. Standalone Migrator (Automation / Advanced)

Run the module directly to integrate migration with scripts or CI:

```bash
python -m config.migrate --config /path/to/config.toml \
                          --config-dir /path/to/config \
                          --non-interactive
```

Flags:

- `--config PATH` – Specify the legacy file (default: `config.toml`).
- `--config-dir PATH` – Target directory for modular files (default: `config`).
- `--non-interactive` – Skip confirmation prompts (assumes yes).
- `--verbose` – Print detailed logging, including template fills.
- `--check-only` – Exit with status code `1` if migration is needed, `0` otherwise.

### 4. Detecting Without Migrating

```bash
python -m config.migrate --check-only
```

Use this in scripts to determine whether migration should be triggered. The command will print "Migration is needed" and exit with `1` if legacy-only configuration is detected.

## Module File Layout

Migration splits the legacy configuration into the following files:

| Module | File | Contains |
| --- | --- | --- |
| App | `config/App.toml` | General application behaviour, UI/theme, and `paths` |
| Video Generator | `config/VideoGeneratorConfig.toml` | Playwright and GPU encoding settings |
| TTS | `config/TTSConfig.toml` | Engine selection, voices, API keys, synthesis tuning |
| Reddit | `config/RedditConfig.toml` | API credentials, subreddit/thread selection, AI filtering |
| Background | `config/BackgroundConfig.toml` | Background video/audio assets and volumes |
| Compilations | `config/CompilationsConfig.toml` | Compilation builder directories, encoding, transitions |
| Upload | `config/UploadConfig.toml` | Upload platform settings (TikTok, etc.) |

Default templates live in `config/templates/`. Copy them to `config/` for a clean starting point.

## Migration Process Under the Hood

1. **Backup Creation**
   - Copies `config.toml` to `config.toml.backup`.
   - Creates `<Module>.toml.backup` before overwriting any existing modular file.

2. **Configuration Loading**
   - Uses `tomlkit` (when installed) to preserve comments.
   - Falls back to standard parsing if `tomlkit` is unavailable.

3. **Template Loading**
   - Reads module templates from `config/templates/`.
   - Fills in missing keys with defaults to keep the files complete.

4. **Splitting & Saving**
   - Maps legacy sections to their module counterparts.
   - Writes using atomic file operations (`.tmp` files) to avoid corruption.

5. **Verification**
   - Ensures each module can be read back successfully.
   - Leaves the original `config.toml` in place so you can continue using it if desired.

## Working with Custom Directories

You can keep configurations outside the project root:

```bash
# Migrate a config in-place somewhere else
python -m config.migrate --config /srv/bot/config.toml \
                          --config-dir /srv/bot/config

# Run the bot against the migrated directory
python main.py --config /srv/bot/config

# Launch GUI with the same directory
python GUInew_optimized.py --config /srv/bot/config
```

The migrator creates the target directory if it does not exist.

## Post-Migration Workflow

### Running the Bot

- **Auto-detect modular config** – `python main.py`
- **Explicit modular directory** – `python main.py --config config`
- **Explicit legacy file** – `python main.py --config config.toml`
- **Stay on legacy without prompts** – `python main.py --no-migration-prompt --config config.toml`

### Editing Modules Manually

1. Copy defaults if you need them: `cp config/templates/*.toml config/`
2. Edit the file you care about (for example, `config/TTSConfig.toml`).
3. Run the bot or GUI pointing at the modular directory.

### GUI Behaviour

- Each GUI tab owns one or more module files (for example, the **TTS Models** tab saves `config/TTSConfig.toml`).
- Pressing **Save** writes only the relevant module file and creates a matching `.toml.backup`.
- Tabs reflect disk changes instantly; edits made in the GUI appear in the files used by CLI workflows.
- Use **File → Open Config Folder** to jump straight to the active directory.

### Backups and Rollback

- **Legacy backup** – `config.toml.backup` stays beside the original file.
- **Module backups** – `config/<Module>.toml.backup` exist for every save.
- **Rollback options**:
  - Run with the legacy file: `python main.py --config config.toml`
  - Restore a module: `cp config/App.toml.backup config/App.toml`
  - Remove modular files to fall back to legacy mode.

## Idempotency & Safety

- Running migration multiple times is safe. Existing files are backed up and re-saved.
- If all modules are already present, the migrator reports success without changing your data.
- Atomic writes prevent partially written files if a crash occurs during migration.

## Troubleshooting

| Problem | Resolution |
| --- | --- |
| Migration reports "Config file not found" | Ensure you run the command from the project root or pass `--config /path/to/config.toml`. |
| Module file already exists | The migrator backs up and overwrites existing files. Delete the file if you want a fresh template copy. |
| Failed to load config | Validate the legacy file: `python -c "import toml; toml.load('config.toml')"`. Fix errors and re-run migration. |
| Comments disappeared | Install `tomlkit` (`pip install tomlkit`) before migrating to preserve comments. |
| Partial migration | Delete generated `config/*.toml` files and restore from backups, then rerun migration. |

## Examples

### Standard Interactive Migration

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
  3. Fill in missing settings with defaults
  4. Leave your original config.toml untouched

Continue with migration? [Y/n]: y
```

### Check-Only Workflow

```bash
$ python -m config.migrate --check-only
Migration is needed
$ echo $?
1

# After migrating
$ python -m config.migrate --check-only
Migration not needed
$ echo $?
0
```

### Automated Non-Interactive Migration

```bash
#!/bin/bash

set -e
CONFIG_DIR="/srv/bot/config"
LEGACY_FILE="/srv/bot/config.toml"

if python -m config.migrate --config "$LEGACY_FILE" --config-dir "$CONFIG_DIR" --check-only; then
  echo "Already modular"
else
  echo "Migrating..."
  python -m config.migrate --config "$LEGACY_FILE" --config-dir "$CONFIG_DIR" --non-interactive
fi
```

## Support

1. Review this guide and [MODULAR_CONFIG.md](MODULAR_CONFIG.md).
2. Check `config/README.md` for developer-focused details.
3. Inspect the migration logs by re-running with `--verbose`.
4. Open an issue with the log output if you need help.

# Reddit Video Maker Bot

The Reddit Video Maker Bot turns Reddit threads into narrated, vertical video clips. The project now ships with a **modular configuration system** that keeps long-term workflows tidy while remaining fully backward compatible with the legacy `config.toml` file.

## Configuration at a Glance

- **Legacy mode** – continue using a single `config.toml` file exactly as before.
- **Modular mode** – work with smaller, focused TOML files stored in the `config/` directory.
- **Automatic detection** – the bot and GUI auto-detect which mode to use based on what you pass to `--config` or which files are present on disk.

### Modular file layout

| Module | File name | Location | Contains |
| --- | --- | --- | --- |
| App | `App.toml` | `config/` | General app behaviour, paths, UI options |
| Video Generator | `VideoGeneratorConfig.toml` | `config/` | Playwright/browser and GPU encoding options |
| TTS | `TTSConfig.toml` | `config/` | Voice settings, engine credentials, synthesis tuning |
| Reddit | `RedditConfig.toml` | `config/` | Reddit API credentials, subreddit/thread selection, AI filters |
| Background | `BackgroundConfig.toml` | `config/` | Background video/audio sources and volumes |
| Compilations | `CompilationsConfig.toml` | `config/` | Compilation builder paths, encoding, transitions |
| Upload | `UploadConfig.toml` | `config/` | TikTok (and other platform) upload preferences |

Default templates for every module live in `config/templates/`. Copy them into `config/` to start from a clean slate.

## Migrating from `config.toml`

The tooling detects when your project still uses a legacy configuration and will guide you through migration. You can also trigger migration manually at any time.

### Triggering migration automatically

- **CLI prompt** – running `python main.py` (or any CLI command without `--config config`) checks for `config.toml` and offers to migrate.
- **GUI prompt** – starting `python GUInew_optimized.py` with a legacy file opens a migration dialog.

### Guided CLI migration

```bash
python main.py --migrate-config
```

This launches the interactive migration utility, which:

1. Creates `config.toml.backup` beside your original file.
2. Splits your settings into the module files listed above (written to `config/`).
3. Produces module-level backups (e.g., `config/App.toml.backup`) before overwriting.
4. Reports exactly which files were created or updated.

### GUI migration

1. `python GUInew_optimized.py`
2. Accept the migration prompt (or open **Settings → Configuration → Migrate**).
3. The GUI restarts in modular mode with tabs pointing to the individual module files.

### Using the standalone migrator

You can run the migrator directly for automation, CI, or custom paths:

```bash
python -m config.migrate --config /path/to/config.toml \
                          --config-dir /path/to/config \
                          --non-interactive
```

Common flags:

- `--check-only` – exit code `1` if migration is needed, otherwise `0`.
- `--verbose` – show detailed file operations and template fills.
- `--non-interactive` – accept the migration without prompting (useful for scripts).

### Backups and rollback

- **Legacy backup** – `config.toml.backup` is created automatically the first time you migrate.
- **Module backups** – each module write creates `<Module>.toml.backup` in the same directory.
- **Reverting** – point the CLI or GUI back to the legacy file (`python main.py --config config.toml`) or replace modular files with the backups you prefer.

## Daily workflows

### Running from the CLI

- Auto-detect modular config:
  ```bash
  python main.py
  ```

- Explicitly point to a modular directory or legacy file:
  ```bash
  python main.py --config config              # modular directory
  python main.py --config /path/to/config.toml
  python main.py --config /custom/modular/dir
  ```

- Skip migration prompts while staying on legacy:
  ```bash
  python main.py --no-migration-prompt --config config.toml
  ```

### Editing configuration manually

1. Copy templates if you need a blank set:
   ```bash
   cp config/templates/*.toml config/
   ```
2. Edit the module you care about (for example, tweak voices in `config/TTSConfig.toml`).
3. Run the bot with `--config config` (or rely on auto-detection) so the modules are loaded.

### GUI workflow

- Each GUI tab is mapped to one or more modules. Pressing **Save** (or closing a tab with unsaved changes) writes only the relevant TOML file.
- Files live in the same `config/` directory used by the CLI, so changes made in the GUI are immediately visible to manual editors and vice versa.
- The title bar shows which configuration path is active; switch paths via **File → Open Config Folder**.

## Backward compatibility

- `config.toml` remains a first-class citizen—no migration is required to keep working.
- You can switch between modes at any time by providing a different `--config` destination.
- Both modes retain the existing backup strategy to keep your settings safe.

## Additional documentation

- [MIGRATION.md](MIGRATION.md) – Deep dive into migration options and troubleshooting.
- [MODULAR_CONFIG.md](MODULAR_CONFIG.md) – Detailed module reference and advanced workflows.
- [config/README.md](config/README.md) – Developer-focused notes about the configuration package.
- [config/templates/](config/templates/) – Default templates ready to copy and edit.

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
| Upload | `UploadConfig.toml` | `config/` | Multi-platform upload preferences (YouTube, TikTok, Instagram, Facebook) |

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

## Multi-Platform Uploads

The bot supports automatic uploads to YouTube, TikTok, Instagram, and Facebook after video generation. Each platform has its own configuration section in `config/UploadConfig.toml`.

### Quick Setup with Automated Credentials

**NEW:** The bot now includes **automated credential retrieval** that handles authentication through a browser-driven flow—no more manual copy-paste of API keys!

1. **Install Playwright** (required for automation):
   ```bash
   pip install playwright
   playwright install chromium
   ```

2. **Launch the GUI and navigate to the Uploads tab**:
   ```bash
   python GUInew_optimized.py
   ```

3. **Click "Connect / OAuth…"** for your desired platform and follow the on-screen instructions

4. **Enable platforms** - Check the box for platforms you want to use

5. **Start generating and uploading** - Use `python main.py --enable-uploads`

### Platform-Specific Setup

#### YouTube
- **Automated OAuth2 flow** - Log in with Google, grant permissions, done!
- Credentials: Google Cloud OAuth2 client ID and secret
- Refresh token automatically saved to `secrets/youtube_refresh_token.txt`
- Manual fallback available if automation fails

#### TikTok  
- **Automated login with cookie capture** - Log in once, credentials saved
- Supports SMS/email verification and 2FA
- Session cookies saved to `secrets/tiktok_session.txt`
- Manual cookie extraction available as fallback

#### Instagram
- **Leverages Facebook credentials** - No separate login needed
- Requires Facebook page connected to Instagram Business Account
- Auth token saved to `secrets/instagram_auth_token.txt`
- Must complete Facebook automation first

#### Facebook
- **Automated app credential retrieval** - Guided flow through Facebook Developer portal
- App secret and page access token automatically extracted
- Supports 2FA and multiple pages
- Tokens saved to `secrets/` directory

### Upload Workflow

```bash
# Generate video and upload to all enabled platforms
python main.py --enable-uploads

# Upload to specific platforms only
python main.py --enable-uploads --target-platforms youtube,tiktok

# Run upload workers separately (headless mode)
python main.py --upload-only --upload-wait --upload-workers 2
```

### Documentation

- **[Credential Automation Guide](docs/CREDENTIAL_AUTOMATION.md)** - Complete guide to automated credential setup (GUI + CLI)
- [UPLOAD_WORKFLOW_INTEGRATION.md](UPLOAD_WORKFLOW_INTEGRATION.md) - Upload pipeline and workflow details
- [YouTube OAuth Implementation](YOUTUBE_OAUTH_IMPLEMENTATION.md) - Technical details for YouTube
- [TikTok Credential Flow](docs/TIKTOK_CREDENTIAL_FLOW.md) - Technical details for TikTok
- [Instagram Credential Flow](INSTAGRAM_CREDENTIAL_FLOW_IMPLEMENTATION.md) - Technical details for Instagram

## Dependencies

Upload functionality requires additional packages (already included in requirements.txt):

```txt
# Upload API clients
google-api-python-client==2.108.0      # YouTube Data API v3
google-auth-oauthlib==1.2.0             # YouTube OAuth flow
google-auth-httplib2==0.2.0             # YouTube auth handling
```

For complete dependency list and installation instructions, see [uploads/README.md](uploads/README.md#dependencies).

## Background Asset Management

### Universal Background Downloader

The project includes a **universal background downloader service** that can fetch video and image assets from arbitrary HTTPS URLs (not just YouTube):

- **Multi-format support**: MP4, WebM, MOV, GIF videos; JPG, PNG images
- **Robust validation**: URL accessibility, content-type checking, file size limits (1KB - 500MB)
- **Safe downloads**: Temporary files, atomic operations, cleanup on failure
- **YouTube integration**: Seamless handling of both direct URLs and YouTube links
- **Error handling**: Custom exceptions with clear error messages for GUI integration

### Usage Examples

```python
# Direct download from arbitrary HTTPS URL
from video_creation.background import download_background_asset_from_url

try:
    file_path = download_background_asset_from_url(
        "https://example.com/video.mp4",
        force_overwrite=False
    )
    print(f"Background ready: {file_path}")
except BackgroundDownloadError as e:
    print(f"Download failed: {e}")
```

### Integration

- **CLI**: Status logging via `utils.console` for actionable feedback
- **GUI**: Rich error messages for user-friendly messageboxes
- **Video Pipeline**: Drop-in replacement for existing background download logic
- **Testing**: Comprehensive test suite covering success, error, and cleanup paths

For complete documentation, see [docs/BACKGROUND_LIBRARY.md](docs/BACKGROUND_LIBRARY.md).

## Backward compatibility

- `config.toml` remains a first-class citizen—no migration is required to keep working.
- You can switch between modes at any time by providing a different `--config` destination.
- Both modes retain the existing backup strategy to keep your settings safe.
- Existing background download logic remains unchanged; new service provides additional capability.

## Additional documentation

- [MIGRATION.md](MIGRATION.md) – Deep dive into migration options and troubleshooting.
- [MODULAR_CONFIG.md](MODULAR_CONFIG.md) – Detailed module reference and advanced workflows.
- [docs/UPLOAD_TUTORIAL.md](docs/UPLOAD_TUTORIAL.md) – Comprehensive guide to uploads: TikTok & Instagram vs YouTube & Facebook.
- [docs/CREDENTIAL_AUTOMATION.md](docs/CREDENTIAL_AUTOMATION.md) – Step-by-step credential automation guide.
- [config/README.md](config/README.md) – Developer-focused notes about the configuration package.
- [config/templates/](config/templates/) – Default templates ready to copy and edit.

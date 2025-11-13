# Modular Configuration System

## Overview

The Reddit Video Maker Bot now supports a modular configuration system that splits the monolithic `config.toml` into separate, logical module files. This improves organization, maintainability, and makes it easier to manage complex configurations.

**Important:** The system maintains **100% backward compatibility**. Your existing `config.toml` continues to work without any changes required.

## Why Modular Configuration?

### Benefits

- **Better Organization**: Related settings are grouped together in dedicated files
- **Easier Management**: Smaller, focused files are easier to understand and modify
- **Clear Separation**: Different aspects of configuration (Reddit, TTS, Background, etc.) are cleanly separated
- **Version Control Friendly**: Smaller files produce cleaner diffs and make collaboration easier
- **Independent Updates**: Update specific modules without touching unrelated settings
- **Future-Ready**: Supports plugin architecture and advanced configuration management

## Module Structure

The configuration is split into 7 modules:

| Module | File | Contains |
|--------|------|----------|
| **App** | `App.toml` | General settings (theme, resolution, etc.) and paths |
| **Video Generator** | `VideoGeneratorConfig.toml` | Playwright and GPU settings |
| **TTS** | `TTSConfig.toml` | All TTS engines and voice settings |
| **Reddit** | `RedditConfig.toml` | Reddit API credentials and thread settings |
| **Background** | `BackgroundConfig.toml` | Background video/audio settings |
| **Compilations** | `CompilationsConfig.toml` | Video compilation settings |
| **Upload** | `UploadConfig.toml` | Upload platform configurations |

## Quick Start

### Using Legacy Configuration (Default)

Nothing changes! Continue using your `config.toml`:

```bash
python main.py
# or explicitly
python main.py --config config.toml
```

### Using Modular Configuration

**Option 1: Point to config directory**

```bash
python main.py --config config
```

**Option 2: Remove or rename config.toml**

```bash
# Backup your existing config
mv config.toml config.toml.backup

# The system will auto-detect modular files
python main.py
```

## Migration Guide

### Automatic Migration

#### Option 1: Built-in CLI Flag

Run the bot with the `--migrate-config` flag to launch the guided migration utility:

```bash
python main.py --migrate-config
```

This creates a backup of `config.toml`, splits it into per-module TOML files under `config/`,
and fills any missing settings from the bundled templates.

#### Option 2: Migration Script Example

If you prefer a standalone script, use the following example:

```python
#!/usr/bin/env python3
"""Migrate legacy config.toml to modular format"""

import sys
import shutil
from pathlib import Path
import toml
from config.manager import ConfigManager

def migrate_config():
    config_file = Path("config.toml")
    config_dir = Path("config")
    
    if not config_file.exists():
        print("Error: config.toml not found")
        return False
    
    # Create config directory
    config_dir.mkdir(exist_ok=True)
    
    # Load existing config
    config = toml.load(config_file)
    
    # Create manager in modular mode
    manager = ConfigManager(str(config_file))
    manager.is_modular = True
    manager.config_dir = config_dir
    manager.unified_config = config
    
    # Save as modular files
    if manager.save(config):
        print("✓ Configuration migrated successfully!")
        
        # Backup original
        backup = config_file.with_suffix('.toml.backup')
        shutil.copy2(config_file, backup)
        print(f"✓ Original backed up to: {backup}")
        
        return True
    else:
        print("✗ Migration failed")
        return False

if __name__ == "__main__":
    sys.exit(0 if migrate_config() else 1)
```

Save this as `migrate_config.py` and run:

```bash
python migrate_config.py
```

### Manual Migration

1. **Copy templates**:
   ```bash
   cp config/templates/*.toml config/
   ```

2. **Fill in your settings**: Edit each file in `config/` with your values

3. **Test the configuration**:
   ```bash
   python main.py --config config
   ```

## Module Details

### App.toml

General application settings:

```toml
[settings]
allow_nsfw = false
theme = "dark"  # Options: dark, light, transparent
times_to_run = 1
opacity = 0.9
storymode = false
storymodemethod = 1
storymode_max_length = 1000
resolution_w = 1080
resolution_h = 1920
zoom = 1.0
channel_name = "Reddit Tales"

[paths]
uploaded_dir = "uploaded"
```

### VideoGeneratorConfig.toml

Browser and GPU settings:

```toml
[playwright]
reuse_browser = false
launch_timeout = 30000

[gpu]
encoder = "cpu"  # Options: cpu, nvidia, amd, intel
```

### TTSConfig.toml

All TTS engines and settings:

```toml
voice_choice = "googletranslate"
random_voice = false

# Engine-specific settings
elevenlabs_voice_name = "Adam"
elevenlabs_api_key = ""
aws_polly_voice = "Joey"
tiktok_voice = "en_us_ghostface"
tiktok_sessionid = ""

# Advanced settings
parallel_synthesis = false
max_workers = 4
retry_attempts = 3
no_emojis = false
silence_duration = 0.5
```

### RedditConfig.toml

Reddit API and thread selection:

```toml
[creds]
client_id = ""
client_secret = ""
username = ""
password = ""
2fa = false

[thread]
random = false
subreddit = "AskReddit"
post_id = ""
max_comment_length = 500
min_comment_length = 1
post_lang = ""
min_comments = 20

[ai]
ai_similarity_enabled = false
ai_similarity_keywords = ""
```

### BackgroundConfig.toml

Background video/audio:

```toml
background_video = "minecraft"
background_audio = "lofi"
background_audio_volume = 0.15
enable_extra_audio = false
background_thumbnail = false
background_thumbnail_font_family = "arial"
background_thumbnail_font_size = 96
background_thumbnail_font_color = "255,255,255"
```

### CompilationsConfig.toml

Video compilation settings:

```toml
enabled = true
source_dir = "results"
output_dir = "compilations"
temp_dir = "compilations/temp"
selection_mode = "manual"
max_clips = 0
target_width = 1080
target_height = 1920
# ... and many more encoding options
```

### UploadConfig.toml

Multi-platform upload configuration for YouTube, TikTok, Instagram, and Facebook:

```toml
[youtube]
enabled = false
api_key_path = "secrets/youtube_api_key.txt"
client_id = ""
client_secret = ""
refresh_token_path = "secrets/youtube_refresh_token.txt"
output_profile = "youtube_1080p"
visibility = "private"  # Options: private, unlisted, public
schedule_offset_minutes = 0
retry_limit = 3
playlist_id = ""
tags = ["reddit", "stories"]
category = "Entertainment"

[tiktok]
enabled = false
session_id_path = "secrets/tiktok_session.txt"
username = ""
password = ""
profile_dir = "profiles/tiktok"
output_profile = "tiktok_1080x1920"
visibility = "public"  # Options: public, friends, private
schedule_offset_minutes = 0
retry_limit = 3
max_hashtags = 8
default_hashtags = ["reddit", "redditstories", "fyp"]
auto_captions = true
duet_enabled = false
stitch_enabled = false

[instagram]
enabled = false
username = ""
password = ""
auth_token_path = "secrets/instagram_auth_token.txt"
output_profile = "instagram_1080x1350"
visibility = "public"  # Options: public, private
schedule_offset_minutes = 0
retry_limit = 3
caption_hashtags = ["reddit", "stories", "redditstories"]
use_stories = false
carousel_enabled = false
enable_comments = true
enable_likes = true

[facebook]
enabled = false
app_id = ""
app_secret = ""
access_token_path = "secrets/facebook_access_token.txt"
page_id = ""
output_profile = "facebook_1080x1920"
visibility = "EVERYONE"  # Options: EVERYONE, FRIENDS, SELF, CUSTOM
schedule_offset_minutes = 0
retry_limit = 3
post_type = "video"  # Options: video, stories, reels
enable_comments = true
enable_shares = true
allow_unknown_users = true
```

#### Platform-Specific Setup and OAuth Prerequisites

**YouTube Setup**
1. **Create Google Cloud Project**: Go to [Google Cloud Console](https://console.cloud.google.com/)
2. **Enable YouTube Data API v3**: In API Library, search and enable "YouTube Data API v3"
3. **Create OAuth 2.0 Credentials**:
   - Go to "Credentials" → "Create Credentials" → "OAuth client ID"
   - Select "Web application" type
   - Add authorized redirect URI: `http://localhost:8080/callback`
4. **Get API Key**: Create an API key for the YouTube Data API
5. **Store credentials**:
   ```bash
   echo "your_api_key" > secrets/youtube_api_key.txt
   echo "your_client_id" > config/youtube_client_id.txt  # optional, can be in config
   echo "your_client_secret" > config/youtube_client_secret.txt  # optional
   ```

**TikTok Setup**
1. **Create TikTok Developer Account**: Go to [TikTok Developer Portal](https://developers.tiktok.com/)
2. **Create App**: Register a new app and get your app credentials
3. **Session Authentication**: Use browser session extraction or official API
4. **Store session**:
   ```bash
   echo "your_session_id" > secrets/tiktok_session.txt
   ```

**Instagram Setup**
1. **Create Facebook Developer Account**: Go to [Facebook Developers](https://developers.facebook.com/)
2. **Create Instagram Basic Display App**: 
   - Add "Instagram Basic Display" product
   - Configure OAuth redirect URI
3. **Get Long-Lived Access Token**: Convert short-lived token to long-lived (60 days)
4. **Store token**:
   ```bash
   echo "your_long_lived_token" > secrets/instagram_auth_token.txt
   ```

**Facebook Setup**
1. **Create Facebook App**: In Facebook Developers console
2. **Add Pages Product**: Enable "Pages" product for your app
3. **Get Page Access Token**: Generate a page-specific access token
4. **Store credentials**:
   ```bash
   echo "your_access_token" > secrets/facebook_access_token.txt
   ```

#### Platform-Specific Rendering Behavior

Each platform has optimal video specifications:

**YouTube**
- **Output Profile**: `youtube_1080p` (1920x1080, horizontal)
- **Duration**: No strict limit, but 8-12 minutes optimal for algorithm
- **Aspect Ratio**: 16:9 standard, but supports vertical (9:16) for Shorts
- **File Format**: MP4 with H.264 video, AAC audio
- **Auto-optimization**: YouTube processes and optimizes automatically

**TikTok**
- **Output Profile**: `tiktok_1080x1920` (1080x1920, vertical)
- **Duration**: 15 seconds to 10 minutes
- **Aspect Ratio**: 9:16 vertical format required
- **File Format**: MP4, H.264 encoded
- **Special Features**: Auto-captions, hashtag optimization

**Instagram**
- **Output Profile**: `instagram_1080x1350` (1080x1350, vertical)
- **Duration**: 
  - Posts: Up to 60 seconds
  - Reels: Up to 90 seconds
  - Stories: Up to 15 seconds
- **Aspect Ratio**: 4:5 for posts, 9:16 for reels/stories
- **File Format**: MP4 with specific bitrate requirements

**Facebook**
- **Output Profile**: `facebook_1080x1920` (1080x1920, vertical)
- **Duration: Up to 240 minutes for regular posts
- **Aspect Ratio**: Flexible (16:9, 1:1, 9:16 supported)
- **File Format**: MP4, MOV, or other common formats
- **Auto-processing**: Facebook optimizes for different devices

## ConfigManager API

The `ConfigManager` class handles both modes automatically:

```python
from config.manager import ConfigManager

# Initialize (auto-detects mode)
manager = ConfigManager("config.toml")  # or "config"

# Check mode
print(f"Using {'modular' if manager.is_modular else 'legacy'} mode")

# Load configuration
config = manager.load()

# Access specific sections
tts_config = manager.get_section("settings.tts")
reddit_creds = manager.get_section("reddit.creds")

# Save configuration
manager.unified_config = config
manager.save(config)
```

### Key Methods

- **`load()`** - Load configuration (automatically detects mode)
- **`save(config)`** - Save to appropriate location(s)
- **`get_section(path)`** - Get specific section (e.g., "settings.tts")
- **`restore_module_from_backup(module_key)`** - Restore from backup
- **`create_module_from_template(module_key)`** - Create from template

## Mode Detection

The system automatically detects which mode to use:

1. **If config path is a directory** → Modular Mode
2. **If config path is an existing file** → Legacy Mode
3. **If modular files exist in `config/` directory** → Modular Mode
4. **Otherwise** → Legacy Mode (default)

## Backward Compatibility

The system is designed to be 100% backward compatible:

✅ Existing `config.toml` works without changes  
✅ All code accessing `settings.config` works unchanged  
✅ Legacy validation and defaults preserved  
✅ Atomic writes and backups maintained  
✅ No breaking changes to existing workflows  

## Backup Strategy

Both modes maintain backups:

### Legacy Mode
- `config.toml.backup` - Created before each save

### Modular Mode
- `App.toml.backup`
- `TTSConfig.toml.backup`
- `RedditConfig.toml.backup`
- etc. - Independent backups per module

## Secrets Handling

The upload configuration includes support for storing API credentials and tokens securely:

### Credential Storage Best Practices

**Never commit secrets to version control!** The `.gitignore` is configured to exclude sensitive files:

```gitignore
# Configuration files with credentials
config/*.toml
config/*.toml.backup
config/*.toml.tmp

# Secrets directory
secrets/
secrets/*
```

### Using Token Files

Instead of storing credentials directly in config files, use token file paths:

```toml
[youtube]
# Store your API key in a separate file
api_key_path = "secrets/youtube_api_key.txt"

[tiktok]
# Store session ID in a separate file
session_id_path = "secrets/tiktok_session.txt"

[instagram]
# Store auth token in a separate file
auth_token_path = "secrets/instagram_auth_token.txt"

[facebook]
# Store access token in a separate file
access_token_path = "secrets/facebook_access_token.txt"
```

### Setting Up Secrets Directory

1. Create a `secrets/` directory in your project root:
   ```bash
   mkdir -p secrets
   chmod 700 secrets
   ```

2. Add `secrets/` to `.gitignore` (already configured)

3. Store credentials in separate files:
   ```bash
   # Create files with proper permissions
   echo "your_youtube_api_key" > secrets/youtube_api_key.txt
   chmod 600 secrets/youtube_api_key.txt
   
   echo "your_tiktok_session" > secrets/tiktok_session.txt
   chmod 600 secrets/tiktok_session.txt
   ```

### Multi-Platform Credentials

Each platform can use its own credential storage method:

- **YouTube**: OAuth tokens in `secrets/youtube_refresh_token.txt` + API key file
- **TikTok**: Session ID in `secrets/tiktok_session.txt` or inline username/password
- **Instagram**: Auth token in `secrets/instagram_auth_token.txt` or inline credentials
- **Facebook**: Access token in `secrets/facebook_access_token.txt` + App ID/Secret

### Onboarding Guidance for Secrets Management

#### Step-by-Step Setup for New Users

**1. Create the Secrets Directory**
```bash
mkdir -p secrets
chmod 700 secrets  # Restrict access to owner only
```

**2. Initialize Platform-Specific Secret Files**
```bash
# YouTube
touch secrets/youtube_api_key.txt
touch secrets/youtube_refresh_token.txt
chmod 600 secrets/youtube_*.txt

# TikTok
touch secrets/tiktok_session.txt
chmod 600 secrets/tiktok_session.txt

# Instagram
touch secrets/instagram_auth_token.txt
chmod 600 secrets/instagram_auth_token.txt

# Facebook
touch secrets/facebook_access_token.txt
chmod 600 secrets/facebook_access_token.txt
```

**3. Add Credentials to Secret Files**
```bash
# Example: Add YouTube API key
echo "AIzaSyC...your_actual_api_key..." > secrets/youtube_api_key.txt

# Example: Add TikTok session ID
echo "sid_tt=your_actual_session_id..." > secrets/tiktok_session.txt
```

**4. Verify .gitignore Protection**
Ensure your `.gitignore` contains:
```
# Secrets directory (never commit)
secrets/
secrets/*

# Config files with credentials
config/*.toml
config/*.toml.backup
```

**5. Test Configuration**
```bash
# Test that secrets are loaded correctly
python -c "
from utils.settings import get_upload_settings
config = get_upload_settings()
print('YouTube enabled:', config['youtube']['enabled'])
print('TikTok enabled:', config['tiktok']['enabled'])
"
```

#### Security Best Practices

**File Permissions**
- Always set `chmod 600` on secret files (read/write for owner only)
- Set `chmod 700` on the `secrets/` directory
- Never store secrets in world-readable locations

**Environment Variables (Alternative)**
For CI/CD or enhanced security:
```bash
export YOUTUBE_API_KEY="your_key_here"
export TIKTOK_SESSION_ID="your_session_here"
export INSTAGRAM_AUTH_TOKEN="your_token_here"
export FACEBOOK_ACCESS_TOKEN="your_token_here"
```

**Team Collaboration**
- Create `secrets/README.md` with setup instructions (but no actual secrets)
- Use template files with `.example` extension:
  ```bash
  cp secrets/youtube_api_key.txt.example secrets/youtube_api_key.txt
  ```
- Document which secrets are required for each platform

**Backup and Recovery**
- Include `secrets/` directory in regular backups (encrypted)
- Document secret rotation procedures
- Store backup of API console credentials separately

**Monitoring and Rotation**
- Set calendar reminders for token expiration dates
- Monitor API usage and quotas
- Rotate tokens regularly (especially for production deployments)

#### Troubleshooting Secrets Issues

**Common Problems**
1. **Permission Denied**: `chmod 600 secrets/filename.txt`
2. **File Not Found**: Ensure `secrets/` directory exists and files are created
3. **Empty Files**: Verify credentials are properly written to files
4. **Wrong Path**: Check that config paths match actual file locations

**Debug Commands**
```bash
# Check file permissions
ls -la secrets/

# Verify file contents (show first 20 chars)
head -c 20 secrets/youtube_api_key.txt

# Test file accessibility from Python
python -c "
from pathlib import Path
print('Secrets dir exists:', Path('secrets').exists())
print('YouTube key readable:', Path('secrets/youtube_api_key.txt').is_file())
"
```

### Environment Variable Override

For CI/CD environments, override sensitive values with environment variables:

```bash
# Export before running
export REDDIT_CLIENT_ID="your_client_id"
export REDDIT_CLIENT_SECRET="your_secret"
export YOUTUBE_API_KEY="your_api_key"

python main.py --config config
```

### Sharing Configurations Safely

When sharing configurations with team members:

1. **Share templates only** (no sensitive data):
   ```bash
   cp config/templates/*.toml team_configs/
   ```

2. **Keep credentials private**:
   ```bash
   # Don't share these
   # - RedditConfig.toml (if it has credentials)
   # - UploadConfig.toml (has credential paths)
   # - secrets/ directory
   ```

3. **Share instructions separately**:
   - Create a `SETUP.md` documenting which APIs to obtain credentials for
   - Include credential acquisition steps
   - Reference the template files

## Troubleshooting

### Missing Module Files

If a module file is missing in modular mode:
1. System logs a warning
2. Uses empty defaults for that module
3. Continues loading other modules

### Corrupted Module Files

To restore from backup:

```python
from config.manager import ConfigManager

manager = ConfigManager("config")
manager.restore_module_from_backup("tts")  # Restore TTSConfig.toml
```

### Switching Between Modes

**From legacy to modular:**
```bash
# Run migration
python migrate_config.py
# Then use modular mode
python main.py --config config
```

**From modular to legacy:**
```bash
# Just use your original config.toml
python main.py --config config.toml
```

## Best Practices

### Version Control

The `.gitignore` is configured to exclude instance files:

```gitignore
# Modular config instance files
config/*.toml
config/*.toml.backup
config/*.toml.tmp
```

But includes templates:

```bash
git add config/templates/*.toml
git commit -m "Add default config templates"
```

### Sharing Configurations

**Share templates** (without secrets):
```bash
# Copy templates without sensitive data
cp config/templates/*.toml shared_config/
```

**Share specific modules:**
```bash
# Share only non-sensitive modules
cp config/App.toml shared_config/
cp config/BackgroundConfig.toml shared_config/
# Exclude RedditConfig.toml (contains credentials)
```

### Development Workflow

1. **Development**: Use modular config for easier editing
2. **Production**: Can use either mode
3. **CI/CD**: Use environment variables to override specific settings
4. **Team Collaboration**: Share templates, keep instance files private

## Daily Workflows

### Command-Line Operations

#### Point to custom config directory

Use the `--config` flag to specify any config directory or legacy file:

```bash
# Modular directory
python main.py --config config
python main.py --config /path/to/custom/config

# Legacy file
python main.py --config config.toml
python main.py --config /path/to/my-config.toml
```

#### Skip migration prompts

If you want to use legacy config.toml without being prompted to migrate:

```bash
python main.py --no-migration-prompt
```

#### Auto-detect configuration

When no `--config` flag is passed, the system auto-detects:

```bash
python main.py  # Checks for modular files first, falls back to config.toml
```

#### Edit individual modules

In modular mode, edit only the files you need:

```bash
# Edit TTS settings
nano config/TTSConfig.toml

# Edit Reddit credentials
nano config/RedditConfig.toml

# Run with updated config
python main.py --config config
```

#### Copy templates for fresh start

```bash
# Copy all templates
cp config/templates/*.toml config/

# Or copy specific modules
cp config/templates/TTSConfig.toml config/
cp config/templates/RedditConfig.toml config/
```

### GUI Workflows

#### Per-Tab Saving

The GUI maps each tab to one or more configuration modules:

| GUI Tab | Module File(s) |
|---------|----------------|
| Configuration | `App.toml`, `VideoGeneratorConfig.toml` |
| TTS Models | `TTSConfig.toml` |
| Video Generator | `VideoGeneratorConfig.toml` |
| Backgrounds | `BackgroundConfig.toml` |
| Compilation Generator | `CompilationsConfig.toml` |
| Uploads | `UploadConfig.toml` |
| (Other tabs) | `RedditConfig.toml` (for Reddit settings) |

**Save behavior:**
- Clicking **Save** in a tab writes only the relevant module file(s)
- Other modules remain untouched
- Changes are immediately visible to CLI tools and manual editors
- Each save creates a `.toml.backup` file

#### Starting the GUI

```bash
# Auto-detect config mode
python GUInew_optimized.py

# Use specific config directory
python GUInew_optimized.py --config config

# Use legacy config
python GUInew_optimized.py --config config.toml
```

#### Migration Dialog

When you start the GUI with a legacy `config.toml`:
1. A dialog appears offering to migrate
2. Click **Yes** to migrate automatically
3. The GUI restarts in modular mode
4. Each tab now saves to its dedicated module file

#### Import/Export

- **Import**: Load settings from a legacy `config.toml` or modular directory
- **Export**: Save current settings to a new location
- Both operations detect the source format automatically

### Editing Multiple Modules

You can edit multiple modules simultaneously:

```python
from config.manager import ConfigManager

manager = ConfigManager("config")
config = manager.load()

# Update TTS settings
config["settings"]["tts"]["voice_choice"] = "elevenlabs"

# Update background settings
config["settings"]["background"]["background_video"] = "gta"

# Save all changes (only affected modules are written)
manager.save(config)
```

### Working with Custom Paths

All tools support custom config locations:

```bash
# CLI with custom path
python main.py --config /home/user/mybot/config

# GUI with custom path
python GUInew_optimized.py --config /home/user/mybot/config

# Migration with custom paths
python -m config.migrate --config /path/to/config.toml \
                          --config-dir /path/to/output
```

## Examples

### Example 1: Load and Modify TTS Settings

```python
from config.manager import ConfigManager

# Load config
manager = ConfigManager("config")
config = manager.load()

# Modify TTS settings
config["settings"]["tts"]["voice_choice"] = "elevenlabs"
config["settings"]["tts"]["elevenlabs_api_key"] = "your-key-here"

# Save changes
manager.save(config)
```

### Example 2: Create Module from Template

```python
from config.manager import ConfigManager
from pathlib import Path

manager = ConfigManager("config")

# Create missing module from template
if not (Path("config") / "TTSConfig.toml").exists():
    manager.create_module_from_template("tts")
```

### Example 3: Validate Specific Module

```python
from config.manager import ConfigManager
from config.validation import module_checks_map

manager = ConfigManager("config")
tts_config = manager.get_section("settings.tts")

# Get validation rules for TTS module
tts_checks = module_checks_map["tts"]

# Validate (example)
for key, rules in tts_checks.items():
    field_name = key.replace("settings.tts.", "")
    if field_name in tts_config:
        value = tts_config[field_name]
        # Perform validation...
```

## FAQ

**Q: Do I need to migrate immediately?**  
A: No! Your existing `config.toml` continues to work. Migrate when convenient.

**Q: Can I switch back to legacy mode?**  
A: Yes! Just point to your `config.toml` file: `python main.py --config config.toml`

**Q: What if I delete a module file?**  
A: The system will use defaults for that module and continue working. You can recreate it from templates.

**Q: Are there performance differences?**  
A: Minimal. Modular mode reads multiple files but the total I/O is similar. Startup time difference is negligible.

**Q: Can I mix modes?**  
A: No. The system uses either legacy OR modular mode, not both simultaneously.

**Q: How do I share configs without exposing credentials?**  
A: Share template files from `config/templates/` or copy modules excluding `RedditConfig.toml` and `UploadConfig.toml`.

## Contributing

When adding new configuration options:

1. Add to appropriate template in `config/templates/`
2. Add validation rules to `config/validation.py`
3. Update module's checks dictionary
4. Update this documentation
5. Test with both legacy and modular modes
6. Submit PR with tests

## Support

For issues or questions:

1. Check this documentation
2. Review `config/README.md` for technical details
3. Check GitHub Issues
4. Submit a new issue with mode details (legacy/modular)

## License

Same as the main project license.

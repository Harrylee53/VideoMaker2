# Piper TTS Usage Guide

This guide explains how to use the fixed Piper TTS system for offline text-to-speech in Reddit Video Maker Bot.

## Table of Contents
- [Prerequisites](#prerequisites)
- [Voice Discovery](#voice-discovery)
- [Downloading Voices](#downloading-voices)
- [Configuration](#configuration)
- [Video Generation](#video-generation)
- [Troubleshooting](#troubleshooting)

## Prerequisites

### 1. Install Piper TTS Executable

**Linux (x86_64):**
```bash
# Download Piper
wget https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_x86_64.tar.gz

# Extract
tar -xzf piper_linux_x86_64.tar.gz

# Move to PATH
sudo mv piper/piper /usr/local/bin/
sudo chmod +x /usr/local/bin/piper

# Test
piper --help
```

**macOS:**
```bash
# Download for your architecture
# ARM (M1/M2):
wget https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_macos_aarch64.tar.gz

# Intel:
wget https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_macos_x64.tar.gz

# Extract and install (example for ARM):
tar -xzf piper_macos_aarch64.tar.gz
sudo mv piper/piper /usr/local/bin/
sudo chmod +x /usr/local/bin/piper

# Test
piper --help
```

**Windows:**
```powershell
# Download from: https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip
# Extract piper.exe
# Add to PATH or note the full path for configuration
```

### 2. Verify Installation

```bash
piper --help
# Should show Piper usage information
```

## Voice Discovery

### Method 1: Using Python Code

```python
from piper_voice_manager import PiperVoiceManager

# Initialize voice manager
vm = PiperVoiceManager()

# Fetch latest voice catalog from Hugging Face
print("Fetching voice catalog...")
success = vm.fetch_manifest()

if success:
    voices = vm.get_available_voices()
    print(f"Found {len(voices)} voices!")
    
    # Show English voices
    en_voices = vm.get_available_voices(language_filter="en_US")
    for voice in en_voices:
        status = "Installed" if voice['installed'] else f"{voice['size_mb']} MB"
        print(f"  {voice['display_name']:40} {voice['quality']:10} {status}")
```

### Method 2: Using GUI (When Available)

1. Launch GUI: `python GUInew_optimized.py`
2. Navigate to "TTS Models" tab
3. Voices automatically refresh from Hugging Face
4. Use filters to browse by:
   - Language (46 available)
   - Quality (x_low, low, medium, high)

### Available Voices Overview

- **Total:** 150+ voices
- **Languages:** 46 (see list below)
- **Quality Levels:**
  - `x_low` - ~15-30 MB, fast generation
  - `low` - ~60 MB, good quality
  - `medium` - ~60-75 MB, recommended
  - `high` - ~100-110 MB, best quality

**Language Samples:**
- Arabic (ar_JO)
- Bulgarian (bg_BG)
- Catalan (ca_ES)
- Czech (cs_CZ)
- Danish (da_DK)
- German (de_DE)
- Greek (el_GR)
- **English US (en_US) - 26 voices**
- **English GB (en_GB) - 14 voices**
- Spanish (es_ES, es_MX, es_AR)
- French (fr_FR)
- Hindi (hi_IN)
- Italian (it_IT)
- Japanese (ja_JP)
- Korean (ko_KR)
- Polish (pl_PL)
- Portuguese (pt_BR, pt_PT)
- Russian (ru_RU)
- Chinese (zh_CN)
- And 27 more!

## Downloading Voices

### Method 1: Python Code

```python
from piper_voice_manager import PiperVoiceManager

vm = PiperVoiceManager()
vm.fetch_manifest()

# Download a specific voice
voice_id = "en_US-lessac-medium"

def progress(current, total):
    percent = (current / total) * 100
    print(f"\rDownloading: {percent:.1f}%", end="", flush=True)

def complete(success):
    if success:
        print("\n✓ Download complete!")
    else:
        print("\n✗ Download failed!")

# Start download
print(f"Downloading {voice_id}...")
vm.download_voice_async(voice_id, progress, complete)

# Or synchronous:
# success = vm.download_voice(voice_id, progress)
```

### Method 2: GUI (When Available)

1. In "TTS Models" tab, browse voices
2. Select a voice from the list
3. Click "Download" button
4. Watch progress bar
5. Once complete, click "Set as Default"

### Recommended Voices

For English videos:
- **`en_US-lessac-medium`** - Clear male voice, good for narration (60 MB)
- **`en_US-amy-medium`** - Clear female voice, natural (60 MB)
- **`en_US-lessac-high`** - High-quality male voice (108 MB)
- **`en_GB-cori-medium`** - British female voice (60 MB)
- **`en_GB-alan-medium`** - British male voice (60 MB)

## Configuration

### Method 1: Edit Config File

**For Modular Config (config/TTSConfig.toml):**
```toml
[TTS]
voice_choice = "PiperTTS"
piper_model = "en_US-lessac-medium"
piper_executable = "piper"  # or full path: "/usr/local/bin/piper"
```

**For Legacy Config (config.toml):**
```toml
[settings.tts]
voice_choice = "PiperTTS"
piper_model = "en_US-lessac-medium"
piper_executable = "piper"
```

### Method 2: Python Code

```python
from config.manager import ConfigManager

cm = ConfigManager()
config = cm.load()

# Update TTS settings
config['settings']['tts']['voice_choice'] = 'PiperTTS'
config['settings']['tts']['piper_model'] = 'en_US-lessac-medium'
config['settings']['tts']['piper_executable'] = 'piper'

# Save
cm.save(config)
```

### Method 3: GUI (When Available)

1. Go to "Configuration" tab
2. Find "TTS Settings" section
3. Set `voice_choice` to `PiperTTS`
4. Set `piper_model` to your downloaded voice ID
5. Set `piper_executable` to `piper` (or full path)
6. Click "Save Config"

### Voice ID Formats

All of these work:
```python
# Just the voice ID (recommended)
piper_model = "en_US-lessac-medium"

# With .onnx extension
piper_model = "en_US-lessac-medium.onnx"

# Relative path
piper_model = "piper/models/en_US-lessac-medium.onnx"

# Absolute path
piper_model = "/home/user/project/piper/models/en_US-lessac-medium.onnx"
```

The system automatically handles all formats!

## Video Generation

Once configured, generate videos normally:

```bash
python main.py
```

Or with specific options:
```bash
python main.py --times 3 --subreddit AskReddit
```

The system will:
1. Load your configured Piper voice
2. Generate narration for each comment
3. Save audio files to `assets/temp/`
4. Create video with narration

### Testing TTS

Quick test without generating full video:

```python
from piper_tts import PiperTTS

config = {
    "piper_model": "en_US-lessac-medium",
    "piper_executable": "piper"
}

tts = PiperTTS(config)

if tts.is_available:
    print("Piper TTS is available!")
    
    # Generate test audio
    success = tts.generate_audio(
        "This is a test of Piper text to speech.",
        "test_output.mp3"
    )
    
    if success:
        print("Audio generated successfully!")
        print("Check test_output.mp3")
else:
    print("Piper TTS not available. Check:")
    print("  1. Piper executable installed?")
    print("  2. Voice model downloaded?")
    print(f"  3. Model path exists? {tts.model_path}")
```

## Troubleshooting

### Issue: "Piper TTS is not available"

**Causes:**
1. Piper executable not found
2. Voice model not downloaded
3. Wrong model path

**Solutions:**
```bash
# Check if Piper is installed
piper --help

# If not found, check your PATH
which piper

# Verify model file exists
ls -la piper/models/

# Download a voice if needed
python3 << 'EOF'
from piper_voice_manager import get_voice_manager
vm = get_voice_manager()
vm.fetch_manifest()
vm.download_voice("en_US-lessac-medium")
EOF
```

### Issue: "No voices appear in GUI"

**Causes:**
1. No internet connection
2. Hugging Face unreachable
3. Manifest not loaded

**Solutions:**
```python
# Manually refresh manifest
from piper_voice_manager import get_voice_manager
vm = get_voice_manager()
success = vm.fetch_manifest()
print(f"Manifest fetch: {'success' if success else 'failed'}")

# Check what was loaded
voices = vm.get_available_voices()
print(f"Found {len(voices)} voices")
```

### Issue: "Download fails with 404"

**This should not happen anymore!** The fix addresses this.

If you still see 404 errors:
1. Clear old manifest: `rm piper/models/voices_manifest.json`
2. Restart and let it re-fetch
3. Check internet connectivity
4. Verify Hugging Face is accessible: `curl -I https://huggingface.co`

### Issue: "Audio sounds robotic"

**Try higher quality models:**
- Change from `medium` to `high` quality
- Example: `en_US-lessac-high` instead of `en_US-lessac-medium`
- Note: Higher quality = larger file size and slower generation

### Issue: "Generation is slow"

**Optimization tips:**
1. Use `low` or `medium` quality instead of `high`
2. Ensure you're using the offline executable (not API calls)
3. Consider using faster voices (some are optimized for speed)

### Issue: "Model file not found"

**Check model path:**
```python
from piper_tts import PiperTTS
import os

config = {"piper_model": "en_US-lessac-medium"}
tts = PiperTTS(config)

print(f"Looking for model at: {tts.model_path}")
print(f"File exists: {os.path.exists(tts.model_path)}")

if not os.path.exists(tts.model_path):
    print("\nDownload the voice:")
    print("  python3 -c 'from piper_voice_manager import get_voice_manager; vm = get_voice_manager(); vm.fetch_manifest(); vm.download_voice(\"en_US-lessac-medium\")'")
```

### Issue: "Threading errors in GUI"

**Already fixed!** The `_on_manifest_refreshed` callback now properly schedules GUI updates on the main thread.

If you still see threading errors:
1. Ensure you have the latest code
2. Check that `GUInew_optimized.py` has the `root.after(0, ...)` fix
3. Restart the GUI

## Advanced Usage

### List All Voices by Language

```python
from piper_voice_manager import get_voice_manager

vm = get_voice_manager()
vm.fetch_manifest()

languages = vm.get_languages()
for lang in languages:
    voices = vm.get_available_voices(language_filter=lang)
    print(f"{lang}: {len(voices)} voices")
```

### Download Multiple Voices

```python
from piper_voice_manager import get_voice_manager

vm = get_voice_manager()
vm.fetch_manifest()

voices_to_download = [
    "en_US-lessac-medium",
    "en_GB-cori-medium",
    "de_DE-thorsten-medium"
]

for voice_id in voices_to_download:
    print(f"Downloading {voice_id}...")
    success = vm.download_voice(voice_id)
    print(f"  {'✓ Success' if success else '✗ Failed'}")
```

### Custom Voice Preview

```python
from piper_voice_manager import get_voice_manager

vm = get_voice_manager()

# Preview a voice with custom text
voice_id = "en_US-lessac-medium"
text = "Hello! This is a preview of the Piper TTS voice."

audio_file = vm.preview_voice(voice_id, text, "preview.wav")
if audio_file:
    print(f"Preview saved to: {audio_file}")
    # Play it
    vm.play_preview(voice_id, text)
```

## Additional Resources

- **Piper GitHub:** https://github.com/rhasspy/piper
- **Piper Voices:** https://huggingface.co/rhasspy/piper-voices
- **Voice Samples:** https://rhasspy.github.io/piper-samples/
- **Full Documentation:** See `PIPER_TTS_FIX_DOCUMENTATION.md`

## Support

If you encounter issues:
1. Check this troubleshooting guide
2. Review `PIPER_TTS_FIX_DOCUMENTATION.md` for technical details
3. Ensure Piper executable is properly installed
4. Verify voice models are downloaded
5. Check config file has correct settings

**Remember:** The voice discovery and download system is now fully functional with 150+ voices available from Hugging Face!

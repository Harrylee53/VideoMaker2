# Piper TTS Configuration - IMPORTANT FIX

## ⚠️ Breaking Change Fix

If you were using `voice_choice = "piper"` in your configuration, this will now cause an error:
```
ValueError: Invalid voice choice: piper
```

## ✅ Solution

**Change your configuration to use `"pipertts"` instead of `"piper"`:**

```toml
[settings.tts]
voice_choice = "pipertts"  # ✅ CORRECT - Use "pipertts"
piper_model = "models/en_US-lessac-medium.onnx"  # Updated to most human-like voice
piper_executable = "piper"
```

## New Features

1. **Correct voice_choice value**: Use `"pipertts"` (case-insensitive)
2. **Human-like voice**: Default model changed to `en_US-lessac-medium` (female, natural-sounding)
3. **Voice Manager**: New tool to download and manage all available Piper voices
4. **Comprehensive Documentation**: Full guides in `PIPER_VOICES.md` and `PIPER_QUICKSTART.md`

## Quick Setup

1. **Update your config.toml**:
   ```toml
   [settings.tts]
   voice_choice = "pipertts"
   piper_model = "models/en_US-lessac-medium.onnx"
   piper_executable = "piper"
   ```

2. **Download the recommended voice**:
   ```bash
   python piper_voice_manager.py download en_US-lessac-medium
   ```

3. **Run your bot**:
   ```bash
   python main.py
   ```

## Voice Manager Tool

Download and manage Piper voices easily:

```bash
# List available voices
python piper_voice_manager.py list --language en_US

# Download a specific voice
python piper_voice_manager.py download en_US-lessac-medium

# Download all English voices
python piper_voice_manager.py download-all --language en_US

# Show recommended voices
python piper_voice_manager.py recommended

# Check installed voices
python piper_voice_manager.py installed
```

## Recommended Voices

- **en_US-lessac-medium** (Female, most human-like) ⭐
- **en_US-ryan-high** (Male, most human-like) ⭐
- **en_US-amy-medium** (Female, reliable)
- **en_GB-alan-medium** (Male, British accent)

## Documentation

- **Quick Start**: `PIPER_QUICKSTART.md`
- **Full Guide**: `PIPER_VOICES.md`

## What Changed?

### Config Template
- Changed default `voice_choice` from comment-only to `"pipertts"`
- Updated default `piper_model` from `en_US-amy-medium` to `en_US-lessac-medium`
- Added missing TTS config options (tiktok_voice, elevenlabs_voice_name, etc.)

### Code
- Updated `video_creation/voices.py` to accept both `"pipertts"` and `"piper"` (for backward compatibility)
- Normalized all voice_choice comparisons to be case-insensitive
- Added `"pipertts"` to validation options in `utils/settings.py`
- Piper TTS now raises informative errors when not set up correctly (executable/model missing)

### New Tools
- `piper_voice_manager.py`: Download and manage all available Piper voices
- `PIPER_VOICES.md`: Comprehensive documentation
- `PIPER_QUICKSTART.md`: Quick reference guide

### Default Configuration Update
- Default `voice_choice` reverted to `"googletranslate"` to avoid failures when Piper isn't installed.
- Piper usage now opt-in with clear setup instructions.

## Support

If you encounter issues:

1. Check that `voice_choice = "pipertts"` (NOT "piper")
2. Ensure voice model is downloaded: `python piper_voice_manager.py installed`
3. Verify model path matches downloaded file location
4. Make sure the Piper executable is available on your system
5. See troubleshooting section in `PIPER_VOICES.md`

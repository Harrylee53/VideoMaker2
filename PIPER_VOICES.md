# Piper TTS Voice Configuration Guide

This guide explains how to configure and use Piper TTS voices in the Reddit Video Maker Bot.

## Table of Contents
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Available Voices](#available-voices)
- [Downloading Voices](#downloading-voices)
- [Recommended Voices](#recommended-voices)
- [Switching Voices](#switching-voices)

## Quick Start

1. **Configure Piper TTS in your config file**:
   ```toml
   [settings.tts]
   voice_choice = "pipertts"  # Must be "pipertts" (NOT "piper")
   piper_model = "models/en_US-lessac-medium.onnx"  # Path to voice model
   piper_executable = "piper"  # Piper executable name or path
   ```

2. **Download a voice model**:
   ```bash
   python piper_voice_manager.py download en_US-lessac-medium
   ```

3. **Run your bot** - it will now use Piper TTS with the selected voice!

## Configuration

### Required Settings

In your `config.toml` file (or `.config.toml`), you need to set:

```toml
[settings.tts]
voice_choice = "pipertts"
```

**Important**: The value MUST be `"pipertts"` (case-insensitive), NOT `"piper"`. 
The code recognizes these values:
- ✅ `"pipertts"` or `"PiperTTS"` or `"PIPERTTS"`
- ❌ `"piper"` (this will cause an "Invalid voice choice" error)

### Voice Model Configuration

```toml
[settings.tts]
piper_model = "models/en_US-lessac-medium.onnx"
piper_executable = "piper"
```

- **piper_model**: Path to the `.onnx` voice model file
- **piper_executable**: Name or full path to the Piper executable

## Available Voices

Piper offers many high-quality voices in different languages and quality levels.

### Quality Levels
- **x_low**: Smallest size, fastest, lower quality
- **low**: Small size, fast, decent quality
- **medium**: Balanced size and quality
- **high**: Larger size, best quality, most human-like

### Voice Model Naming Convention
Voice models follow this pattern: `{language}-{name}-{quality}.onnx`

Examples:
- `en_US-lessac-medium.onnx` - US English, female, medium quality
- `en_US-ryan-high.onnx` - US English, male, high quality
- `en_GB-alan-medium.onnx` - British English, male, medium quality

## Downloading Voices

### Using the Voice Manager Tool

The `piper_voice_manager.py` script helps you download and manage voice models.

#### List Available Voices

```bash
# List all English (US) voices
python piper_voice_manager.py list --language en_US

# List only high-quality voices
python piper_voice_manager.py list --language en_US --quality high

# List all available voices (all languages)
python piper_voice_manager.py list --language ""
```

#### Download a Specific Voice

```bash
python piper_voice_manager.py download en_US-lessac-medium
```

#### Download All English Voices

```bash
# Download all US English voices
python piper_voice_manager.py download-all --language en_US

# Download only high-quality US English voices
python piper_voice_manager.py download-all --language en_US --quality high
```

#### Check Installed Voices

```bash
python piper_voice_manager.py installed
```

#### View Voice Details

```bash
python piper_voice_manager.py info en_US-lessac-medium
```

#### Show Recommended Voices

```bash
python piper_voice_manager.py recommended
```

## Recommended Voices

Based on quality and human-like characteristics, here are the recommended voices:

### Most Human-Like Voices

1. **en_US-lessac-medium** ⭐ (Female, US English)
   - Highly recommended for natural-sounding narration
   - Great balance of quality and file size
   - Very clear and expressive

2. **en_US-ryan-high** ⭐ (Male, US English)
   - Best male voice for human-like quality
   - Clear pronunciation and natural intonation
   - Requires more storage space

3. **en_US-libritts-high** (Mixed, US English)
   - Highest quality available
   - Very natural but larger file size
   - Multiple speaker support

4. **en_US-amy-medium** (Female, US English)
   - Good quality, smaller size
   - Default voice in many installations
   - Reliable and clear

5. **en_GB-alan-medium** (Male, British English)
   - Best British accent voice
   - Professional sounding
   - Good for variety

### Download Recommended Voices

```bash
# Download the most human-like female voice (recommended)
python piper_voice_manager.py download en_US-lessac-medium

# Download the most human-like male voice
python piper_voice_manager.py download en_US-ryan-high

# Download both top recommendations
python piper_voice_manager.py download en_US-lessac-medium
python piper_voice_manager.py download en_US-ryan-high
```

## Switching Voices

### Method 1: Edit Config File

1. Open your `config.toml` or `.config.toml` file
2. Change the `piper_model` value:
   ```toml
   [settings.tts]
   voice_choice = "pipertts"
   piper_model = "models/en_US-ryan-high.onnx"  # Changed to male voice
   ```
3. Save the file and run your bot

### Method 2: Using GUI (if available)

If you're using the GUI application:
1. Open the settings panel
2. Find the TTS section
3. Select "pipertts" as the voice choice
4. Enter the model path in the Piper model field

### Method 3: Programmatically

You can also modify the settings in your code:
```python
from utils import settings

settings.config["settings"]["tts"]["voice_choice"] = "pipertts"
settings.config["settings"]["tts"]["piper_model"] = "models/en_US-lessac-medium.onnx"
```

## Model File Locations

Voice models are organized by language:

```
models/
├── en_US/
│   ├── en_US-lessac-medium/
│   │   ├── en_US-lessac-medium.onnx
│   │   └── en_US-lessac-medium.onnx.json
│   ├── en_US-ryan-high/
│   │   ├── en_US-ryan-high.onnx
│   │   └── en_US-ryan-high.onnx.json
│   └── ...
├── en_GB/
│   └── ...
└── ...
```

The `.onnx` file is the voice model, and the `.onnx.json` file contains metadata.

## Troubleshooting

### "Invalid voice choice: piper" Error

**Problem**: You're using `voice_choice = "piper"` in your config.

**Solution**: Change it to `voice_choice = "pipertts"` (with "tts" at the end).

### Piper TTS Not Available

**Problem**: The bot reports "Piper TTS is not available".

**Possible causes**:
1. Piper executable not installed
2. Voice model file doesn't exist
3. Path to model is incorrect

**Solutions**:
1. Install Piper: `pip install piper-tts` or download from https://github.com/rhasspy/piper
2. Download a voice model: `python piper_voice_manager.py download en_US-lessac-medium`
3. Check the path in your config matches the downloaded model location

### Model File Not Found

**Problem**: Can't find the model file specified in config.

**Solution**: 
1. Check installed models: `python piper_voice_manager.py installed`
2. Update config with the correct path
3. Ensure the path is relative to the project root or use an absolute path

### Audio Quality Issues

**Problem**: Voice sounds robotic or unnatural.

**Solution**:
1. Try a higher quality model (medium or high)
2. Use one of the recommended voices (lessac or ryan)
3. Ensure the correct model file is being used

## Additional Resources

- **Piper GitHub**: https://github.com/rhasspy/piper
- **Voice Models Repository**: https://huggingface.co/rhasspy/piper-voices
- **Piper Documentation**: https://rhasspy.github.io/piper-samples/

## Summary

1. Set `voice_choice = "pipertts"` in your config (NOT "piper")
2. Download voices using `piper_voice_manager.py`
3. Use recommended voices for best quality: `en_US-lessac-medium` (female) or `en_US-ryan-high` (male)
4. Switch voices by changing the `piper_model` path in config
5. Run the bot and enjoy high-quality offline TTS!

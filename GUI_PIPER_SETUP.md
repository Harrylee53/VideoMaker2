# GUI Piper TTS Setup Guide

The Reddit Video Maker Bot now includes an easy-to-use GUI for downloading and managing Piper TTS voices.

## Accessing Piper TTS Setup

1. Launch the GUI: `python GUInew_optimized.py`
2. Navigate to the **"Diagnostics"** tab
3. Click on the **"Piper TTS Setup"** sub-tab

## Features

### Installation Section

**Install Piper TTS Executable:**
- **Install via pip**: Automatically installs Piper TTS using pip
- **Open GitHub Releases**: Opens the official Piper GitHub releases page for manual download

### Voice Model Management

**Filter Options:**
- **Language**: Select from en_US, en_GB, es_ES, fr_FR, de_DE, it_IT, pt_BR
- **Quality**: Choose from x_low, low, medium, high

**Available Actions:**
1. **List Voices**: Fetch and display available voices for selected language/quality
2. **Download Selected**: Download the voice you select from the list
3. **Download Recommended**: One-click download of `en_US-lessac-medium` (most human-like)
4. **Check Installed**: See which voice models are already downloaded

### Status Monitoring

- Real-time status indicator showing if Piper is installed
- Progress bar for download operations
- Detailed output log showing all operations

## Quick Start Steps

### For First-Time Users:

1. **Install Piper Executable**
   - Click "Install via pip" button
   - Wait for installation to complete
   - Status should change to "✓ Piper installed"

2. **Download Recommended Voice**
   - Click "Download Recommended" button
   - Confirm the download
   - Wait for completion (~61MB download)

3. **Configure Bot**
   - Go to "Configuration" tab
   - Set `voice_choice` to `"pipertts"`
   - Set `piper_model` to `"models/en_US-lessac-medium.onnx"`
   - Save configuration

4. **Test TTS**
   - Go to "Video Generator" tab
   - Select "piper" in the TTS provider dropdown
   - Enter test text
   - Click "Play Sample"

## Advanced Usage

### Downloading Multiple Voices

1. Select desired language (e.g., en_US)
2. Select quality level (e.g., high)
3. Click "List Voices"
4. Select a voice from the list
5. Click "Download Selected"

### Checking Installed Voices

- Click "Check Installed" to see all downloaded voice models
- The output log will show full paths to installed `.onnx` files

### Switching Between Voices

After downloading multiple voices:
1. Go to Configuration tab
2. Change `piper_model` to your desired voice
3. Example: `"models/en_US-ryan-high.onnx"` for male voice
4. Save and reload configuration

## Troubleshooting

### "✗ Piper not installed"

**Solution 1**: Use the GUI button
- Click "Install via pip" and wait for completion

**Solution 2**: Manual installation
- Click "Open GitHub Releases"
- Download appropriate version for your OS
- Add to system PATH

### Downloads Fail

**Check**:
- Internet connection
- Firewall settings
- Disk space (voice models are 20-200MB each)

**Try**:
- Use command line: `python piper_voice_manager.py download en_US-lessac-medium`

### Voice Not Found in Config

**Verify**:
1. Click "Check Installed" in GUI
2. Note the exact path shown
3. Use that exact path in config.toml

**Example**:
If "Check Installed" shows: `en_US-lessac-medium.onnx`
Then use: `piper_model = "models/en_US-lessac-medium.onnx"`

### TTS Test Fails

**Common Issues**:
1. Voice model path incorrect in config
2. Model not actually downloaded
3. Piper executable not in PATH

**Fix**:
1. Click "Refresh Status" to verify Piper is installed
2. Click "Check Installed" to verify model exists
3. Ensure config matches installed model name exactly

## Technical Details

### Where Models Are Stored

Default location: `./models/` in project directory

Models are named: `{language}-{name}-{quality}.onnx`

Example: `en_US-lessac-medium.onnx`

### Network Requirements

- Voice models download from: https://huggingface.co/rhasspy/piper-voices
- Requires stable internet connection
- Files are typically 20-200MB depending on quality

### Threading

All download operations run in background threads to prevent GUI freezing. You can continue using other tabs while downloads are in progress.

## Additional Resources

- **Full Documentation**: See `PIPER_VOICES.md` for complete voice guide
- **Quick Reference**: See `PIPER_QUICKSTART.md` for command-line usage
- **Command-line Tool**: Use `python piper_voice_manager.py --help` for CLI options

## Benefits of GUI Approach

✅ No command-line knowledge required
✅ Visual feedback on operations
✅ Browse available voices easily
✅ Check installation status at a glance
✅ One-click installation and downloads
✅ Progress indicators for long operations
✅ Integrated with bot configuration

## Summary

The Piper TTS GUI Setup provides an easy, visual way to:
1. Install Piper TTS
2. Browse and download voice models
3. Manage installed voices
4. Test voice output
5. Configure the bot

All without leaving the GUI or using command-line tools!

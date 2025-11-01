# Piper TTS Quick Start Guide

Get up and running with Piper TTS in 3 simple steps!

## Step 1: Configure

Edit your `config.toml` file:

```toml
[settings.tts]
voice_choice = "pipertts"  # IMPORTANT: Use "pipertts", NOT "piper"
piper_model = "models/en_US-lessac-medium.onnx"
piper_executable = "piper"
```

## Step 2: Download Voice

Download the recommended human-like voice:

```bash
python piper_voice_manager.py download en_US-lessac-medium
```

Or for a male voice:

```bash
python piper_voice_manager.py download en_US-ryan-high
```

## Step 3: Run Your Bot

Run your Reddit Video Maker Bot as usual:

```bash
python main.py
```

That's it! Your videos will now use Piper TTS with a natural-sounding human voice.

---

## Voice Manager Commands

### See all available voices
```bash
python piper_voice_manager.py list --language en_US
```

### Download all English voices
```bash
python piper_voice_manager.py download-all --language en_US
```

### Check what's installed
```bash
python piper_voice_manager.py installed
```

### Get recommendations
```bash
python piper_voice_manager.py recommended
```

---

## Common Issues

**Error: "Invalid voice choice: piper"**
- Solution: Use `voice_choice = "pipertts"` (with "tts" at the end)

**Error: "Piper TTS is not available"**
- Solution: Download a voice model first: `python piper_voice_manager.py download en_US-lessac-medium`

**Want to change voices?**
- Edit `piper_model` in your config.toml and point it to a different `.onnx` file

---

For detailed documentation, see [PIPER_VOICES.md](PIPER_VOICES.md)

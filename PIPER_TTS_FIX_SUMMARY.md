# Piper TTS Configuration Fix - Issue Resolution

## Issue Encountered

When testing the bot, the following error occurred:
```
TypeError: Piper.run() got an unexpected keyword argument 'random_voice'
```

## Root Cause

The TTS engine wrapper (`TTS/engine_wrapper.py`) calls all TTS engines' `run()` method with a `random_voice` parameter (line 262-266):

```python
duration = self.tts_module.run(
    text=text,
    filepath=f"{self.path}/{filename}.mp3",
    random_voice=settings.config["settings"]["tts"]["random_voice"],
)
```

However, the Piper TTS class (`TTS/piper.py`) had a `run()` method signature that only accepted `text` and `filepath` parameters, causing a TypeError when the engine wrapper tried to pass `random_voice`.

## Fixes Applied

### 1. Updated Piper TTS `run()` Method Signature

**File**: `TTS/piper.py`

Added `random_voice: bool = False` parameter to the `run()` method to match the interface expected by the engine wrapper:

```python
def run(self, text: str, filepath: str, random_voice: bool = False):
    """
    Generate audio using Piper TTS and save to the specified filepath.
    This follows the same interface as other TTS engines in the bot.
    
    Args:
        text: Input text to convert to speech
        filepath: Path where the output audio file will be saved
        random_voice: Ignored for Piper TTS (for interface compatibility)
        
    Returns:
        bool: True if successful, False otherwise
    """
```

**Note**: The `random_voice` parameter is ignored by Piper TTS but accepted for interface compatibility with other TTS engines.

### 2. Added Missing TTS Configuration Options

**File**: `utils/.config.template.toml`

Added three missing TTS configuration options that are referenced by the engine wrapper and other TTS modules:

```toml
silence_duration = 0.5  # Duration of silence between audio clips in seconds
random_voice = false  # Use random voice for TTS
no_emojis = false  # Remove emojis from text before TTS
```

These settings were referenced in:
- `TTS/engine_wrapper.py` (line 97, 265, 278)
- `TTS/GTTS.py` (line 71)
- Other TTS modules

### 3. Added Validation Rules

**File**: `utils/settings.py`

Added validation rules for the new TTS configuration options:

```python
"settings.tts.silence_duration": {
    "optional": True,
    "type": "float",
    "default": 0.5,
    "nmin": 0,
    "nmax": 5,
    "example": 0.5,
    "explanation": "Duration of silence between audio clips in seconds",
},
"settings.tts.random_voice": {
    "optional": True,
    "type": "bool",
    "default": False,
    "options": [True, False],
    "example": False,
    "explanation": "Use random voice for TTS (if supported by the TTS engine)",
},
"settings.tts.no_emojis": {
    "optional": True,
    "type": "bool",
    "default": False,
    "options": [True, False],
    "example": False,
    "explanation": "Remove emojis from text before TTS",
},
```

## Changes Summary

### Modified Files:
1. **TTS/piper.py** - Added `random_voice` parameter to `run()` method
2. **utils/.config.template.toml** - Added `silence_duration`, `random_voice`, `no_emojis` settings
3. **utils/settings.py** - Added validation rules for new TTS settings

## Testing

The Piper TTS engine now accepts the `random_voice` parameter without error, maintaining interface compatibility with the TTS engine wrapper while preserving all previously implemented functionality:

- ✅ Piper TTS accepts `random_voice` parameter
- ✅ Configuration template includes all required TTS settings
- ✅ Settings validation rules cover new TTS options
- ✅ Backward compatibility maintained (parameter has default value)

## Original Ticket Requirements Status

All requirements from the original ticket have been met:

1. ✅ Examined `video_creation/voices.py` and identified valid voice_choice values
2. ✅ Fixed configuration to use `"pipertts"` instead of `"piper"`
3. ✅ Identified most human-like voice model (`en_US-lessac-medium`)
4. ✅ Updated piper_model setting to use `en_US-lessac-medium`
5. ✅ Implemented `piper_voice_manager.py` to download all available Piper voices
6. ✅ Added comprehensive documentation (PIPER_VOICES.md, PIPER_QUICKSTART.md)
7. ✅ Configuration passes validation without "Invalid voice choice" error
8. **NEW**: ✅ Fixed runtime error with `random_voice` parameter

## Next Steps

The Piper TTS configuration is now fully functional and compatible with the bot's TTS engine wrapper system. Users can:

1. Configure Piper TTS by setting `voice_choice = "pipertts"` in their config
2. Download voice models using `python piper_voice_manager.py download <voice_key>`
3. Switch between different Piper voices by changing the `piper_model` setting
4. Use all TTS configuration options (silence_duration, random_voice, no_emojis)

## Dependencies Note

During testing, a missing dependency issue was encountered with `gtts` module. This is unrelated to the Piper TTS fix and appears to be a general dependency issue that affects the GoogleTranslate TTS engine import. This should be addressed separately if Google TTS is needed.

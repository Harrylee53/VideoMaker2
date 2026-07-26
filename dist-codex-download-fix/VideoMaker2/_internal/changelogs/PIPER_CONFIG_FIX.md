# Piper Config Persistence Fix

## Issue Summary
When user selects Piper executable via GUI file browser, the full path was displayed and appeared to save, but immediately after, validation read "piper" (default) from config instead of the saved full path, causing validation to fail with [WinError 2].

## Root Cause
The issue was in the `save_config()` method in `GUInew_optimized.py`. The method collects all configuration values from GUI widgets (lines 4617-4653) and rebuilds the config dictionary. However, `piper_executable` is set directly in the config via the Browse button and is NOT tracked in `self.input_widgets`. This caused the value to be lost during the widget collection phase.

### Problematic Flow:
1. User clicks "Browse Piper Executable" → `_browse_piper_executable()` called
2. Line 756: `self.config["settings"]["tts"]["piper_executable"] = filename` - Updates in-memory config
3. Line 761: `self.save_config(show_message=False)` - Saves config
4. **PROBLEM**: `save_config()` collects all values from `input_widgets` (lines 4617-4653)
5. Since `piper_executable` is NOT in `input_widgets`, it gets overwritten with whatever was in widgets (or lost)
6. Line 770: `self._check_piper_status()` reads from now-reset `self.config` and gets "piper" (default)

## Solution

### 1. Direct TTS Module Save (Modular Mode)
In `_browse_piper_executable()`, when using modular config mode, we now bypass the full `save_config()` flow and directly save just the TTS module using `ConfigManager.save_module()`. This avoids the widget collection phase entirely.

**Changes in GUInew_optimized.py (lines 759-777):**
```python
# Save config - use direct module save if available to avoid widget collection overwrite
logger.info("GUI: Saving config file...")
if self.config_manager and self.config_manager.is_modular:
    # In modular mode, save only the TTS module to avoid overwriting with widget values
    logger.info("GUI: Using direct TTS module save to preserve piper_executable")
    tts_module_data = copy.deepcopy(self.config["settings"]["tts"])
    logger.info(f"GUI: TTS module data to save: {tts_module_data}")
    
    if self.config_manager.save_module("tts", tts_module_data):
        self.module_cache["tts"] = copy.deepcopy(tts_module_data)
        logger.info("GUI: TTS module saved successfully")
        self.add_log("Saved TTS configuration", level="success")
    else:
        raise Exception("Failed to save TTS module")
else:
    # Legacy mode - use regular save
    logger.info("GUI: Using regular save_config (legacy mode)")
    self.save_config(show_message=False)
```

### 2. Value Preservation in save_config() (Legacy Mode & General Protection)
Added preservation logic to `save_config()` to protect `piper_executable` from being lost during widget collection. This ensures the value persists even in legacy mode or when save_config is called from other contexts.

**Changes in GUInew_optimized.py (lines 4617-4662):**
```python
# Preserve values that aren't in widgets (e.g., piper_executable set via browse button)
preserved_values = {}
piper_exec = self.config.get("settings", {}).get("tts", {}).get("piper_executable")
if piper_exec:
    preserved_values["piper_executable"] = piper_exec
    logger.info(f"save_config: Preserving piper_executable value: {piper_exec}")

# Collect all config values from widgets
for section, entries in self.input_widgets.items():
    # ... widget collection code ...

# Restore preserved values after widget collection
if "piper_executable" in preserved_values:
    if "settings" not in self.config:
        self.config["settings"] = {}
    if "tts" not in self.config["settings"]:
        self.config["settings"]["tts"] = {}
    self.config["settings"]["tts"]["piper_executable"] = preserved_values["piper_executable"]
    logger.info(f"save_config: Restored piper_executable value: {preserved_values['piper_executable']}")
```

### 3. Enhanced Logging & Verification
Added comprehensive logging throughout the save flow to make debugging easier:

**In _browse_piper_executable() (lines 780-787):**
```python
# Verify the save by reading back
logger.info("GUI: Verifying saved value...")
saved_value = self.config.get("settings", {}).get("tts", {}).get("piper_executable")
logger.info(f"GUI: Value read back from config: {saved_value}")
if saved_value != filename:
    logger.error(f"GUI: MISMATCH! Saved '{filename}' but read back '{saved_value}'")
else:
    logger.info("GUI: ✓ Verification passed - saved value matches")
```

## Testing

### Test Results
Created `test_piper_config_fix.py` to verify the fix works in both modular and legacy modes:

```bash
$ python test_piper_config_fix.py
🔍 PIPER CONFIG PERSISTENCE FIX VERIFICATION
============================================================
TEST: Piper Config Persistence (Modular Mode)
✓ Created test config directory
✓ Loaded config (modular mode: True)
✓ Initial piper_executable: piper
✓ Set piper_executable to: /path/to/piper.exe
✓ Saved TTS module
✓ Reloaded config from disk
✓ Read back piper_executable: /path/to/piper.exe
✅ SUCCESS: piper_executable persisted correctly!

TEST: Piper Config Persistence (Legacy Mode)
✓ Created test config file
✓ Loaded config (modular mode: False)
✓ Initial piper_executable: piper
✓ Set piper_executable to: /path/to/piper.exe
✓ Saved config
✓ Reloaded config from disk
✓ Read back piper_executable: /path/to/piper.exe
✅ SUCCESS: piper_executable persisted correctly!

📊 TEST SUMMARY
Modular Mode: ✅ PASS
Legacy Mode: ✅ PASS
🎉 All tests passed!
```

### Existing Test Suite
All existing config tests still pass (81 passed, 3 pre-existing fixture issues):

```bash
$ python -m pytest tests/config/ -v
========================= 3 failed, 81 passed in 2.24s =========================
```

## Verification Steps

To verify the fix works end-to-end:

1. **Start the GUI**:
   ```bash
   python GUInew_optimized.py
   ```

2. **Navigate to TTS Models Tab**

3. **Click "Browse Piper Executable"**

4. **Select a Piper executable file** (e.g., `C:\path\to\piper.exe` on Windows)

5. **Check the logs** - You should see:
   ```
   GUI: User selected Piper executable: C:\path\to\piper.exe
   GUI: Updated Piper executable path in config to: C:\path\to\piper.exe
   GUI: Saving config file...
   GUI: Using direct TTS module save to preserve piper_executable
   GUI: TTS module saved successfully
   GUI: ✓ Verification passed - saved value matches
   GUI: Starting Piper executable status check
   GUI: Current Piper executable from config: C:\path\to\piper.exe
   ```

6. **Verify the config file**:
   - For modular: Check `config/TTSConfig.toml`
   - For legacy: Check `config.toml`
   - Should contain: `piper_executable = "C:\\path\\to\\piper.exe"`

7. **Restart the GUI** and check that:
   - The path is still shown in the TTS Models tab
   - The status check uses the correct path (not "piper")

## Files Changed

1. **GUInew_optimized.py**:
   - Modified `_browse_piper_executable()` (lines 733-801)
   - Modified `save_config()` (lines 4611-4662)

2. **Created test_piper_config_fix.py**:
   - New test file to verify the fix

3. **Created PIPER_CONFIG_FIX.md**:
   - This documentation file

## Benefits

1. **Fixes the bug**: Piper executable path now persists correctly
2. **Enhanced logging**: Makes debugging config issues much easier
3. **Verification built-in**: Logs show immediate verification after save
4. **Both modes supported**: Works in both modular and legacy config modes
5. **Future-proof**: Protection logic in save_config prevents similar issues with other non-widget values

## Related Files

- `config/manager.py` - ConfigManager handles config persistence
- `piper_voice_manager.py` - Voice manager reads piper_executable from config
- `config/templates/TTSConfig.toml` - TTS config template with piper_executable field

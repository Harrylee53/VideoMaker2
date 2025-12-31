# Configuration Persistence Fixes - Test Checklist

## Pre-Test Verification

### 1. Backend Python Syntax
- [x] `backend/services/config_service.py` compiles without errors
- [x] `backend/api/routes/config.py` compiles without errors

### 2. Code Changes Summary
- Backend files modified: 2
  - `backend/services/config_service.py` - Added comprehensive logging
  - `backend/api/routes/config.py` - Added request/response logging
- Frontend files modified: 5
  - `frontend/src/api/config.js` - Added API logging
  - `frontend/src/hooks/useConfigForm.js` - Reload after save, added logging
  - `frontend/src/hooks/useVideoGeneration.js` - Load on mount & visibility, added logging
  - `frontend/src/pages/Configuration.js` - Cleaner credential UI
  - `frontend/src/pages/VideoGenerator.js` - Load on visibility change

## Test Scenarios

### Test 1: Config Change Persists to config.toml
**Steps:**
1. Start the application
2. Navigate to Configuration tab
3. Note the current TTS provider (e.g., AWS Polly)
4. Change TTS provider to "Google Translate"
5. Click "Save This Section" button
6. Wait for success message
7. Reload the page (F5)
8. Navigate back to Configuration tab
9. Check what TTS provider is shown

**Expected Result:**
- TTS provider should still be "Google Translate"
- Console logs should show:
  ```
  [Hook] [INFO] [saveConfig] Saving section: tts
  [API] [DEBUG] POST /config/tts {voice_choice: "googletranslate", ...}
  [ConfigService] [INFO] Updating section: settings.tts
  [ConfigService] [INFO] Persisting settings.tts to config.toml
  [ConfigService] [INFO] Successfully persisted settings.tts to config.toml
  [Hook] [INFO] [saveConfig] Reloading config from backend after save
  [Hook] [INFO] [saveConfig] Config saved and reloaded from backend
  ```

**Acceptance Criteria:**
- [ ] Config value persists after page reload
- [ ] Logs show complete flow from save to reload
- [ ] UI shows persisted value correctly

---

### Test 2: Video Generator Sees New Config After Changes
**Steps:**
1. Navigate to Configuration tab
2. Note the current TTS provider
3. Change TTS provider to a different value
4. Click "Save This Section"
5. Wait for success message
6. Navigate to Video Generator tab
7. Check what TTS provider is displayed

**Expected Result:**
- Video Generator should show the new TTS provider (not the old one)
- Console logs should show:
  ```
  [Hook] [INFO] [useVideoGeneration] Component mounted, loading config
  [Hook] [INFO] [loadConfig] Loading fresh config from backend
  [Hook] [DEBUG] [loadConfig] TTS Provider: <new_value>, Background: ...
  ```

**Acceptance Criteria:**
- [ ] Video Generator shows updated config value
- [ ] Logs show config loaded on mount
- [ ] No stale/cached values displayed

---

### Test 3: Per-Section Save Doesn't Affect Other Sections
**Steps:**
1. Navigate to Configuration tab
2. Note the current Subreddit setting in Reddit section
3. Change only the TTS provider
4. Click "Save This Section" in TTS section
5. Wait for success message
6. Scroll down to Reddit section
7. Check that Subreddit setting is unchanged
7. Reload page
8. Check both sections

**Expected Result:**
- TTS provider should be saved
- Reddit Subreddit should be unchanged
- Both values should persist after reload

**Acceptance Criteria:**
- [ ] Changed section saved correctly
- [ ] Unchanged sections not affected
- [ ] All sections work independently

---

### Test 4: Config Syncs When User Navigates Between Tabs
**Steps:**
1. Open application in browser
2. Open Configuration tab
3. Open Video Generator tab in new browser tab/window
4. In Configuration tab, change TTS provider
5. Click "Save This Section"
6. Switch to Video Generator tab (make it visible/active)
7. Check what TTS provider is shown

**Expected Result:**
- Video Generator should show the updated TTS provider
- Console logs should show:
  ```
  [Hook] [INFO] [useVideoGeneration] Page became visible, reloading config
  [Hook] [INFO] [loadConfig] Loading fresh config from backend
  ```

**Acceptance Criteria:**
- [ ] Config updates when tab becomes visible
- [ ] Logs show visibility change triggered reload
- [ ] No manual refresh needed

---

### Test 5: Credential Status UI is Clean
**Steps:**
1. Navigate to Configuration tab
2. Look at the "Upload Status" section
3. Verify layout and styling

**Expected Result:**
- Credential status should be in a separate card
- Card should have header "📤 Upload Status"
- Platform badges should be in a flex container with gaps
- Refresh button should be styled as secondary button

**Acceptance Criteria:**
- [ ] Credentials not cluttering top of page
- [ ] Separate card with proper header
- [ ] Clean layout with proper spacing
- [ ] Refresh button works correctly

---

## Log Verification

### Backend Logs Should Show:
```
[ConfigService] [INFO] Loading config from disk: /path/to/config.toml
[ConfigService] [INFO] Updating section: settings.tts
[ConfigService] [INFO] Persisting settings.tts to config.toml
[ConfigService] [INFO] Successfully persisted settings.tts to config.toml
[API] [INFO] GET /config - Fetching current config
[API] [INFO] PATCH /config - Updating config section: settings.tts
[API] [INFO] Config updated and persisted successfully
```

### Frontend Logs Should Show:
```
[Hook] [INFO] [saveConfig] Saving section: tts
[API] [DEBUG] POST /config/tts {voice_choice: "googletranslate", ...}
[API] [DEBUG] Section update response: {success: true, ...}
[Hook] [INFO] [saveConfig] Reloading config from backend after save
[API] [DEBUG] GET /config
[Hook] [INFO] [useVideoGeneration] Component mounted, loading config
[Hook] [INFO] [loadConfig] Loading fresh config from backend
[Hook] [DEBUG] [loadConfig] TTS Provider: googletranslate, Background: coffe-booth
```

## Edge Cases to Test

1. **Network Failure**: Disconnect internet, try to save
   - Expected: Error message shown, config not corrupted

2. **Concurrent Updates**: Have two tabs open, save in both
   - Expected: Last save wins, config is valid

3. **Invalid Config**: Manually corrupt config.toml
   - Expected: Graceful error handling, default values

4. **Rapid Changes**: Change config multiple times quickly
   - Expected: All changes persist correctly

## Success Metrics

All acceptance criteria must pass:
- ✅ Config changes persist to config.toml file
- ✅ Video Generator loads fresh config (not stale)
- ✅ Per-section saves work correctly
- ✅ After save, frontend reloads from backend
- ✅ No stale/cached config values
- ✅ Credential status moved to separate section
- ✅ Configuration tab is cleaner
- ✅ All logging shows complete flow
- ✅ Changes apply to video generation

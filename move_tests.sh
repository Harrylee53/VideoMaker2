#!/bin/bash
# Move tests to appropriate locations

# Integration tests (involve multiple components/systems)
mv test_background_downloader_integration.py tests/integration/
mv test_platform_integration_basic.py tests/integration/
mv test_playwright_reuse.py tests/integration/
mv test_tiktok_login_detection.py tests/uploads/
mv test_tiktok_session_flow.py tests/uploads/

# GUI tests
mv test_gui_integration.py tests/gui/
mv test_layout_fix.py tests/gui/
mv test_event_handler.py tests/gui/
mv test_platform_cards.py tests/gui/
mv test_platform_cards_simple.py tests/gui/
mv test_uploads_redesign.py tests/gui/

# Config tests  
mv test_migration.py tests/config/
mv test_piper_config_fix.py tests/config/
mv test_scope_validation.py tests/config/
mv test_syntax_validation.py tests/config/

# Unit tests (TTS, utils, etc.)
mv test_gtts_parallel.py tests/unit/
mv test_piper_integration.py tests/unit/
mv test_piper_validation.py tests/unit/
mv test_piper_validation_complete.py tests/unit/
mv test_piper_windows_path.py tests/unit/

# Upload tests
mv test_manager_logic.py tests/uploads/
mv test_upload_fix.py tests/uploads/
mv test_upload_restart_fix.py tests/uploads/

echo "Tests moved successfully!"

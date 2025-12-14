#!/usr/bin/env python3
"""
Test to verify Piper config persistence fix.

This test simulates the GUI workflow:
1. Load config
2. Set piper_executable directly in config
3. Save config (with widget collection)
4. Verify the value persists
"""

import sys
import tempfile
import shutil
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

def test_modular_config_persistence():
    """Test that piper_executable persists through save in modular mode."""
    print("=" * 60)
    print("TEST: Piper Config Persistence (Modular Mode)")
    print("=" * 60)
    
    # Create a temporary config directory
    with tempfile.TemporaryDirectory() as tmpdir:
        config_dir = Path(tmpdir) / "config"
        config_dir.mkdir()
        
        # Copy template files
        template_dir = Path(__file__).parent / "config" / "templates"
        for template_file in template_dir.glob("*.toml"):
            shutil.copy(template_file, config_dir / template_file.name)
        
        print(f"\n✓ Created test config directory: {config_dir}")
        
        # Load config
        from config.manager import ConfigManager
        
        cm = ConfigManager(str(config_dir))
        config = cm.load()
        
        print(f"✓ Loaded config (modular mode: {cm.is_modular})")
        
        # Check initial piper_executable value
        initial_value = config.get("settings", {}).get("tts", {}).get("piper_executable", "piper")
        print(f"✓ Initial piper_executable: {initial_value}")
        
        # Simulate GUI setting a new value
        test_path = "/path/to/piper.exe"
        if "settings" not in config:
            config["settings"] = {}
        if "tts" not in config["settings"]:
            config["settings"]["tts"] = {}
        config["settings"]["tts"]["piper_executable"] = test_path
        
        print(f"✓ Set piper_executable to: {test_path}")
        
        # Save the TTS module
        import copy
        tts_module_data = copy.deepcopy(config["settings"]["tts"])
        
        print(f"✓ TTS module data: {tts_module_data}")
        
        success = cm.save_module("tts", tts_module_data)
        
        if not success:
            print("❌ FAILED: Could not save TTS module")
            return False
        
        print("✓ Saved TTS module")
        
        # Reload config from disk
        cm2 = ConfigManager(str(config_dir))
        config2 = cm2.load()
        
        print("✓ Reloaded config from disk")
        
        # Verify the value persisted
        saved_value = config2.get("settings", {}).get("tts", {}).get("piper_executable", "piper")
        
        print(f"✓ Read back piper_executable: {saved_value}")
        
        if saved_value == test_path:
            print("\n✅ SUCCESS: piper_executable persisted correctly!")
            return True
        else:
            print(f"\n❌ FAILED: Expected '{test_path}' but got '{saved_value}'")
            return False


def test_legacy_config_persistence():
    """Test that piper_executable persists through save in legacy mode."""
    print("\n" + "=" * 60)
    print("TEST: Piper Config Persistence (Legacy Mode)")
    print("=" * 60)
    
    # Create a temporary config file
    with tempfile.TemporaryDirectory() as tmpdir:
        config_file = Path(tmpdir) / "config.toml"
        
        # Create a minimal legacy config
        import toml
        legacy_config = {
            "settings": {
                "tts": {
                    "voice_choice": "piper",
                    "piper_executable": "piper",
                    "piper_model": "en_US-ryan-high.onnx"
                }
            }
        }
        
        with open(config_file, "w") as f:
            toml.dump(legacy_config, f)
        
        print(f"\n✓ Created test config file: {config_file}")
        
        # Load config
        from config.manager import ConfigManager
        
        cm = ConfigManager(str(config_file))
        config = cm.load()
        
        print(f"✓ Loaded config (modular mode: {cm.is_modular})")
        
        # Check initial piper_executable value
        initial_value = config.get("settings", {}).get("tts", {}).get("piper_executable", "piper")
        print(f"✓ Initial piper_executable: {initial_value}")
        
        # Simulate GUI setting a new value
        test_path = "/path/to/piper.exe"
        config["settings"]["tts"]["piper_executable"] = test_path
        
        print(f"✓ Set piper_executable to: {test_path}")
        
        # Save config
        success = cm.save(config)
        
        if not success:
            print("❌ FAILED: Could not save config")
            return False
        
        print("✓ Saved config")
        
        # Reload config from disk
        cm2 = ConfigManager(str(config_file))
        config2 = cm2.load()
        
        print("✓ Reloaded config from disk")
        
        # Verify the value persisted
        saved_value = config2.get("settings", {}).get("tts", {}).get("piper_executable", "piper")
        
        print(f"✓ Read back piper_executable: {saved_value}")
        
        if saved_value == test_path:
            print("\n✅ SUCCESS: piper_executable persisted correctly!")
            return True
        else:
            print(f"\n❌ FAILED: Expected '{test_path}' but got '{saved_value}'")
            return False


def main():
    """Run all tests."""
    print("\n🔍 PIPER CONFIG PERSISTENCE FIX VERIFICATION")
    print("=" * 60)
    print("This test verifies that piper_executable saves correctly")
    print("and persists through config reload in both modes.")
    print("=" * 60)
    
    results = []
    
    # Test 1: Modular mode
    try:
        results.append(("Modular Mode", test_modular_config_persistence()))
    except Exception as e:
        print(f"\n❌ EXCEPTION in modular test: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Modular Mode", False))
    
    # Test 2: Legacy mode
    try:
        results.append(("Legacy Mode", test_legacy_config_persistence()))
    except Exception as e:
        print(f"\n❌ EXCEPTION in legacy test: {e}")
        import traceback
        traceback.print_exc()
        results.append(("Legacy Mode", False))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    for test_name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name}: {status}")
    
    all_passed = all(passed for _, passed in results)
    
    if all_passed:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print("\n⚠️  Some tests failed!")
        return 1


if __name__ == "__main__":
    sys.exit(main())

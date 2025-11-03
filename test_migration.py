#!/usr/bin/env python3
"""Test script for config migration utility."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.migrate import check_needs_migration, ConfigMigrator

def test_check_migration():
    """Test if migration detection works."""
    print("Testing migration detection...")
    
    needs_migration = check_needs_migration("config.toml", "config")
    print(f"  Needs migration: {needs_migration}")
    
    migrator = ConfigMigrator("config.toml", "config", verbose=True)
    needs, reason = migrator.check_migration_needed()
    print(f"  Reason: {reason}")
    
    return needs_migration

def test_load_config():
    """Test loading legacy config."""
    print("\nTesting config loading...")
    
    migrator = ConfigMigrator("config.toml", "config", verbose=True)
    
    if not Path("config.toml").exists():
        print("  ⚠ config.toml not found, skipping load test")
        return False
    
    config = migrator.load_legacy_config()
    if config:
        print(f"  ✓ Loaded config with {len(config)} top-level keys")
        for key in config.keys():
            print(f"    - {key}")
        return True
    else:
        print("  ✗ Failed to load config")
        return False

def test_split_config():
    """Test config splitting."""
    print("\nTesting config splitting...")
    
    migrator = ConfigMigrator("config.toml", "config", verbose=True)
    
    if not Path("config.toml").exists():
        print("  ⚠ config.toml not found, skipping split test")
        return False
    
    config = migrator.load_legacy_config()
    if not config:
        print("  ✗ Failed to load config")
        return False
    
    templates = migrator.load_template_defaults()
    print(f"  Loaded {len(templates)} templates")
    
    modules = migrator.split_config(config, templates)
    print(f"  ✓ Split config into {len(modules)} modules:")
    for module_key, data in modules.items():
        if data:
            print(f"    - {module_key}: {len(data)} sections")
        else:
            print(f"    - {module_key}: (empty)")
    
    return True

if __name__ == "__main__":
    print("=" * 60)
    print("Config Migration Utility - Test Suite")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Migration Detection", test_check_migration()))
    results.append(("Config Loading", test_load_config()))
    results.append(("Config Splitting", test_split_config()))
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {name}")
    
    # Exit code
    all_passed = all(result for _, result in results)
    sys.exit(0 if all_passed else 1)

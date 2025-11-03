# Config Tests

Automated test suite for the modular configuration system.

## Overview

This test suite provides comprehensive coverage for:
- ConfigManager loading (modular and legacy)
- Config migration from legacy to modular
- Config persistence and updates
- Validation rules
- Mode detection and backward compatibility

## Running Tests

### Install Dependencies

```bash
pip install pytest pytest-cov
```

### Run All Tests

```bash
pytest
```

### Run Specific Test Modules

```bash
# Run config loader tests only
pytest tests/config/test_config_loader.py

# Run migration tests only
pytest tests/config/test_config_migration.py

# Run persistence tests only
pytest tests/config/test_config_persistence.py

# Run update tests only
pytest tests/config/test_config_updates.py

# Run validation tests only
pytest tests/config/test_config_validation.py
```

### Run with Coverage

```bash
pytest --cov=config --cov-report=html
```

This will generate an HTML coverage report in `htmlcov/index.html`.

### Run with Verbose Output

```bash
pytest -v
```

### Run Specific Tests

```bash
# Run a specific test class
pytest tests/config/test_config_loader.py::TestConfigLoaderModular

# Run a specific test method
pytest tests/config/test_config_loader.py::TestConfigLoaderModular::test_load_full_modular_config
```

## Test Structure

```
tests/
├── __init__.py
├── conftest.py                           # Shared fixtures
├── config/
│   ├── __init__.py
│   ├── test_config_loader.py           # Loading tests (modular & legacy)
│   ├── test_config_migration.py        # Migration tests
│   ├── test_config_persistence.py      # Save/restore tests
│   ├── test_config_updates.py          # Update/modify tests
│   └── test_config_validation.py       # Validation rule tests
└── README.md                            # This file
```

## Test Coverage

### test_config_loader.py

- **TestConfigLoaderModular**: Tests for modular config loading
  - Full modular config loading (happy path)
  - Loading with missing module files
  - Getting individual module data
  - Section retrieval by dot-separated path

- **TestConfigLoaderLegacy**: Tests for legacy config loading
  - Legacy config.toml loading (backward compatibility)
  - Minimal legacy config loading
  - Module extraction from legacy config
  - Missing config file handling

- **TestConfigModeDetection**: Auto-detection tests
  - Legacy mode detection
  - Modular mode detection by directory
  - Modular mode detection by files

- **TestConfigDefaults**: Default value handling
  - Empty modular directory loading
  - Partial module loading

- **TestConfigIntegrity**: Data integrity tests
  - Modular-to-unified structure verification
  - All modules accessibility

### test_config_migration.py

- **TestMigrationDetection**: Migration need detection
  - Detection with legacy only
  - Detection when complete
  - Detection with partial migration
  - Detection with no legacy

- **TestMigrationExecution**: Migration process
  - Complete legacy-to-modular migration
  - Migrated data integrity verification
  - Backup creation
  - Migration idempotency

- **TestConfigSplitting**: Config splitting logic
  - App module splitting
  - TTS module splitting
  - Reddit module splitting
  - Video generator module splitting
  - Background module splitting

- **TestTemplateDefaults**: Template default filling
  - Missing settings filled from templates
  - Existing settings preservation

- **TestMigrationVerification**: Migration verification
  - Successful migration verification
  - Incomplete migration detection

- **TestMigrationUtilityFunction**: Utility functions
  - migrate_config() function
  - check_needs_migration() function

### test_config_persistence.py

- **TestConfigPersistence**: Save operations
  - Saving unified config to modular files
  - Module updates only affecting target files
  - Saving multiple modules
  - Restoring modules from backup
  - Legacy mode error handling

### test_config_updates.py

- **TestModuleUpdates**: In-memory module updates
  - App module updates
  - TTS module updates
  - Reddit module updates
  - Background module updates
  - Video generator module updates
  - Isolation of module updates

- **TestLegacyModeUpdates**: Legacy config updates
  - Legacy config updating
  - Backup creation on save

- **TestPartialUpdates**: Partial configuration updates
  - Partial app settings updates
  - Partial Reddit credentials updates

- **TestMultiModuleUpdates**: Multi-module updates
  - Sequential module updates
  - Batch module saves

### test_config_validation.py

- **TestValidationRules**: Validation rule integrity
  - Required fields in app checks
  - Background checks default types
  - TTS numeric ranges
  - Video generator options
  - Reddit required fields
  - Module checks map coverage

## Fixtures

Located in `tests/conftest.py`:

- `temp_dir`: Temporary directory for test files
- `legacy_config_sample`: Sample legacy config dictionary
- `modular_config_sample`: Sample modular config dictionary
- `create_legacy_config_file`: Creates legacy config.toml file
- `create_modular_config_files`: Creates modular config files
- `copy_templates_to_temp`: Copies template files to temp dir
- `minimal_config_sample`: Minimal config with only required fields

## Writing New Tests

When adding new tests:

1. Use the provided fixtures for consistency
2. Test both modular and legacy modes where applicable
3. Use temporary directories to avoid polluting the actual config
4. Clean up after tests (fixtures handle most cleanup automatically)
5. Add docstrings explaining what each test verifies
6. Group related tests in classes

Example:

```python
class TestNewFeature:
    """Tests for new feature."""
    
    def test_feature_works(self, temp_dir, create_modular_config_files):
        """Test that new feature works correctly."""
        config_dir = create_modular_config_files()
        manager = ConfigManager(str(config_dir))
        # Test code here
        assert expected_result
```

## Continuous Integration

Tests are automatically run as part of the CI/CD pipeline. Ensure all tests pass before submitting pull requests.

## Troubleshooting

### Tests Fail with "Module not found"

Make sure you're running pytest from the project root directory:

```bash
cd /path/to/project
pytest
```

### Tests Fail with Permission Errors

Ensure the temp directory has proper permissions. The pytest tmp_path fixture should handle this automatically.

### Tests Take Too Long

Run tests in parallel with pytest-xdist:

```bash
pip install pytest-xdist
pytest -n auto
```

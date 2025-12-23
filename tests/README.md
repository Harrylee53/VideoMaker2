# Reddit Video Maker Bot - Test Suite

Unified testing infrastructure for the Reddit Video Maker Bot.

## Directory Structure

```
tests/
├── README.md                    # This file
├── __init__.py                  # Package marker
├── conftest.py                  # Shared pytest fixtures
├── unit/                        # Unit tests (individual modules)
│   ├── test_gtts_parallel.py
│   ├── test_piper_*.py
│   └── ...
├── integration/                 # Integration tests (multi-component)
│   ├── test_background_downloader_integration.py
│   ├── test_platform_integration_basic.py
│   └── test_playwright_reuse.py
├── config/                      # Configuration tests
│   ├── test_config_loader.py
│   ├── test_config_migration.py
│   ├── test_config_validation.py
│   └── ...
├── gui/                         # GUI component tests
│   ├── test_gui_helpers.py
│   ├── test_platform_toggle.py
│   ├── test_layout_fix.py
│   └── ...
├── uploads/                     # Upload adapter tests
│   ├── test_manager.py
│   ├── test_youtube_adapter.py
│   ├── test_tiktok_adapter.py
│   ├── test_facebook_adapter.py
│   ├── test_instagram_adapter.py
│   ├── test_credential_flows.py
│   └── ...
└── utils/                       # Utility module tests
    └── test_background_downloader.py
```

## Running Tests

### Run All Tests
```bash
pytest tests/
```

### Run Specific Test Directory
```bash
pytest tests/unit/          # Unit tests only
pytest tests/integration/   # Integration tests only
pytest tests/config/        # Config tests only
pytest tests/uploads/       # Upload tests only
pytest tests/gui/           # GUI tests only
```

### Run Specific Test File
```bash
pytest tests/config/test_config_migration.py
```

### Run with Verbose Output
```bash
pytest tests/ -v
```

### Run with Coverage
```bash
pytest tests/ --cov=. --cov-report=html
```

## Test Categories

### Unit Tests (`tests/unit/`)
Tests for individual modules and functions in isolation.

**Examples:**
- TTS engine tests
- Piper voice manager tests
- Individual utility function tests

**Characteristics:**
- Fast execution
- No external dependencies
- Mock external services
- Test single units of code

### Integration Tests (`tests/integration/`)
Tests that verify multiple components working together.

**Examples:**
- Background downloader with real file operations
- Platform integration workflows
- Playwright browser automation

**Characteristics:**
- May be slower
- Test component interactions
- May require external resources
- Verify end-to-end workflows

### Config Tests (`tests/config/`)
Tests for configuration management, validation, and migration.

**Examples:**
- Config loading/saving
- Modular config migration
- Config validation
- Schema compliance

### GUI Tests (`tests/gui/`)
Tests for GUI components and interactions.

**Examples:**
- Widget creation and layout
- Event handlers
- Platform toggle functionality
- Upload tab interactions

**Note:** Some GUI tests may require display environment or use mocking.

### Upload Tests (`tests/uploads/`)
Tests for upload adapters, credential flows, and upload management.

**Examples:**
- Upload adapter functionality
- Credential automation flows
- Upload manager orchestration
- Platform-specific features

### Utils Tests (`tests/utils/`)
Tests for utility modules.

**Examples:**
- Background downloader
- Video validator
- Helper functions

## Test Fixtures

Shared fixtures are defined in:
- `tests/conftest.py` - Global fixtures
- `tests/uploads/conftest.py` - Upload-specific fixtures
- Other `conftest.py` files in subdirectories

## Running Tests from GUI

The GUI includes a comprehensive Diagnostics tab with:
- **Run Tests** button - Execute full test suite
- **Run All (Diagnostics + Tests)** - Run diagnostics and tests
- Results display with pass/fail/skip counts
- Export results to timestamped TXT file
- Copy results to clipboard

## Test Development Guidelines

### Writing New Tests

1. **Choose the right directory:**
   - Unit tests → `tests/unit/`
   - Integration tests → `tests/integration/`
   - Config tests → `tests/config/`
   - GUI tests → `tests/gui/`
   - Upload tests → `tests/uploads/`
   - Utility tests → `tests/utils/`

2. **Follow naming convention:**
   - Filename: `test_<module_name>.py`
   - Test functions: `test_<functionality>()`
   - Test classes: `Test<Component>`

3. **Use fixtures:**
   - Leverage shared fixtures from `conftest.py`
   - Create custom fixtures as needed
   - Use `@pytest.fixture` decorator

4. **Mock external dependencies:**
   - Mock API calls
   - Mock file I/O when appropriate
   - Use `unittest.mock` or `pytest-mock`

5. **Document tests:**
   - Add docstrings to test functions
   - Explain what is being tested
   - Document any setup requirements

### Example Test Structure

```python
import pytest
from unittest.mock import Mock, patch

def test_feature_basic_functionality():
    """Test basic functionality of feature X."""
    # Arrange
    input_data = {"key": "value"}
    
    # Act
    result = process_data(input_data)
    
    # Assert
    assert result == expected_output
    assert result.status == "success"

@pytest.fixture
def mock_config():
    """Fixture providing mock configuration."""
    return {
        "setting1": "value1",
        "setting2": "value2"
    }

def test_with_fixture(mock_config):
    """Test using shared fixture."""
    processor = DataProcessor(mock_config)
    assert processor.config == mock_config
```

## Continuous Integration

Tests are automatically run in CI/CD pipelines on:
- Push to main branch
- Pull requests
- Scheduled nightly runs

## Troubleshooting

### Tests Not Found
- Ensure `__init__.py` exists in test directories
- Check pytest configuration in `pytest.ini`
- Verify test file names start with `test_`

### Import Errors
- Check that project root is in Python path
- Verify all dependencies are installed
- Check for circular imports

### Fixture Not Found
- Ensure fixture is defined in accessible `conftest.py`
- Check fixture scope (function, class, module, session)
- Verify fixture name spelling

## Additional Resources

- [Pytest Documentation](https://docs.pytest.org/)
- [Python unittest.mock](https://docs.python.org/3/library/unittest.mock.html)
- [Test-Driven Development Guide](https://www.obeythetestinggoat.com/)

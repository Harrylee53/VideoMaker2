# Test Organization Standard

**AUTHORITATIVE STANDARD - ENFORCED BY CTO PLANNING AGENT**

This document defines the official test organization structure that ALL tests in the Reddit Video Maker Bot project MUST follow. The CTO planning agent will actively reference and enforce this standard when reviewing test-related tasks.

## Table of Contents
- [Test Folder Structure](#test-folder-structure)
- [Test Categories](#test-categories)
- [Enforced Rules](#enforced-rules)
- [CTO Planning Agent Enforcement Standards](#cto-planning-agent-enforcement-standards)

---

## Test Folder Structure

```
tests/
├── __init__.py                          # Root test package marker
├── conftest.py                          # Shared pytest fixtures and configuration
├── ORGANIZATION.md                      # This document - AUTHORITATIVE STANDARD
├── KNOWN_ISSUES.md                      # Known test issues and workarounds
│
├── config/                              # Configuration-related tests
│   ├── __init__.py                      # REQUIRED - test discovery depends on this
│   ├── test_config_loader.py
│   ├── test_config_migration.py
│   ├── test_config_validation.py
│   ├── test_config_persistence.py
│   └── ... (all config tests)
│
├── gui/                                 # GUI/UI tests
│   ├── __init__.py                      # REQUIRED - test discovery depends on this
│   ├── test_event_handler.py
│   ├── test_gui_helpers.py
│   ├── test_platform_cards.py
│   ├── test_platform_toggle.py
│   ├── test_uploads_tab.py
│   └── ... (all GUI tests)
│
├── unit/                                # Unit tests for utilities and helpers
│   ├── __init__.py                      # REQUIRED - test discovery depends on this
│   ├── test_piper_integration.py
│   ├── test_piper_validation.py
│   ├── test_piper_windows_path.py
│   └── ... (all unit tests)
│
├── uploads/                             # Upload functionality tests
│   ├── __init__.py                      # REQUIRED - test discovery depends on this
│   ├── conftest.py                      # Upload-specific fixtures
│   ├── test_manager.py
│   ├── test_base_adapter.py
│   ├── test_tiktok_adapter.py
│   ├── test_youtube_adapter.py
│   ├── test_facebook_adapter.py
│   ├── test_instagram_adapter.py
│   ├── test_credential_flows.py
│   └── ... (all upload tests)
│
├── integration/                         # Integration tests (component interaction)
│   ├── __init__.py                      # REQUIRED - test discovery depends on this
│   ├── test_platform_integration.py
│   ├── test_background_downloader_integration.py
│   └── ... (all integration tests)
│
└── utils/                               # Utility/helper function tests
    ├── __init__.py                      # REQUIRED - test discovery depends on this
    ├── test_background_downloader.py
    └── ... (all utility tests)
```

---

## Test Categories

### config/ - Configuration Tests
**Purpose:** Tests for configuration loading, validation, migration, and schema changes

**What goes here:**
- Config file loading and parsing
- Config validation logic
- Schema migration tests
- Config persistence and updates
- Default value handling
- Scope validation
- Syntax validation

**Examples:**
- `test_config_loader.py` - Tests loading config from files
- `test_config_migration.py` - Tests migrating config between versions
- `test_config_validation.py` - Tests config schema validation
- `test_upload_config.py` - Tests upload-specific config handling

---

### gui/ - GUI/UI Tests
**Purpose:** Tests for GUI components, UI interactions, dialogs, and tabs

**What goes here:**
- Widget creation and layout tests
- Event handler tests
- Button and interaction tests
- Platform card and toggle tests
- Upload tab tests
- GUI helper function tests
- Layout fix verification tests

**Examples:**
- `test_event_handler.py` - Tests GUI event handling
- `test_gui_helpers.py` - Tests GUI utility functions
- `test_platform_cards.py` - Tests platform card widgets
- `test_platform_toggle.py` - Tests platform toggle functionality
- `test_uploads_tab.py` - Tests uploads tab behavior

**Note:** Some GUI tests may require a display environment or use mocking for UI components.

---

### unit/ - Unit Tests
**Purpose:** Unit tests for individual functions, utilities, and helpers (no external dependencies)

**What goes here:**
- TTS engine tests
- Piper voice manager tests
- Individual utility function tests
- Tests that mock all external dependencies
- Pure function logic tests

**Examples:**
- `test_piper_integration.py` - Tests Piper TTS integration
- `test_piper_validation.py` - Tests Piper validation logic
- `test_piper_windows_path.py` - Tests Windows-specific path handling

**Characteristics:**
- Fast execution
- No external dependencies
- All external services mocked
- Test single units of code in isolation

---

### uploads/ - Upload Functionality Tests
**Purpose:** Tests for upload adapters, platform-specific upload logic, and credential flows

**What goes here:**
- Upload adapter tests (TikTok, YouTube, Facebook, Instagram)
- Credential management tests
- Upload manager logic tests
- Upload restart and retry logic
- Session flow tests
- Upload model tests
- Platform-specific upload features

**Examples:**
- `test_tiktok_adapter.py` - Tests TikTok upload adapter
- `test_youtube_adapter.py` - Tests YouTube upload adapter
- `test_credential_flows.py` - Tests credential authentication flows
- `test_manager.py` - Tests upload manager orchestration
- `test_tiktok_login_detection.py` - Tests TikTok login detection logic

---

### integration/ - Integration Tests
**Purpose:** Tests that verify components work together (workflows, multi-step processes)

**What goes here:**
- Multi-component workflow tests
- End-to-end platform integration tests
- Background downloader integration tests
- Playwright browser automation tests
- Cross-module interaction tests

**Examples:**
- `test_platform_integration.py` - Tests platform integration workflows
- `test_background_downloader_integration.py` - Tests downloader with real file operations
- `test_playwright_reuse.py` - Tests browser automation integration

**Characteristics:**
- May be slower than unit tests
- Test component interactions
- May require external resources
- Verify end-to-end workflows

---

### utils/ - Utility Tests
**Purpose:** Tests for utility libraries and helper modules

**What goes here:**
- Background downloader tests
- Video validator tests
- Helper function tests
- Utility library tests

**Examples:**
- `test_background_downloader.py` - Tests background downloader utility

---

## Enforced Rules

### Rule 1: All New Test Files MUST Go in the Appropriate Subdirectory
**MANDATORY:** Tests MUST be placed in the correct subdirectory based on their category:
- `config/` for configuration tests
- `gui/` for GUI/UI tests
- `unit/` for unit tests
- `uploads/` for upload functionality tests
- `integration/` for integration tests
- `utils/` for utility tests

**VIOLATION:** Tests at the `tests/` root level are NOT PERMITTED without explicit CTO approval.

**CTO Enforcement:** The CTO will reject test tasks that don't specify the correct subdirectory.

---

### Rule 2: Every Test Subdirectory MUST Have `__init__.py`
**CRITICAL:** `__init__.py` files are REQUIRED for pytest to discover tests in subdirectories.

**Why this matters:**
- Without `__init__.py`, pytest treats directories as plain folders, not Python packages
- Test discovery will completely skip subdirectories without `__init__.py`
- This leads to tests not being discovered, run, or shown in diagnostics

**Requirements:**
- Every test subdirectory MUST have an `__init__.py` file
- Creating a new test subdirectory requires creating its `__init__.py`
- `__init__.py` can be empty or contain a docstring (e.g., `"""GUI tests package."""`)

**CTO Enforcement:** The CTO will verify this when reviewing new test tasks.

---

### Rule 3: Consistent Test File Naming
**MANDATORY:** Use `test_*.py` format (NOT `*_test.py`).

**Correct:**
- `test_tiktok_adapter.py`
- `test_gui_helpers.py`
- `test_config_migration.py`

**Incorrect:**
- `tiktok_adapter_test.py`
- `gui_helpers_test.py`
- `config_migration_test.py`

**CTO Enforcement:** The CTO will check naming compliance and reject incorrectly named test files.

---

### Rule 4: Test Organization by Feature
**MANDATORY:** Group related tests in classes with clear naming.

**Guidelines:**
- Use descriptive test class names: `TestTikTokLogin`, `TestInstagramAuth`, `TestConfigLoader`
- One feature/component per test file when possible
- Keep tests focused on a single area of functionality

**Example:**
```python
class TestTikTokLogin:
    def test_successful_login(self):
        """Test successful TikTok login flow."""
        ...

    def test_invalid_credentials(self):
        """Test TikTok login with invalid credentials."""
        ...
```

**CTO Enforcement:** The CTO will suggest refactoring if tests are scattered or poorly organized.

---

### Rule 5: Fixture Organization
**MANDATORY:** Place fixtures in the appropriate location based on scope.

**Guidelines:**
- Global fixtures (used across multiple test categories) → `tests/conftest.py`
- Subdirectory-specific fixtures → `tests/SUBDIR/conftest.py`
- Keep fixtures close to where they're used

**Examples:**
- Mock fixtures used in `config/` tests → `tests/config/conftest.py`
- Upload adapter fixtures used in `uploads/` tests → `tests/uploads/conftest.py`
- Common test utilities → `tests/conftest.py`

**CTO Enforcement:** The CTO will review fixture placement and request reorganization if needed.

---

## CTO Planning Agent Enforcement Standards

### How I Will Review Test-Related Tasks

When reviewing test-related tasks, I will:

- [ ] **Check subdirectory placement:** Verify that all proposed tests go in the correct subdirectory per ORGANIZATION.md
- [ ] **Verify `__init__.py` presence:** Ensure that required subdirectories have `__init__.py` files
- [ ] **Reject root-level tests:** Reject test tasks that don't specify a subdirectory or propose root-level tests
- [ ] **Request corrections:** Request corrections before approving test tasks that violate the standard
- [ ] **Cite this document:** Reference ORGANIZATION.md when enforcing the standard (e.g., "per tests/ORGANIZATION.md Rule 2...")

### How I Will Plan New Test Infrastructure Tasks

When planning new test infrastructure tasks, I will:

- [ ] **Reference this document:** Consult ORGANIZATION.md for guidance
- [ ] **Ensure `__init__.py` files:** Verify all subdirectories have proper `__init__.py` files
- [ ] **Verify test discovery:** Ensure test discovery includes all organized tests
- [ ] **Update ORGANIZATION.md:** Update this document if test structure changes

### Test Tasks I Will NOT Approve

I will NOT approve test tasks that:

- [ ] **Scatter tests randomly:** Place tests without clear organization or thought
- [ ] **Create subdirectories without `__init__.py`:** Create new test subdirectories without the required package marker
- [ ] **Mix test types inappropriately:** Mix different test types in one directory without justification
- [ ] **Use inconsistent naming:** Use naming conventions that don't follow `test_*.py` format
- [ ] **Place tests at root level:** Create test files directly in `tests/` without subdirectory organization

### Enforcement Examples

**Example 1: Incorrect Task Request**
> "Create a test for the new TikTok upload feature."

**CTO Response:**
"Rejected. Please specify which subdirectory this test should go in. Based on ORGANIZATION.md, TikTok upload feature tests should go in `tests/uploads/`. Also ensure `tests/uploads/__init__.py` exists (it should already be there)."

**Example 2: Missing __init__.py**
> "Create a new test subdirectory `tests/performance/` and add performance tests."

**CTO Response:**
"Rejected. Creating a new test subdirectory requires creating `tests/performance/__init__.py`. Please include the creation of this file in the task. Also, verify that performance tests are appropriate here or if they should go in `tests/unit/` or `tests/integration/`."

**Example 3: Incorrect Naming**
> "Create `youtube_test_adapter.py` in `tests/uploads/`."

**CTO Response:**
"Rejected. Per ORGANIZATION.md Rule 3, test files must use `test_*.py` format, not `*_test.py`. Please rename to `test_youtube_adapter.py`."

---

## Why __init__.py Files Are Critical

### The Test Discovery Problem

Pytest discovers tests in Python packages. A Python package requires an `__init__.py` file to be recognized as such.

**Without `__init__.py`:**
- Pytest treats the directory as a plain folder
- Test discovery skips the directory entirely
- Tests in that directory are NOT discovered, run, or shown in diagnostics
- This is why only ~8 tests were discovered instead of 50+

**With `__init__.py`:**
- Pytest treats the directory as a Python package
- Test discovery scans the directory for test files
- All tests are discovered and included in test runs
- All tests show up in the diagnostics tab

### The Impact

Before fixing `__init__.py` files:
- **Discovered:** ~8 tests
- **Missing:** 40+ tests in `gui/`, `utils/`, and other subdirectories
- **Result:** Incomplete test coverage, hidden failures

After fixing `__init__.py` files:
- **Discovered:** 50+ tests
- **Missing:** None
- **Result:** Complete test coverage, all tests run, full visibility

### The Fix

The fix is simple but critical:
```bash
tests/gui/__init__.py          # Created - enables GUI test discovery
tests/utils/__init__.py        # Created - enables utils test discovery
tests/config/__init__.py       # Already exists
tests/unit/__init__.py         # Already exists
tests/uploads/__init__.py      # Already exists
tests/integration/__init__.py  # Already exists
```

Every subdirectory MUST have `__init__.py` for test discovery to work correctly.

---

## Quick Reference

| Subdirectory | Purpose | __init__.py Required? |
|-------------|---------|---------------------|
| `tests/config/` | Configuration tests | ✅ YES |
| `tests/gui/` | GUI/UI tests | ✅ YES |
| `tests/unit/` | Unit tests | ✅ YES |
| `tests/uploads/` | Upload functionality tests | ✅ YES |
| `tests/integration/` | Integration tests | ✅ YES |
| `tests/utils/` | Utility tests | ✅ YES |

---

## Summary

This ORGANIZATION.md document is the **authoritative standard** for test organization in the Reddit Video Maker Bot project. The CTO planning agent will actively enforce these rules to maintain:

1. **Complete test discovery** - All tests are discovered and run
2. **Clear organization** - Tests are easy to find and understand
3. **Consistency** - All tests follow the same patterns
4. **Maintainability** - New tests can be added without confusion

**Any deviation from this standard requires explicit CTO approval.**

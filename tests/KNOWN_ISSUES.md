# Known Test Issues

## Collection Errors

Some test files have import errors that prevent them from being collected:

1. **tests/test_platform_status.py** - ImportError during collection
2. **tests/integration/test_playwright_reuse.py** - ImportError during collection

These files need to be fixed to resolve their import dependencies before they can run.

## Workaround

To run tests excluding the problematic files:

```bash
# Run all tests except the problematic ones
pytest tests/ --ignore=tests/test_platform_status.py --ignore=tests/integration/test_playwright_reuse.py

# Or run specific test directories
pytest tests/config/      # Config tests (99 tests)
pytest tests/unit/        # Unit tests
pytest tests/uploads/     # Upload tests
pytest tests/gui/         # GUI tests
```

## Test Categories Status

- ✅ **Config Tests** (tests/config/) - 99 tests, 96 passing, 3 failing
- ⚠️ **Unit Tests** (tests/unit/) - Need verification
- ⚠️ **Integration Tests** (tests/integration/) - Has collection errors
- ⚠️ **Upload Tests** (tests/uploads/) - Need verification
- ⚠️ **GUI Tests** (tests/gui/) - Need verification
- ⚠️ **Platform Tests** (tests/test_platform_*.py) - Has collection errors

## Recommendations

1. Fix import errors in problematic test files
2. Review and update test dependencies
3. Ensure all required modules are importable
4. Consider adding pytest markers to skip tests requiring specific dependencies

# Diagnostics and Testing Infrastructure

Comprehensive diagnostics and testing system for the Reddit Video Maker Bot.

## Overview

This module provides a unified infrastructure for:
- **Comprehensive diagnostics scanning** - Health checks across all project components
- **Test suite execution** - Programmatic test running with structured results
- **Report generation** - Human-readable reports with export capabilities
- **GUI integration** - Full integration with the Diagnostics tab

## Modules

### `scanner.py` - Comprehensive Diagnostics Scanner

Performs extensive health checks across the entire project.

**Checks performed (15+):**
1. **System Checks**
   - Python version compatibility
   - FFmpeg availability and version
   - MoviePy availability

2. **Dependency Checks**
   - Core Python dependencies (toml, PIL, requests, etc.)
   - TTS engine dependencies (gtts, boto3, elevenlabs, etc.)

3. **Configuration Checks**
   - Config file validity (TOML parsing)
   - Config schema compliance
   - Modular vs legacy config detection

4. **File System Checks**
   - Required directories exist
   - Directory write permissions
   - Critical path validation

5. **Asset Checks**
   - Background video files
   - Background audio files
   - Font files
   - Asset integrity

6. **Secrets Checks**
   - Secrets directory exists
   - Proper file permissions
   - Credential file presence

7. **TTS Engine Checks**
   - Configured TTS provider
   - TTS dependencies available

8. **Upload Adapter Checks**
   - Upload module imports
   - Adapter availability

9. **Module Import Checks**
   - Core project modules importable
   - No circular dependencies

10. **External API Checks**
    - Reddit API credentials configured
    - API connectivity (when applicable)

11. **Disk Space Checks**
    - Available disk space
    - Space warnings/alerts

**Usage:**
```python
from diagnostics.scanner import ComprehensiveDiagnosticsScanner

scanner = ComprehensiveDiagnosticsScanner()
results = scanner.run_all_checks()

summary = scanner.get_summary()
print(f"Passed: {summary['PASS']}, Warnings: {summary['WARNING']}, Failed: {summary['FAIL']}")
```

### `test_runner.py` - Test Suite Runner

Programmatically discovers and runs tests using pytest.

**Features:**
- Run all tests or specific subdirectories
- Capture test output and results
- Parse pytest JSON reports
- Structured result format
- Timeout protection (5 minutes)

**Usage:**
```python
from diagnostics.test_runner import TestSuiteRunner

runner = TestSuiteRunner()

# Run all tests
results = runner.run_tests()

# Run specific test directory
results = runner.run_unit_tests()
results = runner.run_integration_tests()
results = runner.run_config_tests()

# Access results
summary = results['summary']
print(f"Tests: {summary['total']}, Passed: {summary['passed']}, Failed: {summary['failed']}")
```

### `reporter.py` - Report Generation System

Formats diagnostics and test results into human-readable reports.

**Features:**
- Comprehensive report generation
- Brief summary generation (10-15 lines)
- Export to timestamped TXT files
- Copy to system clipboard
- Color-coded output
- Actionable recommendations

**Report sections:**
1. **Summary** - Overall statistics and health status
2. **Detailed Diagnostics** - Results grouped by category
3. **Detailed Test Results** - Failed tests with error messages
4. **Recommendations** - Actionable next steps

**Usage:**
```python
from diagnostics.reporter import DiagnosticsReporter

reporter = DiagnosticsReporter()

# Generate full report
report = reporter.generate_report(diagnostics_results, test_results)

# Generate brief summary
summary = reporter.generate_brief_summary(diagnostics_results, test_results)

# Export to file
output_path = reporter.export_to_file(report)

# Copy to clipboard
success = reporter.copy_to_clipboard(report)
```

### `orchestrator.py` - Main Orchestration

Coordinates scanner, test runner, and reporter for complete workflows.

**Workflows:**
1. **Full Diagnostics** - Run diagnostics checks only
2. **Tests Only** - Run test suite only
3. **Full Workflow** - Run both diagnostics and tests

**Usage:**
```python
from diagnostics.orchestrator import DiagnosticsOrchestrator

orchestrator = DiagnosticsOrchestrator()

# Run full workflow (diagnostics + tests)
results = orchestrator.run_all()

# Access components
diagnostics_results = results['diagnostics_results']
test_results = results['test_results']
report = results['report']
brief_summary = results['brief_summary']

# Export report
output_path = orchestrator.export_report(report)

# Copy to clipboard
success = orchestrator.copy_to_clipboard(report)
```

## GUI Integration

The Diagnostics tab in `GUInew_optimized.py` provides full GUI access to the diagnostics system.

**Features:**
- **Run Full Diagnostics** - Execute comprehensive system checks
- **Run Tests** - Execute full test suite
- **Run All** - Execute both diagnostics and tests
- **Validate Background Videos** - Check video asset integrity
- **Export to TXT** - Save report with timestamp
- **Copy to Clipboard** - Copy report to system clipboard
- **Clear Results** - Clear display area
- **Last Run Timestamp** - Track when diagnostics were last run
- **Color-coded Output** - Visual indication of status
  - Green (✓) - Pass
  - Orange (⚠) - Warning
  - Red (✗) - Fail
  - Blue (ℹ) - Info

**Threading:**
All diagnostic operations run in background threads to keep the GUI responsive.

## Command-Line Usage

### Run Diagnostics Only
```bash
python -m diagnostics.scanner
```

### Run Tests Only
```bash
python -m diagnostics.test_runner
```

### Run Full Workflow
```bash
python -m diagnostics.orchestrator
```

## Report Example

```
================================================================================
REDDIT VIDEO MAKER BOT - DIAGNOSTICS & TEST REPORT
================================================================================
Generated: 2024-12-23 15:30:45

────────────────────────────────────────────────────────────────────────────────
SUMMARY
────────────────────────────────────────────────────────────────────────────────

Diagnostics Checks:
  Total Checks:    25
  ✓ Passed:        20 (80%)
  ⚠ Warnings:      3 (12%)
  ✗ Failed:        2 (8%)
  Status:          ⚠️  FAIR - Some issues detected

Test Suite Results:
  Total Tests:     45
  ✓ Passed:        42
  ✗ Failed:        2
  ⊘ Skipped:       1
  Duration:        12.34s
  Status:          ⚠️  MOSTLY PASSING (93%)

────────────────────────────────────────────────────────────────────────────────
DETAILED DIAGNOSTICS RESULTS
────────────────────────────────────────────────────────────────────────────────

[System]

  ✓ Python Version
     Python 3.10.12 (recommended version)
     version: 3.10.12

  ✓ Disk Space
     5.2 GB available (sufficient)
     free_gb: 5.2
     total_gb: 50.0

[Dependencies]

  ✓ FFmpeg
     FFmpeg 4.4.2 installed
     version: 4.4.2

  ✗ Module: praw
     praw not installed

[Config]

  ✓ Config Files
     Modular config found (7 modules)
     modules: ['App.toml', 'TTSConfig.toml', ...]

...

────────────────────────────────────────────────────────────────────────────────
RECOMMENDATIONS
────────────────────────────────────────────────────────────────────────────────

CRITICAL ISSUES:
  • Fix Module: praw: praw not installed
  • Fix Reddit API: Reddit API credentials not configured

WARNINGS:
  • Background Audio: No background audio files found
  • TTS Engines: ElevenLabs dependencies not fully installed

NEXT STEPS:
  1. Address critical failures first
  2. Review and resolve warnings
  3. Fix failing tests
  4. Re-run diagnostics to verify fixes

================================================================================
END OF REPORT
================================================================================
```

## Extending the System

### Adding New Diagnostics Checks

Add new check methods to `ComprehensiveDiagnosticsScanner`:

```python
def check_my_feature(self):
    """Check my custom feature."""
    try:
        # Perform check
        result = verify_feature()
        
        if result:
            self.add_result("My Category", "Feature Check", "PASS",
                          "Feature is working correctly")
        else:
            self.add_result("My Category", "Feature Check", "FAIL",
                          "Feature is not working")
    except Exception as e:
        self.add_result("My Category", "Feature Check", "FAIL",
                      f"Feature check error: {e}")
```

Then call it in `run_all_checks()`:
```python
def run_all_checks(self):
    # ... existing checks ...
    self.check_my_feature()
    # ...
```

### Adding Custom Report Sections

Extend `DiagnosticsReporter` with custom formatting:

```python
def _generate_custom_section(self, data):
    """Generate custom report section."""
    lines = []
    lines.append("─" * 80)
    lines.append("MY CUSTOM SECTION")
    lines.append("─" * 80)
    # Add custom formatting logic
    return lines
```

## Best Practices

1. **Run diagnostics regularly** - Before major releases or after configuration changes
2. **Export reports** - Keep historical records of system health
3. **Address failures first** - Prioritize FAIL status over WARNING
4. **Review recommendations** - Follow actionable guidance provided
5. **Run tests after changes** - Verify changes don't break functionality
6. **Monitor trends** - Track improvement or degradation over time

## Troubleshooting

### Diagnostics Not Running
- Check `diagnostics/` directory exists
- Verify all module files present
- Check Python path includes project root

### Import Errors
- Install missing dependencies: `pip install -r requirements.txt`
- Check virtual environment is activated
- Verify Python version compatibility (3.10+)

### Test Runner Issues
- Ensure pytest is installed: `pip install pytest pytest-json-report`
- Check tests directory structure
- Verify test files start with `test_`

### Report Generation Failures
- Check write permissions on project directory
- Verify clipboard access (for copy feature)
- Check disk space for file exports

## Dependencies

Required packages:
- `pytest` - Test execution
- `pytest-json-report` - Structured test results
- Standard library modules (no additional dependencies for core functionality)

Optional (for clipboard):
- `pyperclip` - Cross-platform clipboard support
- `tkinter` - Fallback clipboard support (usually included with Python)

## License

Part of the Reddit Video Maker Bot project.

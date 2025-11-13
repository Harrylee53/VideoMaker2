# Testing Multi-Platform Upload Features

This document describes the automated testing setup for the multi-platform upload features.

## GitHub Actions Workflow

The project includes a comprehensive GitHub Actions workflow (`.github/workflows/test-upload-features.yml`) that runs automated tests for upload-related functionality.

### Workflow Triggers

The workflow runs on:
- **Push** to main, master, or develop branches when upload-related files change
- **Pull Requests** to main or master branches when upload-related files change

**Triggered paths:**
- `uploads/**` - Upload adapters and manager
- `config/**` - Configuration files and migration
- `tests/**` - Test files
- `requirements.txt` - Dependencies
- `.github/workflows/**` - Workflow files

### Test Jobs

#### 1. Upload Configuration Tests
- **File**: `tests/config/test_upload_config.py`
- **Focus**: Upload configuration validation and loading
- **Coverage**: Configuration module

#### 2. Config Migration Tests
- **File**: `tests/config/test_config_migration.py::TestUploadModuleMigration`
- **Focus**: Upload module creation during config migration
- **Coverage**: Configuration migration

#### 3. Platform Renderer Tests
- **File**: `tests/test_platform_renderer.py::TestPlatformOutputSpecifications`
- **Focus**: Platform-specific output specifications and rendering
- **Coverage**: Video creation module
- **Requirements**: FFmpeg system dependency

#### 4. Upload Workflow Integration Tests
- **File**: `tests/test_upload_workflow_integration.py`
- **Focus**: End-to-end upload workflow functionality
- **Coverage**: Uploads module

#### 5. Upload Retry Logic Tests
- **File**: `tests/test_upload_workflow_integration.py::TestUploadRetryLogicAndStatusLogging`
- **Focus**: Retry logic and status logging with mocked adapters
- **Coverage**: Uploads module

#### 6. Upload Adapter Tests
- **Directory**: `tests/uploads/`
- **Focus**: Individual platform adapter functionality
- **Coverage**: Uploads module

### Coverage Reporting

All test jobs generate coverage reports that are:
1. Combined into a single coverage report
2. Uploaded to Codecov for tracking
3. Tagged with `upload-features` flag

### Running Tests Locally

#### Prerequisites
```bash
# Install dependencies
pip install -r requirements.txt
pip install pytest pytest-cov pytest-mock

# Install FFmpeg for renderer tests (Ubuntu/Debian)
sudo apt-get install ffmpeg

# Install FFmpeg for renderer tests (macOS)
brew install ffmpeg

# Install FFmpeg for renderer tests (Windows)
# Download from https://ffmpeg.org/download.html
```

#### Running Specific Test Suites

```bash
# Upload configuration tests
pytest tests/config/test_upload_config.py -v

# Config migration tests (upload module)
pytest tests/config/test_config_migration.py::TestUploadModuleMigration -v

# Platform renderer tests
pytest tests/test_platform_renderer.py::TestPlatformOutputSpecifications -v

# Upload workflow integration tests
pytest tests/test_upload_workflow_integration.py -v

# Upload retry logic tests
pytest tests/test_upload_workflow_integration.py::TestUploadRetryLogicAndStatusLogging -v

# Upload adapter tests
pytest tests/uploads/ -v

# Run all upload-related tests with coverage
pytest tests/config/test_upload_config.py \
       tests/config/test_config_migration.py::TestUploadModuleMigration \
       tests/test_platform_renderer.py::TestPlatformOutputSpecifications \
       tests/test_upload_workflow_integration.py \
       tests/uploads/ \
       --cov=uploads --cov=config --cov=video_creation \
       --cov-report=html --cov-report=term
```

### Test Categories

#### Configuration Tests
- ✅ Upload module structure validation
- ✅ Platform-specific settings validation
- ✅ Default value verification
- ✅ Helper function testing

#### Migration Tests
- ✅ Upload module creation during migration
- ✅ Legacy upload settings preservation
- ✅ Backup file creation
- ✅ Default value filling

#### Renderer Tests
- ✅ YouTube output specifications (1920x1080, 16:9)
- ✅ TikTok output specifications (1080x1920, 9:16)
- ✅ Instagram output specifications (1080x1350, 4:5)
- ✅ Facebook output specifications (1080x1920, 9:16)
- ✅ Video codec compatibility (H.264)
- ✅ Audio codec compatibility (AAC/MP3)
- ✅ Aspect ratio conversion

#### Workflow Integration Tests
- ✅ Metadata extraction from Reddit objects
- ✅ Job creation and queuing
- ✅ Platform filtering and overrides
- ✅ Schedule timestamp derivation
- ✅ Event callbacks and history persistence

#### Retry Logic Tests
- ✅ Network failure retry behavior (exponential backoff)
- ✅ Authentication failure handling (no retry)
- ✅ Quota error handling (no retry)
- ✅ Validation error handling (no retry)
- ✅ Progress event emission
- ✅ Concurrent upload status logging

#### Adapter Tests
- ✅ YouTube adapter functionality
- ✅ TikTok adapter functionality
- ✅ Instagram adapter functionality
- ✅ Facebook adapter functionality
- ✅ Base adapter common functionality

### Manual Testing Steps

For comprehensive testing, run these manual steps:

#### 1. Configuration Setup
```bash
# Create secrets directory
mkdir -p secrets
chmod 700 secrets

# Create test secrets
echo "test_youtube_key" > secrets/youtube_api_key.txt
echo "test_tiktok_session" > secrets/tiktok_session.txt
echo "test_instagram_token" > secrets/instagram_auth_token.txt
echo "test_facebook_token" > secrets/facebook_access_token.txt
chmod 600 secrets/*
```

#### 2. Migration Testing
```bash
# Create legacy config with upload settings
cat > config.toml << EOF
[uploads]
[uploads.youtube]
enabled = true
visibility = "public"

[uploads.tiktok]
enabled = false
EOF

# Run migration
python -m config.migrate --verbose

# Verify UploadConfig.toml was created
ls -la config/UploadConfig.toml
cat config/UploadConfig.toml
```

#### 3. Upload Workflow Testing
```bash
# Enable uploads in config
python -c "
from utils.settings import get_upload_settings
config = get_upload_settings()
config['youtube']['enabled'] = True
config['tiktok']['enabled'] = True
print('Upload platforms configured')
"

# Test workflow initialization
python -c "
from uploads.workflow import UploadWorkflow
workflow = UploadWorkflow(config)
print('Upload workflow initialized successfully')
"
```

#### 4. Platform Renderer Testing
```bash
# Test platform rendering
python -c "
from video_creation.platform_renderer import PlatformRenderer
from video_creation.platform_profiles import get_profile

# Test each platform profile
platforms = ['youtube_1080p', 'tiktok_1080x1920', 'instagram_1080x1350', 'facebook_1080x1920']
for platform in platforms:
    profile = get_profile(platform)
    print(f'{platform}: {profile.width}x{profile.height} ({profile.aspect_ratio})')
"
```

### Troubleshooting

#### Common Test Failures
1. **FFmpeg not found**: Install FFmpeg system dependency
2. **Permission denied**: Check file permissions on secrets directory
3. **Import errors**: Verify all dependencies installed from requirements.txt
4. **Mock failures**: Check mock configuration and patch paths

#### Debug Mode
```bash
# Run tests with verbose output
pytest tests/test_upload_workflow_integration.py -v -s

# Run with coverage and debugging
pytest tests/uploads/ -v --cov=uploads --cov-report=html --pdb
```

### Continuous Integration

The GitHub Actions workflow ensures:
- ✅ All upload-related tests pass on every PR
- ✅ Code coverage is tracked and reported
- ✅ Platform-specific rendering works correctly
- ✅ Retry logic functions as expected
- ✅ Configuration migration preserves upload settings
- ✅ Dependencies are properly installed and tested

This comprehensive testing setup ensures the multi-platform upload feature works reliably across all supported platforms.
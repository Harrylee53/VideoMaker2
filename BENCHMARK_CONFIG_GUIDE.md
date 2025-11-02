# Benchmark Configuration Guide

## Overview

The benchmark configuration system allows you to save, manage, and run multiple test configurations to measure video generation performance under different settings.

## Creating Benchmark Configurations

### Method 1: Create from Current Configuration (Recommended)

The easiest way to create a benchmark configuration is to use the "New Config" button, which automatically captures all your current GUI settings:

1. **Configure your settings** in the main Configuration tab:
   - Set your desired TTS voice
   - Choose video resolution
   - Select background video/audio
   - Set Reddit subreddit and post preferences

2. **Navigate to the Benchmark tab**

3. **Click "New Config"** - This will:
   - Capture ALL current settings from the Configuration tab
   - Pre-fill a dialog with these settings
   - Generate a timestamp-based name (e.g., `Benchmark_20240115_103000`)

4. **Customize if needed**:
   - Change the configuration name
   - Adjust any captured settings
   - Add a description

5. **Click "OK"** to save

### Method 2: Save Current Config

Use the "Save Config" button to quickly save your current configuration:

1. Click **"Save Config"** in the Benchmark tab
2. Enter a name when prompted
3. Your current configuration is saved immediately

### Method 3: Edit Existing Config

1. Select a configuration from the list
2. Click **"Edit Config"**
3. Modify any settings
4. Click "OK" to save changes

## Default Configurations

The system comes with three default configurations:

### 1. Default - GoogleTranslate 1080p
- **TTS Voice:** GoogleTranslate
- **Resolution:** 1080p
- **Purpose:** Standard benchmark baseline
- **Use Case:** General performance testing

### 2. Performance Test - 720p
- **TTS Voice:** GoogleTranslate
- **Resolution:** 720p
- **Purpose:** Faster testing iteration
- **Use Case:** Quick performance checks, testing on lower-end hardware

### 3. High Quality - 1440p
- **TTS Voice:** GoogleTranslate
- **Resolution:** 1440p
- **Purpose:** High-quality output testing
- **Use Case:** Testing performance with higher resolution, quality benchmarks

## Configuration Fields

Each benchmark configuration captures the following settings:

| Field | Description | Example |
|-------|-------------|---------|
| **Name** | Unique identifier for the configuration | "My Test Config" |
| **TTS Voice** | Text-to-speech engine to use | GoogleTranslate, TikTok, ElevenLabs |
| **Resolution** | Video resolution | 720, 1080, 1440, 2160 |
| **Background Video** | Path/name of background video | "minecraft_parkour.mp4" |
| **Background Audio** | Path/name of background audio | "lofi_music.mp3" |
| **Reddit Subreddit** | Subreddit to use for testing | AskReddit, todayilearned |
| **Reddit Post ID** | (Optional) Specific post to use | "abc123" |
| **Description** | Notes about this configuration | "Testing performance with..." |

## Running Benchmarks

1. **Select a configuration** from the list
2. **Click "Run Benchmark"**
3. **Monitor progress** in real-time:
   - Progress bar shows execution status
   - Status text shows current operation
   - Logs display in the Logs tab

4. **View results** automatically displayed when complete

## Managing Configurations

### Delete a Configuration
1. Select the configuration to delete
2. Click **"Delete Config"**
3. Confirm the deletion

### Duplicate a Configuration
1. Select a configuration
2. Click **"Edit Config"**
3. Change the name
4. Click "OK" - saves as a new configuration

## Best Practices

### 1. Naming Conventions
Use descriptive names that indicate what you're testing:
- `Baseline_GoogleTTS_1080p` - Your standard benchmark
- `Test_ElevenLabs_vs_Google` - Comparing TTS engines
- `HighRes_4K_Test` - Testing high resolution performance
- `NoBackground_Test` - Testing without background media

### 2. Create Test Suites
Create multiple configurations to test different aspects:

```
Performance_Suite:
├── Baseline_720p
├── Baseline_1080p
├── Baseline_1440p
└── Baseline_2160p

TTS_Comparison:
├── GoogleTranslate
├── TikTok
├── ElevenLabs
└── AWSPolly

Quality_Tests:
├── MinQuality_720p
├── Standard_1080p
└── HighQuality_1440p
```

### 3. Document Your Configurations
Use the description field to note:
- Why you created this config
- What you're testing
- Expected outcomes
- Date of creation
- Hardware used

Example:
```
Description: "Testing TikTok TTS vs GoogleTranslate on 
same hardware. Created 2024-01-15. 
Purpose: Measure TTS generation time differences."
```

### 4. Keep a Baseline
Always maintain a "Baseline" configuration that you never change. Use this to:
- Compare all other tests against
- Verify your system is performing consistently
- Track performance improvements over time

### 5. Version Your Configurations
When making significant changes:
```
Baseline_v1 → Baseline_v2 → Baseline_v3
```

## Workflow Examples

### Example 1: Testing TTS Engines
```
1. Configure GUI with settings (1080p, no backgrounds)
2. Set TTS to GoogleTranslate
3. Click "New Config" → Save as "TTS_GoogleTranslate"
4. Change TTS to TikTok in Configuration tab
5. Click "New Config" → Save as "TTS_TikTok"
6. Change TTS to ElevenLabs
7. Click "New Config" → Save as "TTS_ElevenLabs"
8. Run all three benchmarks
9. Compare results
```

### Example 2: Resolution Testing
```
1. Set up ideal configuration (best TTS, backgrounds, etc.)
2. Set resolution to 720p
3. Click "New Config" → Save as "Resolution_720p"
4. Change only resolution to 1080p
5. Click "New Config" → Save as "Resolution_1080p"
6. Change only resolution to 1440p
7. Click "New Config" → Save as "Resolution_1440p"
8. Run benchmarks and compare total time vs resolution
```

### Example 3: Hardware Comparison
```
1. Create config: "Baseline_Machine_A"
2. Run benchmark on Machine A
3. Copy config file to Machine B
4. Run same benchmark on Machine B
5. Compare results to see hardware differences
```

## Configuration File Location

Configurations are stored in:
```
benchmarks/benchmark_configs.json
```

This JSON file can be:
- Backed up for safety
- Shared with team members
- Version controlled
- Manually edited (advanced users)

## Tips & Tricks

### Quick Copy
To create a similar config quickly:
1. Select existing config
2. Click "Edit"
3. Change name and one setting
4. Save as new config

### Testing Changes
Before making changes to production:
1. Create config from current settings
2. Name it "Before_Change"
3. Make your changes
4. Create another config "After_Change"
5. Run both benchmarks to measure impact

### Batch Testing
Create multiple configs at once:
1. Set up first configuration
2. Click "New Config"
3. Change ONE setting
4. Click "New Config" again
5. Repeat for each variation
6. Run all benchmarks in sequence

### Export for Analysis
After running multiple benchmarks:
1. Click "Compare Selected"
2. Click "Export CSV"
3. Open in Excel/Google Sheets for detailed analysis

## Troubleshooting

### Config Not Loading
- Check `benchmarks/benchmark_configs.json` exists
- Verify JSON is valid (use JSON validator)
- Check file permissions

### Benchmark Won't Run
- Verify config has all required fields
- Check that selected TTS engine is available
- Ensure Reddit credentials are configured
- Review logs for specific errors

### Results Not Updating
- Wait for benchmark to complete
- Check if benchmark actually ran (check logs)
- Refresh the benchmark list manually
- Verify `benchmarks/` directory has write permissions

## Advanced Usage

### Manual Configuration Editing

You can manually edit `benchmark_configs.json`:

```json
{
  "My Custom Config": {
    "name": "My Custom Config",
    "tts_voice": "GoogleTranslate",
    "resolution": "1080",
    "background_video": "path/to/video.mp4",
    "background_audio": "path/to/audio.mp3",
    "reddit_subreddit": "AskReddit",
    "reddit_post_id": "",
    "description": "Custom configuration for specific testing"
  }
}
```

### Sharing Configurations

To share configs with others:
1. Copy `benchmarks/benchmark_configs.json`
2. Send to team member
3. They place it in their `benchmarks/` folder
4. Configs appear in their GUI automatically

### Automation

For automated testing, you can:
1. Create configs via GUI or manually
2. Use CLI to run benchmarks programmatically
3. Parse JSON results for CI/CD integration

---

**Need Help?** Check the main [BENCHMARK_README.md](BENCHMARK_README.md) for more details on the entire benchmark system.

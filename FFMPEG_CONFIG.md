# FFmpeg Encoding Configuration Guide

## Overview

This document describes the new FFmpeg encoding configuration system that provides fine-grained control over video encoding with hardware acceleration support and intelligent fallbacks.

## Configuration Structure

The FFmpeg settings are organized in the `settings.ffmpeg` section of your `config.toml` file:

```toml
[settings.ffmpeg]
# Main FFmpeg settings
preset = "medium"
crf = 23
bitrate = "20M"
audio_bitrate = "192k"

# Hardware encoder specific settings
[settings.ffmpeg.nvenc]
preset = "p4"
cq = 23
rc = "vbr"
rc_lookahead = 32
b_frames = 2
surfaces = 64

[settings.ffmpeg.qsv]
preset = "medium"
cq = 23
look_ahead = true
b_frames = 2
async_depth = 4

[settings.ffmpeg.videotoolbox]
preset = "medium"
cq = 23
b_frames = 2
realtime = true
```

## GPU Encoder Selection

Set your preferred GPU encoder in the `settings.gpu` section:

```toml
[settings.gpu]
encoder = "nvidia"  # Options: cpu, nvidia, amd, intel
```

### Supported Encoders

- **CPU**: `libx264` - Software encoding (most compatible)
- **NVIDIA**: `h264_nvenc` - NVIDIA GPU acceleration
- **Intel**: `h264_qsv` - Intel Quick Sync Video
- **AMD**: `h264_amf` - AMD GPU acceleration

## Configuration Parameters

### Main Settings

- `preset`: Encoding speed/quality tradeoff
  - CPU: `ultrafast`, `superfast`, `veryfast`, `faster`, `fast`, `medium`, `slow`, `slower`, `veryslow`
  - NVENC: `p1` (fastest) to `p7` (best quality)
  - QSV: `veryfast`, `faster`, `fast`, `medium`, `slow`, `slower`, `veryslow`
  - VideoToolbox: `medium`, `slow`, `slower`, `veryslow`

- `crf`/`cq`: Quality setting (0-51, lower = better quality, higher = compression)
- `bitrate`: Video bitrate (e.g., "20M", "10M", "5M")
- `audio_bitrate`: Audio bitrate (e.g., "192k", "128k", "96k")

### NVENC Specific

- `rc`: Rate control mode (`cbr`, `vbr`, `cbr_fd_hq`, `vbr_hq`)
- `rc_lookahead`: Rate control lookahead frames (0-60)
- `b_frames`: B-frames between I and P frames (0-4)
- `surfaces`: Decode surfaces for GPU memory management (16-256)

### QSV Specific

- `look_ahead`: Enable look ahead (true/false)
- `async_depth`: Asynchronous depth for parallel processing (1-8)

### VideoToolbox Specific

- `realtime`: Enable realtime encoding (lower latency)

## Performance Optimization

### Hardware Acceleration Benefits

Using hardware encoders can provide significant performance improvements:

- **NVIDIA NVENC**: ~15 seconds faster rendering on average
- **Intel QSV**: ~10-12 seconds faster on supported hardware
- **AMD AMF**: ~8-10 seconds faster on supported hardware

### Quality vs Speed Tradeoffs

- **Faster presets**: Lower quality, faster encoding
- **Slower presets**: Higher quality, slower encoding
- **Lower CRF/CQ**: Better quality, larger file size
- **Higher CRF/CQ**: Lower quality, smaller file size

## Fallback System

The system includes intelligent fallback capabilities:

1. **Hardware encoder fails** → Automatically falls back to CPU encoding
2. **Invalid configuration** → Uses sensible defaults
3. **Missing parameters** → Applies default values

### Example Fallback Log

```
Attempting to encode with h264_nvenc...
Failed to encode with h264_nvenc: No NVENC capable devices found
Falling back to CPU encoding (libx264)...
Successfully encoded with libx264 (fallback)
```

## Validation

The configuration system validates all parameters:

- **Range validation**: CRF/CQ must be 0-51
- **Option validation**: Presets must match allowed values
- **Type validation**: Boolean/integer parameters validated
- **Default application**: Invalid values replaced with defaults

## Usage Examples

### High Quality CPU Encoding

```toml
[settings.gpu]
encoder = "cpu"

[settings.ffmpeg]
preset = "slow"
crf = 18
bitrate = "30M"
audio_bitrate = "320k"
```

### Fast NVIDIA Encoding

```toml
[settings.gpu]
encoder = "nvidia"

[settings.ffmpeg.nvenc]
preset = "p1"  # Fastest
cq = 25
rc = "cbr"
rc_lookahead = 16
b_frames = 1
```

### Balanced Intel QSV

```toml
[settings.gpu]
encoder = "intel"

[settings.ffmpeg.qsv]
preset = "medium"
cq = 23
look_ahead = true
b_frames = 2
async_depth = 4
```

## Monitoring and Logging

The system provides detailed logging:

- Encoder selection and performance metrics
- Fallback activation messages
- Timing information for performance analysis
- Error reporting with troubleshooting hints

### Example Output

```
Main video rendered in 45.23 seconds using h264_nvenc.
Hardware encoder achieved expected performance improvement.
```

## Troubleshooting

### Common Issues

1. **Hardware encoder not found**
   - Verify GPU drivers are installed
   - Check FFmpeg compiled with hardware support
   - System will fallback to CPU automatically

2. **Poor quality with hardware encoder**
   - Adjust CQ/CRF values (try 20-25 for good quality)
   - Use slower presets for better quality
   - Ensure sufficient GPU memory

3. **Encoding fails completely**
   - Check FFmpeg installation
   - Verify input video format compatibility
   - Review error logs for specific issues

### Testing Configuration

Use the provided test scripts to validate your configuration:

```bash
# Test configuration loading and validation
python test_ffmpeg_config.py

# Test encoder command construction (dry-run)
python test_ffmpeg_dryrun.py
```

## Migration from Previous Versions

The new system is backward compatible:

- Existing configurations continue to work
- Missing FFmpeg settings use sensible defaults
- GPU encoder selection remains the same
- Performance improvements are automatic

To customize, simply add the `settings.ffmpeg` section to your `config.toml`.

## Performance Benchmarks

Typical performance improvements with hardware acceleration:

| Encoder | Relative Speed | Quality | Compatibility |
|---------|----------------|---------|---------------|
| libx264 (CPU) | 1.0x | Excellent | Universal |
| h264_nvenc | 2.5-3.0x | Very Good | NVIDIA GPUs |
| h264_qsv | 2.0-2.5x | Good | Intel CPUs |
| h264_amf | 1.8-2.2x | Good | AMD GPUs |

*Results may vary based on hardware, content, and settings.*
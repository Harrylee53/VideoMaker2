# Reddit Video Maker Bot - Benchmark Mode

The Reddit Video Maker Bot now includes comprehensive benchmarking capabilities to measure and optimize video generation performance.

## Features

### CLI Benchmark Mode
- Run benchmarks with `python main.py --benchmark`
- Uses cached Reddit post data for consistent testing
- Records timing for each stage:
  - TTS Generation
  - Screenshot Capture  
  - Background Preparation
  - Video Composition
- Saves results to timestamped JSON files in `benchmarks/` directory
- Includes system information (Python version, CPU, memory)

### GUI Benchmark Tab
- **Configuration Management**: Create, edit, save, and delete benchmark configurations
- **Real-time Progress**: Live timing display during benchmark execution
- **Results Display**: View detailed timing breakdowns and system info
- **Comparison Tools**: Compare multiple benchmark runs with performance deltas
- **Export Options**: Export comparisons as CSV for further analysis

## Usage

### CLI Usage
```bash
# Run a benchmark with default config
python main.py --benchmark

# Run with specific config
python main.py --benchmark --config my_config.toml
```

### GUI Usage
1. Launch the GUI: `python GUInew_optimized.py`
2. Click on the "Benchmark" tab
3. Create or select a benchmark configuration
4. Click "Run Benchmark" to execute
5. View results in real-time
6. Compare with previous runs

### Benchmark Comparison Script
```bash
# List all benchmark files
python benchmark_compare.py --list

# Compare specific files
python benchmark_compare.py file1.json file2.json

# Compare latest N benchmarks
python benchmark_compare.py --latest 3

# Export comparison to CSV
python benchmark_compare.py --export-csv comparison.csv file1.json file2.json
```

## Benchmark Results

Results are saved as JSON files with:
- **Metadata**: System info, timestamp, Python version
- **Timing**: Duration for each operation in seconds and milliseconds
- **Configuration**: Settings used during benchmark
- **Success Status**: Whether benchmark completed successfully

### Example Result Structure
```json
{
  "metadata": {
    "timestamp": "2024-01-15T10:30:00",
    "python_version": "3.10.19",
    "platform": "Linux-5.15.0-generic-x86_64",
    "cpu_count": 4,
    "memory_total_gb": 7.5
  },
  "timing": {
    "TTS Generation": {"duration_seconds": 12.345, "duration_ms": 12345.0},
    "Screenshot Capture": {"duration_seconds": 8.765, "duration_ms": 8765.0},
    "Background Preparation": {"duration_seconds": 5.432, "duration_ms": 5432.0},
    "Video Composition": {"duration_seconds": 45.678, "duration_ms": 45678.0}
  },
  "config": {
    "tts": {"voice_choice": "googletranslate"},
    "video": {"resolution": "1080"}
  },
  "success": true
}
```

## Benchmark Configurations

Create multiple benchmark configurations to test different scenarios:
- **TTS Engines**: Compare performance between GoogleTranslate, TikTok, ElevenLabs, etc.
- **Resolutions**: Test 720p, 1080p, 1440p, 4K video generation
- **Background Options**: Different video/audio background combinations
- **Reddit Content**: Different post types and comment counts

## Performance Optimization

Use benchmarks to:
1. **Identify Bottlenecks**: Find slowest operations
2. **Compare TTS Engines**: Choose fastest voice option
3. **Test Hardware**: CPU vs GPU performance
4. **Measure Impact**: See how settings affect performance
5. **Track Improvements**: Monitor performance over time

## Files Created

- `benchmark.py` - Core benchmark functionality
- `benchmark_compare.py` - Comparison script
- `benchmarks/` - Directory for results and cached data
- `benchmarks/benchmark_*.json` - Individual benchmark results
- `benchmarks/cached_post.json` - Reddit post data for consistent testing
- `benchmarks/benchmark_configs.json` - Saved GUI benchmark configurations

## Integration Notes

- Benchmark mode uses cached Reddit posts to ensure consistent testing
- All timing measurements are accurate to millisecond precision  
- System information is automatically collected for each run
- Results can be compared across different hardware configurations
- GUI integration provides user-friendly benchmark management
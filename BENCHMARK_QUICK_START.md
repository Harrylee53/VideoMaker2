# Benchmark Quick Start Guide

## 🚀 Getting Started in 5 Minutes

### Step 1: Configure Your Settings (2 minutes)

1. Launch the GUI: `python GUInew_optimized.py`
2. Click on the **Configuration** tab
3. Set your preferences:
   - **TTS Voice**: Choose your preferred text-to-speech engine
   - **Video Resolution**: Select 1080 (or whatever you want to test)
   - **Background Video**: (Optional) Choose a background video
   - **Background Audio**: (Optional) Choose background audio
   - **Reddit Settings**: Set subreddit (e.g., AskReddit)

### Step 2: Create Benchmark Config (30 seconds)

1. Click on the **Benchmark** tab
2. Click **"New Config"** button
   - 🎉 **All your current settings are automatically captured!**
3. Review the pre-filled configuration:
   - Name: Auto-generated timestamp (e.g., `Benchmark_20240115_103000`)
   - TTS Voice: ✅ Captured from Configuration tab
   - Resolution: ✅ Captured from Configuration tab
   - Background settings: ✅ Captured from Configuration tab
   - Reddit settings: ✅ Captured from Configuration tab
4. (Optional) Edit the name or description
5. Click **"OK"** to save

### Step 3: Run Your First Benchmark (1 minute)

1. Select your newly created config from the list
2. Click **"Run Benchmark"**
3. Watch the progress bar and status updates
4. Wait for completion (timing varies based on post length)

### Step 4: View Results (30 seconds)

Results are displayed automatically! You'll see:
- **Timing Breakdown**: TTS generation, screenshot capture, video composition
- **System Info**: CPU, memory, Python version
- **Configuration**: What settings were used
- **Success Status**: Whether benchmark completed successfully

### Step 5: Create More Configs & Compare (1 minute)

Want to test different settings?

1. Go back to **Configuration** tab
2. Change ONE setting (e.g., resolution from 1080 to 720)
3. Return to **Benchmark** tab
4. Click **"New Config"** again
5. Name it appropriately (e.g., "Benchmark_720p")
6. Click "OK"
7. Run the new benchmark
8. Click **"Compare Selected"** to see the difference!

## 📊 Common Use Cases

### Test Different Resolutions
```
1. Set resolution to 720p  → New Config → "Test_720p"
2. Set resolution to 1080p → New Config → "Test_1080p"
3. Set resolution to 1440p → New Config → "Test_1440p"
4. Run all three → Compare results
```

### Compare TTS Engines
```
1. Set TTS to GoogleTranslate → New Config → "TTS_Google"
2. Set TTS to TikTok          → New Config → "TTS_TikTok"
3. Set TTS to ElevenLabs      → New Config → "TTS_ElevenLabs"
4. Run all three → See which is fastest
```

### Test With/Without Backgrounds
```
1. No background video/audio  → New Config → "NoBackground"
2. Add background video       → New Config → "WithBackground"
3. Run both → Compare performance impact
```

## 🎯 Pro Tips

### Tip 1: Use the "Save Config" Button
For a quick save without opening the dialog:
- Click **"Save Config"** instead of "New Config"
- Enter a name when prompted
- Done! Your current settings are saved instantly

### Tip 2: Edit Existing Configs
Made a mistake or want to update?
- Select the config
- Click **"Edit Config"**
- Make changes
- Click "OK"

### Tip 3: Default Configs Included
The system comes with 3 default configs:
- **Default - GoogleTranslate 1080p**: Standard baseline
- **Performance Test - 720p**: Fast testing
- **High Quality - 1440p**: Quality benchmark

### Tip 4: Export Results for Analysis
- Click **"Export CSV"** after comparing
- Open in Excel/Google Sheets
- Create graphs and detailed reports

## 🔥 Power User Workflow

```
┌─────────────────────────────────────────┐
│ 1. Configure Settings in Config Tab    │
│    - Set TTS, resolution, backgrounds   │
└────────────┬────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────┐
│ 2. Go to Benchmark Tab                  │
│    - Click "New Config"                 │
│    - All settings auto-captured! ✨     │
└────────────┬────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────┐
│ 3. Modify ONE setting in Config Tab    │
│    (e.g., change resolution)            │
└────────────┬────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────┐
│ 4. Click "New Config" again             │
│    - Another config created instantly!  │
└────────────┬────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────┐
│ 5. Run All Benchmarks                   │
│    - Select & run each config           │
└────────────┬────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────┐
│ 6. Compare & Analyze                    │
│    - View comparison results            │
│    - Export to CSV                      │
│    - Make optimization decisions!       │
└─────────────────────────────────────────┘
```

## ❓ FAQ

**Q: Do I need to manually enter all settings when creating a config?**
A: No! Click "New Config" and all your current Configuration tab settings are automatically captured. Just give it a name and save!

**Q: Can I edit a config after creating it?**
A: Yes! Select it and click "Edit Config".

**Q: What if I want the exact same config but with a different name?**
A: Select the config, click "Edit", change only the name, click "OK". New config created!

**Q: Where are configs stored?**
A: In `benchmarks/benchmark_configs.json`

**Q: Can I share configs with others?**
A: Yes! Copy the `benchmark_configs.json` file to share all your configs.

**Q: What happens to my original config when running a benchmark?**
A: Your original config is temporarily modified only for the benchmark run. It's restored after completion.

## 🐛 Troubleshooting

**Config button doesn't work?**
- Make sure you have settings configured in the Configuration tab first

**Benchmark won't run?**
- Check that you have Reddit credentials configured
- Verify TTS engine is available
- Check logs for specific errors

**Results not showing?**
- Wait for benchmark to complete (check progress bar)
- Click "Refresh List" button
- Check `benchmarks/` folder for result files

## 📚 Need More Details?

- [Full Benchmark Documentation](BENCHMARK_README.md)
- [Detailed Config Guide](BENCHMARK_CONFIG_GUIDE.md)
- [Acceptance Criteria](BENCHMARK_ACCEPTANCE_CRITERIA.md)

---

**Happy Benchmarking! 🎉**

Got questions? Check the logs tab for detailed information about what's happening during benchmark execution.

# Config Analysis - Required Sections and Keys

Based on utils/settings.py checks dict and template, here are ALL required config sections organized by modular config files.

## Modular Configuration File Mapping

The configuration is split into the following module files:

### App.toml
Contains general application settings and paths.

**[settings]**
- allow_nsfw (bool, default: false)
- theme (str, options: dark/light/transparent, default: dark)
- times_to_run (int, default: 1)
- opacity (float, 0-1, default: 0.9)
- storymode (bool, default: false)
- storymodemethod (int, options: 0/1, default: 1)
- storymode_max_length (int, default: 1000)
- resolution_w (int, default: 1080)
- resolution_h (int, default: 1920)
- zoom (float, 0.1-2.0, default: 1)
- channel_name (str, default: "Reddit Tales")

**[paths]**
- uploaded_dir (str, default: uploaded)

### BackgroundConfig.toml
Contains background video and audio settings.

**[settings.background]**
- background_video (str, options from list, default: minecraft)
- background_audio (str, options: lofi/lofi-2/chill-summer, default: lofi)
- background_audio_volume (float, 0-1, default: 0.15)
- enable_extra_audio (bool, default: false)
- background_thumbnail (bool, default: false)
- background_thumbnail_font_family (str, default: arial)
- background_thumbnail_font_size (int, default: 96)
- background_thumbnail_font_color (str, default: "255,255,255")

### TTSConfig.toml
Contains all text-to-speech engine settings.

**[settings.tts]**
- voice_choice (str, options: elevenlabs/streamlabspolly/tiktok/googletranslate/awspolly/pyttsx, default: tiktok)
- parallel_synthesis (bool, default: false)
- max_workers (int, 1-16, default: 4)
- retry_attempts (int, 1-10, default: 3)
- random_voice (bool, default: false)
- no_emojis (bool, default: false)
- silence_duration (float, 0-10, default: 0.5)
- elevenlabs_voice_name (str, default: Adam)
- elevenlabs_api_key (str)
- aws_polly_voice (str, default: Joey)
- streamlabs_polly_voice (str, default: Matthew)
- tiktok_voice (str)
- tiktok_sessionid (str)
- python_voice (int, default: 1)
- py_voice_num (int, default: 2)
- piper_model (str, default: "en_US-ryan-high.onnx")
- piper_executable (str, default: "piper")

### VideoGeneratorConfig.toml
Contains Playwright and GPU encoding settings.

**[settings.playwright]**
- reuse_browser (bool, default: false)
- launch_timeout (int, 0-120000ms, default: 30000)

**[settings.gpu]**
- encoder (str, default: nvidia)

### RedditConfig.toml
Contains Reddit API credentials, thread selection, and AI filtering.

**[reddit.creds]**
- client_id (str, required)
- client_secret (str, required)
- username (str, required)
- password (str, required)
- 2fa (bool, default: false)

**[reddit.thread]**
- random (bool, default: false)
- subreddit (str, required)
- post_id (str, default: "")
- max_comment_length (int, default: 500)
- min_comment_length (int, default: 1)
- post_lang (str, options from list, default: "")
- min_comments (int, default: 20)

**[ai]**
- ai_similarity_enabled (bool, default: false)
- ai_similarity_keywords (str)

### CompilationsConfig.toml
Contains video compilation generation settings.

**[compilations]**
- enabled (bool, default: true)
- source_dir (str, default: results)
- output_dir (str, default: compilations)
- temp_dir (str, default: compilations/temp)
- video_extensions (list, default: ['mp4', 'mov', 'mkv'])
- selection_mode (str, default: all)
- selected_files (list, default: [])
- respect_chronological (bool, default: true)
- max_clips (int, default: 0)
- intro_default_path (str, default: assets/intro/default_intro.mp4)
- intro_custom_path (str, default: "")
- pause_seconds (float, default: 0.2)
- target_width (int, default: 1080)
- target_height (int, default: 1920)
- target_fps (int, default: 30)
- letterbox (bool, default: true)
- use_crf (bool, default: true)
- crf (int, default: 18)
- bitrate (str, default: 8M)
- audio_bitrate (str, default: 192k)
- preset (str, default: medium)
- fast_ffmpeg (bool, default: true)
- decode_hw (str, default: cuda)
- nvenc_preset (str, default: p1)
- nvenc_cq (int, default: 23)
- nvenc_rc_lookahead (int, default: 8)
- nvenc_b_frames (int, default: 2)
- gop (int, default: 60)
- generate_videos_before_compilation (bool, default: true)
- video_format (str, default: tiktok)
- encoder_preset (str, default: Balanced)
- video_generation_count (int, default: 2)
- default_compilation_size (int, default: 2)
- transition_type (str, default: tv_color_bars)
- selected_transition_path (str, default: "")
- tv_noise_intensity (int, default: 30)
- tv_beep_frequency (int, default: 1000)
- tv_beep_duration (float, default: 0.2)
- tv_transition_duration (float, default: 0.5)

### UploadConfig.toml
Contains upload platform configurations.

**[uploads.tiktok]**
- session_id (str)
- profile_dir (str, default: profiles/tiktok)
- default_hashtags (list, default: ['reddit', 'redditstories', 'storytime', 'fyp'])
- max_hashtags (int, default: 5)
- schedule_timezone (str, default: local)
- visibility (str, default: public)

## Legacy Config Mapping

In legacy `config.toml` format, all sections above are combined into one file. The migration process automatically splits them into the appropriate module files.

## Using Modular Configuration

### File Locations

All module files reside in the `config/` directory:
- `config/App.toml`
- `config/BackgroundConfig.toml`
- `config/TTSConfig.toml`
- `config/VideoGeneratorConfig.toml`
- `config/RedditConfig.toml`
- `config/CompilationsConfig.toml`
- `config/UploadConfig.toml`

### Templates

Default templates for each module are available in `config/templates/`. Copy these to `config/` to start with default values:

```bash
cp config/templates/*.toml config/
```

### Migration

Migrate from legacy `config.toml` to modular files:

```bash
python main.py --migrate-config
```

Or use the migration module directly:

```bash
python -m config.migrate
```

See [MIGRATION.md](MIGRATION.md) for detailed migration instructions.
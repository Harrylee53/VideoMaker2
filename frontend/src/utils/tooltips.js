// Comprehensive tooltip dictionary for ALL settings
export const TOOLTIPS = {
  // APP & VIDEO GENERATION
  'app.times_to_run': {
    text: 'Number of times to run the video generation loop. Each run processes one Reddit post into a video.',
    recommended: '1-10',
    advanced: false
  },
  'app.storymodemethod': {
    text: 'Algorithm method for processing Reddit posts as narrated videos. Method 1 is recommended for most content.',
    recommended: 'Method 1 (default)',
    advanced: false
  },
  'app.storymode_max_length': {
    text: 'Maximum character/token length for story mode content. Higher values = longer videos but more API usage.',
    recommended: '3000-8000',
    advanced: false
  },
  'app.resolution_w': {
    text: 'Output video width in pixels. Standard: 1080 (YouTube), 720 (TikTok), 1080 (Instagram).',
    recommended: '720-1920',
    advanced: false
  },
  'app.resolution_h': {
    text: 'Output video height in pixels. Standard: 1920 (9:16 vertical), 1080 (16:9 horizontal).',
    recommended: '1280-1920',
    advanced: false
  },
  'app.zoom': {
    text: 'Video zoom factor for dynamic effects. 1.0 = no zoom, higher values = more zoom.',
    recommended: '1.0-1.5',
    advanced: false
  },
  'app.channel_name': {
    text: 'Your YouTube/channel name for video attribution. Displayed in video overlay.',
    recommended: 'Your channel name',
    advanced: false
  },
  'app.theme': {
    text: 'Visual theme for video overlay text. Transparent works best on most backgrounds.',
    recommended: 'transparent (default)',
    advanced: false
  },
  'app.storymode': {
    text: 'Enable story mode to process Reddit posts as narrated videos. Required for text-to-speech generation.',
    recommended: 'Enabled for video generation',
    advanced: false
  },
  'app.allow_nsfw': {
    text: 'Allow NSFW (Not Safe For Work) content in videos. Requires adult content flag on upload platforms.',
    recommended: 'Disable for family-friendly content',
    advanced: false
  },
  'app.opacity': {
    text: 'Overlay opacity 0.0-1.0. 0=invisible, 1=solid. Controls text overlay transparency.',
    recommended: '0.7-1.0',
    advanced: true
  },
  'app.video_generation_count': {
    text: 'Number of videos to generate per batch. Used in parallel processing mode for faster output.',
    recommended: '1-5',
    advanced: false
  },
  'app.video_format': {
    text: 'Output video format/platform. Affects aspect ratio and encoding settings. tiktok=9:16, youtube=16:9, instagram=mixed.',
    recommended: 'tiktok (vertical)',
    advanced: false
  },

  // BACKGROUND SETTINGS
  'background.background_video': {
    text: 'Background video key/identifier from available videos. Used as video overlay background.',
    recommended: 'minecraft, gta, fortnite, etc.',
    advanced: false
  },
  'background.background_audio': {
    text: 'Background music key/identifier from available audio tracks. Plays during video.',
    recommended: 'lofi-1, lofi-2, coffee-booth, etc.',
    advanced: false
  },
  'background.background_audio_volume': {
    text: 'Background audio volume 0.0-1.0. Lower values allow voiceover to be heard more clearly.',
    recommended: '0.1-0.3 (voiceover dominant)',
    advanced: false
  },
  'background.enable_extra_audio': {
    text: 'Enable additional audio tracks beyond background music. Adds depth to video audio.',
    recommended: 'Enable for richer audio',
    advanced: true
  },
  'background.background_thumbnail': {
    text: 'Add thumbnail/cover image to video. Displayed as static image overlay.',
    recommended: 'Enable for better click-through',
    advanced: false
  },
  'background.background_thumbnail_font_family': {
    text: 'Font family for thumbnail text overlay. Use installed system fonts.',
    recommended: 'arial, roboto, opensans',
    advanced: true
  },
  'background.background_thumbnail_font_size': {
    text: 'Font size for thumbnail text in pixels. Range: 12-200px.',
    recommended: '48-120',
    advanced: true
  },
  'background.background_thumbnail_font_color': {
    text: 'Font color in RGB format (e.g., 255,255,255 for white). Controls text overlay color.',
    recommended: '255,255,255 (white)',
    advanced: true
  },

  // TTS SETTINGS
  'tts.voice_choice': {
    text: 'Text-to-Speech provider/engine. Each provider has different voice options and quality.',
    recommended: 'elevenlabs (best quality), tiktok (free)',
    advanced: false
  },
  'tts.random_voice': {
    text: 'Randomize voice selection for variety. Useful for generating diverse content.',
    recommended: 'Disable for consistent branding',
    advanced: false
  },
  'tts.elevenlabs_voice_name': {
    text: 'ElevenLabs voice ID from your account. Check your ElevenLabs dashboard for available voices.',
    recommended: 'Adam, Rachel, Dolly',
    advanced: false
  },
  'tts.elevenlabs_api_key': {
    text: 'API key for ElevenLabs TTS service. Get from ElevenLabs account settings.',
    recommended: 'Your API key',
    advanced: false
  },
  'tts.aws_polly_voice': {
    text: 'AWS Polly voice identifier. Popular: Joey (en), Amy (en), Matthew (en).',
    recommended: 'Joey, Matthew',
    advanced: false
  },
  'tts.streamlabs_polly_voice': {
    text: 'Streamlabs Polly voice name. Similar to AWS Polly voices.',
    recommended: 'Matthew, Ivy',
    advanced: false
  },
  'tts.tiktok_voice': {
    text: 'TikTok TTS voice option. Options: en_us_ghostface, en_us_scream, en_us_male_fast, etc.',
    recommended: 'en_us_ghostface',
    advanced: false
  },
  'tts.tiktok_sessionid': {
    text: 'TikTok session ID for TTS access. Required for TikTok TTS. Get from browser cookies.',
    recommended: 'Your TikTok session',
    advanced: false
  },
  'tts.python_voice': {
    text: 'Python TTS (pyttsx3) voice index. Number corresponds to system voice order.',
    recommended: '1-5',
    advanced: true
  },
  'tts.py_voice_num': {
    text: 'Specific Python voice number to use. Check system voices for available options.',
    recommended: '2',
    advanced: true
  },
  'tts.piper_model': {
    text: 'Piper TTS model file name. Models: en_US-ryan-high.onnx, en_US-lessac-medium.onnx, etc.',
    recommended: 'en_US-ryan-high.onnx',
    advanced: false
  },
  'tts.piper_executable': {
    text: 'Path to Piper executable. Piper must be installed and in PATH or provide full path.',
    recommended: 'piper (default)',
    advanced: true
  },
  'tts.parallel_synthesis': {
    text: 'Enable parallel TTS synthesis for speed. Processes multiple segments simultaneously.',
    recommended: 'Enable for faster generation',
    advanced: true
  },
  'tts.no_emojis': {
    text: 'Remove emojis from TTS text output. Prevents emoji characters from being spoken.',
    recommended: 'Enable (recommended)',
    advanced: false
  },
  'tts.max_workers': {
    text: 'Maximum parallel workers for TTS processing. Higher = faster but more CPU usage.',
    recommended: '2-8',
    advanced: true
  },
  'tts.retry_attempts': {
    text: 'Number of retry attempts on TTS failure. Helps handle transient API errors.',
    recommended: '3-5',
    advanced: true
  },
  'tts.silence_duration': {
    text: 'Silence duration between audio segments in seconds. Creates natural pauses.',
    recommended: '0.3-0.5',
    advanced: true
  },
  'tts.tts_speed': {
    text: 'TTS playback speed multiplier. 1.0 = normal, higher = faster.',
    recommended: '0.8-1.2',
    advanced: false
  },
  'tts.tts_lang': {
    text: 'TTS language selection. Affects voice pronunciation and availability.',
    recommended: 'en (English)',
    advanced: false
  },

  // COMPILATIONS SETTINGS
  'compilations.enabled': {
    text: 'Enable automatic video compilations. Combines multiple generated videos into one.',
    recommended: 'Enable for compilations',
    advanced: false
  },
  'compilations.source_dir': {
    text: 'Source directory containing videos to compile. Default: results folder.',
    recommended: 'results',
    advanced: false
  },
  'compilations.output_dir': {
    text: 'Output directory for compiled videos. Created if it doesn\'t exist.',
    recommended: 'compilations',
    advanced: false
  },
  'compilations.temp_dir': {
    text: 'Temporary directory for processing compilation. Needs write access.',
    recommended: 'compilations/temp',
    advanced: true
  },
  'compilations.video_extensions': {
    text: 'Video file extensions to include. Comma-separated list without spaces.',
    recommended: 'mp4,mov,mkv',
    advanced: true
  },
  'compilations.selection_mode': {
    text: 'How to select videos for compilation: all, random, or chronological.',
    recommended: 'all or newest',
    advanced: false
  },
  'compilations.respect_chronological': {
    text: 'Maintain chronological order in compilations. Sorts by file creation time.',
    recommended: 'Enable',
    advanced: false
  },
  'compilations.intro_default_path': {
    text: 'Default intro video path. Displayed before compilation content.',
    recommended: 'assets/intro/default_intro.mp4',
    advanced: true
  },
  'compilations.intro_custom_path': {
    text: 'Custom intro video path (overrides default). Leave empty to use default.',
    recommended: 'Custom path or empty',
    advanced: true
  },
  'compilations.max_clips': {
    text: 'Maximum number of clips per compilation. 0 = unlimited.',
    recommended: '0 (all) or 5-10',
    advanced: false
  },
  'compilations.pause_seconds': {
    text: 'Pause duration between clips in seconds. Creates transition effect.',
    recommended: '0.1-0.5',
    advanced: false
  },
  'compilations.target_width': {
    text: 'Output video width in pixels. Standard: 1080 (YouTube), 720 (TikTok).',
    recommended: '720-1920',
    advanced: false
  },
  'compilations.target_height': {
    text: 'Output video height in pixels. Standard: 1920 (9:16), 1080 (16:9).',
    recommended: '1280-1920',
    advanced: false
  },
  'compilations.target_fps': {
    text: 'Output frames per second. Higher = smoother but larger file size.',
    recommended: '24-30',
    advanced: false
  },
  'compilations.letterbox': {
    text: 'Add black bars for aspect ratio correction. Maintains aspect when resizing.',
    recommended: 'Enable',
    advanced: false
  },
  'compilations.use_crf': {
    text: 'Use Constant Rate Factor for quality control. Lower = better quality, larger file.',
    recommended: 'Enable',
    advanced: true
  },
  'compilations.crf': {
    text: 'CRF value for video quality. Range: 0-51, lower = better quality. 18-23 is good.',
    recommended: '18-23',
    advanced: true
  },
  'compilations.bitrate': {
    text: 'Video bitrate (e.g., 8M = 8 megabits/s). Higher = better quality, larger files.',
    recommended: '4M-12M',
    advanced: true
  },
  'compilations.audio_bitrate': {
    text: 'Audio bitrate (e.g., 192k = 192 kilobits/s). Higher = better audio quality.',
    recommended: '128k-320k',
    advanced: true
  },
  'compilations.preset': {
    text: 'FFmpeg encoding preset (ultrafast-slow). Slower = better compression quality.',
    recommended: 'medium (default)',
    advanced: true
  },
  'compilations.fast_ffmpeg': {
    text: 'Use fast FFmpeg settings for quicker processing. Trades quality for speed.',
    recommended: 'Enable for testing',
    advanced: true
  },
  'compilations.decode_hw': {
    text: 'Hardware decoding: cuda (NVIDIA), cpu, qsv (Intel), auto. Speeds up decoding.',
    recommended: 'cuda (NVIDIA) or auto',
    advanced: true
  },
  'compilations.nvenc_preset': {
    text: 'NVIDIA encoder preset (p1=fast, p7=slow). Controls encoding speed vs quality.',
    recommended: 'p1-p4',
    advanced: true
  },
  'compilations.nvenc_cq': {
    text: 'NVENC constant quality mode (0-51). Lower = better quality.',
    recommended: '18-28',
    advanced: true
  },
  'compilations.nvenc_rc_lookahead': {
    text: 'NVIDIA encoder lookahead frames (0-32). Higher = better compression, more latency.',
    recommended: '8-16',
    advanced: true
  },
  'compilations.nvenc_b_frames': {
    text: 'NVIDIA B-frames count (0-4). More = better compression, requires better decoder.',
    recommended: '2-4',
    advanced: true
  },
  'compilations.gop': {
    text: 'Group of Pictures interval (keyframe every N frames). Higher = smaller files, seeking slower.',
    recommended: '30-60',
    advanced: true
  },
  'compilations.generate_videos_before_compilation': {
    text: 'Generate new videos before compiling. Creates fresh content for compilation.',
    recommended: 'Enable',
    advanced: false
  },
  'compilations.default_compilation_size': {
    text: 'Default number of clips per compilation. Combined with max_clips setting.',
    recommended: '2-5',
    advanced: false
  },
  'compilations.transition_type': {
    text: 'Transition effect between clips: none, cross_fade, tv_color_bars, fade_to_black.',
    recommended: 'cross_fade or tv_color_bars',
    advanced: false
  },
  'compilations.selected_transition_path': {
    text: 'Custom transition video path. Leave empty to use built-in transitions.',
    recommended: 'Empty or custom path',
    advanced: true
  },
  'compilations.tv_noise_intensity': {
    text: 'TV noise effect intensity (0-100). Used with tv_color_bars transition.',
    recommended: '20-40',
    advanced: true
  },
  'compilations.tv_beep_frequency': {
    text: 'TV beep sound frequency in Hz. Used with TV transition effects.',
    recommended: '800-1200',
    advanced: true
  },
  'compilations.tv_beep_duration': {
    text: 'TV beep duration in seconds. Controls beep sound length.',
    recommended: '0.1-0.3',
    advanced: true
  },
  'compilations.tv_transition_duration': {
    text: 'TV transition effect duration in seconds. Controls transition length.',
    recommended: '0.3-0.5',
    advanced: true
  },

  // REDDIT SETTINGS
  'reddit.thread.random': {
    text: 'Fetch random Reddit posts instead of specific subreddit. Discovers new content.',
    recommended: 'Disable for curated content',
    advanced: false
  },
  'reddit.thread.subreddit': {
    text: 'Subreddit name to fetch posts from (without r/). Popular: AmITheAsshole, tifu, prorevenge.',
    recommended: 'AmITheAsshole, prorevenge',
    advanced: false
  },
  'reddit.thread.post_id': {
    text: 'Specific Reddit post ID to fetch. Leave empty for random post selection.',
    recommended: 'Empty for random',
    advanced: false
  },
  'reddit.thread.max_comment_length': {
    text: 'Maximum character length for comments. Filters out very long comments.',
    recommended: '300-1000',
    advanced: false
  },
  'reddit.thread.min_comment_length': {
    text: 'Minimum character length for comments. Filters out very short comments.',
    recommended: '50-200',
    advanced: false
  },
  'reddit.thread.post_lang': {
    text: 'Language filter for posts. Filters content by language.',
    recommended: 'English',
    advanced: false
  },
  'reddit.thread.min_comments': {
    text: 'Minimum number of comments required. Ensures post has enough engagement.',
    recommended: '10-50',
    advanced: false
  },

  // GPU SETTINGS
  'gpu.encoder': {
    text: 'Primary video encoder: cpu, nvidia, amd, intel. Hardware acceleration for encoding.',
    recommended: 'nvidia (NVIDIA cards)',
    advanced: false
  },

  // PLAYWRIGHT SETTINGS
  'playwright.reuse_browser': {
    text: 'Reuse browser instance between runs. Faster startup but may cause issues.',
    recommended: 'Disable for stability',
    advanced: true
  },
  'playwright.launch_timeout': {
    text: 'Browser launch timeout in milliseconds. Increase if browser takes long to start.',
    recommended: '30000-60000',
    advanced: true
  },

  // AI SETTINGS
  'ai.ai_similarity_enabled': {
    text: 'Enable AI similarity filtering for comments. Removes duplicate/similar content.',
    recommended: 'Enable for quality',
    advanced: false
  },
  'ai.ai_similarity_keywords': {
    text: 'Keywords to filter similar comments. Comma-separated list for filtering.',
    recommended: 'Update, EDIT, TL;DR',
    advanced: true
  },

  // PATHS SETTINGS
  'paths.uploaded_dir': {
    text: 'Directory for uploaded videos. Stores videos after successful upload.',
    recommended: 'uploaded',
    advanced: false
  },
  'paths.results_dir': {
    text: 'Directory for generated video results. Default output location.',
    recommended: 'results',
    advanced: false
  },
  'paths.compilations_output_dir': {
    text: 'Directory for compilation output videos.',
    recommended: 'compilations',
    advanced: false
  },

  // UPLOAD SETTINGS
  'uploads.tiktok.access_token': {
    text: 'Optional TikTok OAuth token used only when upload_mode is official_api.',
    recommended: 'Not needed for browser-assisted uploads',
    advanced: false
  },
  'uploads.tiktok.profile_dir': {
    text: 'TikTok profile directory for video organization.',
    recommended: 'profiles/tiktok',
    advanced: false
  },
  'uploads.tiktok.default_hashtags': {
    text: 'Default hashtags added to TikTok videos. Array format.',
    recommended: 'reddit, redditstories, storytime',
    advanced: false
  },
  'uploads.tiktok.max_hashtags': {
    text: 'Maximum number of hashtags to add to TikTok videos.',
    recommended: '3-5',
    advanced: false
  },
  'uploads.tiktok.schedule_timezone': {
    text: 'Timezone for scheduling TikTok uploads. Uses IANA timezone format.',
    recommended: 'Europe/London, America/New_York',
    advanced: false
  },
  'uploads.tiktok.visibility': {
    text: 'Default visibility for TikTok uploads: public, friends, private.',
    recommended: 'public (default)',
    advanced: false
  },

  // REDDIT CREDENTIALS
  'reddit.creds.client_id': {
    text: 'Reddit API client ID. Get from Reddit app settings at reddit.com/prefs/apps.',
    recommended: 'Your Reddit app client ID',
    advanced: false
  },
  'reddit.creds.client_secret': {
    text: 'Reddit API client secret. Get from Reddit app settings at reddit.com/prefs/apps.',
    recommended: 'Your Reddit app client secret',
    advanced: false
  },
  'reddit.creds.username': {
    text: 'Reddit account username for API access. Used for authenticated requests.',
    recommended: 'Your Reddit username',
    advanced: false
  },
  'reddit.creds.password': {
    text: 'Reddit account password for API access. Required for authenticated requests.',
    recommended: 'Your Reddit password',
    advanced: false
  },
  'reddit.creds.2fa': {
    text: 'Two-factor authentication code if enabled on Reddit account. Leave empty if 2FA disabled.',
    recommended: 'Empty or 2FA code',
    advanced: false
  },

  // UPLOAD PLATFORMS
  'upload.youtube.enabled': {
    text: 'Enable YouTube video uploads. Requires YouTube API authentication.',
    recommended: 'Enable for YouTube uploads',
    advanced: false
  },
  'upload.tiktok.enabled': {
    text: 'Enable TikTok browser-assisted uploads. TikTok Studio opens for final review and posting.',
    recommended: 'Enable for TikTok uploads',
    advanced: false
  },
  'upload.instagram.enabled': {
    text: 'Enable Instagram video uploads. Requires Instagram authentication.',
    recommended: 'Enable for Instagram uploads',
    advanced: false
  },

  // COMPILATIONS ADDITIONAL
  'compilations.selected_files': {
    text: 'List of specific video files to include in compilation. Leave empty for automatic selection.',
    recommended: 'Empty for automatic',
    advanced: true
  },
  'compilations.encoder_preset': {
    text: 'Encoder preset for compilation videos. Overrides preset setting for compilations specifically.',
    recommended: 'medium (default)',
    advanced: true
  }
};

export default TOOLTIPS;

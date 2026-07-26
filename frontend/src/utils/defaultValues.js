// Default values for reset functionality

// Helper function to deeply freeze an object
const deepFreeze = (obj) => {
  Object.keys(obj).forEach((key) => {
    if (obj[key] && typeof obj[key] === 'object') {
      deepFreeze(obj[key]);
    }
  });
  return Object.freeze(obj);
};

export const DEFAULT_VALUES = deepFreeze({
  app: {
    times_to_run: 1,
    storymodemethod: 1,
    storymode_max_length: 5000,
    resolution_w: 1080,
    resolution_h: 1920,
    zoom: 1.0,
    channel_name: '',
    theme: 'transparent',
    storymode: true,
    allow_nsfw: false,
    opacity: 1.0,
    video_generation_count: 2,
    video_format: 'tiktok'
  },
  background: {
    background_video: '',
    background_audio: '',
    background_audio_volume: 0.15,
    enable_extra_audio: false,
    background_thumbnail: false,
    background_thumbnail_font_family: 'arial',
    background_thumbnail_font_size: 96,
    background_thumbnail_font_color: '255,255,255'
  },
  tts: {
    voice_choice: 'edge-tts',
    random_voice: false,
    elevenlabs_voice_name: 'Adam',
    elevenlabs_api_key: '',
    aws_polly_voice: 'Joey',
    streamlabs_polly_voice: 'Matthew',
    tiktok_voice: 'en_us_ghostface',
    tiktok_sessionid: '',
    python_voice: 1,
    py_voice_num: 2,
    piper_model: 'en_US-ryan-high.onnx',
    piper_executable: 'piper',
    edge_voice: 'en-US-AriaNeural',
    edge_rate: '+0%',
    edge_pitch: '+0Hz',
    edge_volume: '+0%',
    supertonic_voice: 'F3',
    supertonic_speed: 1.05,
    supertonic_steps: 8,
    parallel_synthesis: false,
    max_workers: 4,
    retry_attempts: 3,
    no_emojis: true,
    silence_duration: 0.5,
    tts_speed: 0.5,
    tts_lang: 'auto'
  },
  compilations: {
    enabled: true,
    source_dir: 'results',
    output_dir: 'compilations',
    temp_dir: 'compilations/temp',
    video_extensions: ['mp4', 'mov', 'mkv'],
    selection_mode: 'all',
    respect_chronological: true,
    max_clips: 0,
    intro_default_path: 'assets/intro/default_intro.mp4',
    intro_custom_path: '',
    pause_seconds: 0.2,
    target_width: 1080,
    target_height: 1920,
    target_fps: 30,
    letterbox: true,
    use_crf: true,
    crf: 18,
    bitrate: '8M',
    audio_bitrate: '192k',
    preset: 'medium',
    fast_ffmpeg: true,
    decode_hw: 'cuda',
    nvenc_preset: 'p1',
    nvenc_cq: 23,
    nvenc_rc_lookahead: 8,
    nvenc_b_frames: 2,
    gop: 60,
    generate_videos_before_compilation: true,
    default_compilation_size: 2,
    transition_type: 'tv_color_bars',
    selected_transition_path: '',
    tv_noise_intensity: 30,
    tv_beep_frequency: 1000,
    tv_beep_duration: 0.2,
    tv_transition_duration: 0.5
  },
  reddit: {
    thread: {
      random: false,
      subreddit: 'AmitheAsshole',
      post_id: '',
      max_comment_length: 500,
      min_comment_length: 1,
      post_lang: 'English',
      min_comments: 20
    }
  },
  gpu: {
    encoder: 'nvidia'
  },
  playwright: {
    reuse_browser: false,
    launch_timeout: 30000
  },
  ai: {
    ai_similarity_enabled: false,
    ai_similarity_keywords: ''
  },
  paths: {
    uploaded_dir: 'uploaded',
    results_dir: 'results',
    compilations_output_dir: 'compilations'
  }
});

export default DEFAULT_VALUES;

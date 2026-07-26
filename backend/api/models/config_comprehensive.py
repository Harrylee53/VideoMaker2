"""Comprehensive configuration models for all config.toml settings."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# Video Generation Settings
class VideoGenerationSettings(BaseModel):
    """Video generation configuration."""
    storymode: bool = Field(default=True, description="Enable story mode")
    storymodemethod: int = Field(default=1, ge=0, le=3, description="Story mode algorithm (0-3)")
    storymode_max_length: int = Field(default=5000, description="Maximum content length")
    times_to_run: int = Field(default=1, description="Number of videos to generate")
    resolution_w: int = Field(default=1080, description="Output width")
    resolution_h: int = Field(default=1920, description="Output height")
    zoom: float = Field(default=1.0, ge=0.5, le=2.0, description="Video zoom factor")
    video_generation_count: Optional[int] = Field(default=2, description="Video count in batch")
    video_format: str = Field(default="tiktok", description="Target platform format")


# Background Settings
class BackgroundSettings(BaseModel):
    """Background video and audio configuration."""
    background_video: str = Field(default="coffe-booth", description="Selected background video")
    background_audio: str = Field(default="lofi-2", description="Selected background music")
    background_audio_volume: float = Field(default=0.15, ge=0.0, le=1.0, description="Audio volume")
    enable_extra_audio: bool = Field(default=False, description="Enable secondary audio track")
    background_thumbnail: bool = Field(default=False, description="Generate thumbnail")
    background_thumbnail_font_family: str = Field(default="arial", description="Thumbnail font")
    background_thumbnail_font_size: int = Field(default=96, ge=12, le=200, description="Font size")
    background_thumbnail_font_color: str = Field(default="255,255,255", description="Font color RGB")


# TTS Settings
class TTSSettings(BaseModel):
    """Text-to-speech configuration."""
    voice_choice: str = Field(default="edge-tts", description="TTS provider")
    random_voice: bool = Field(default=False, description="Use random voice")
    elevenlabs_voice_name: str = Field(default="Adam", description="ElevenLabs voice")
    elevenlabs_api_key: str = Field(default="", description="ElevenLabs API key")
    aws_polly_voice: str = Field(default="Joey", description="AWS Polly voice")
    streamlabs_polly_voice: str = Field(default="Matthew", description="StreamLabs voice")
    tiktok_voice: str = Field(default="en_us_ghostface", description="TikTok voice")
    tiktok_sessionid: str = Field(default="", description="TikTok session ID")
    python_voice: int = Field(default=1, description="Python TTS voice index")
    py_voice_num: int = Field(default=2, description="Python voice number")
    piper_model: str = Field(default="en_US-ryan-high.onnx", description="Piper voice model")
    piper_executable: str = Field(default="piper", description="Piper binary path")
    edge_voice: str = Field(default="en-US-AriaNeural", description="Edge neural voice")
    edge_rate: str = Field(default="+0%", description="Edge speech rate")
    edge_pitch: str = Field(default="+0Hz", description="Edge speech pitch")
    edge_volume: str = Field(default="+0%", description="Edge speech volume")
    supertonic_voice: str = Field(default="F3", description="Supertonic voice style")
    supertonic_speed: float = Field(default=1.05, ge=0.7, le=2.0, description="Supertonic speed")
    supertonic_steps: int = Field(default=8, ge=2, le=12, description="Supertonic quality steps")
    parallel_synthesis: bool = Field(default=False, description="Parallel TTS processing")
    max_workers: int = Field(default=4, ge=1, le=16, description="Parallel workers")
    retry_attempts: int = Field(default=3, description="TTS retry count")
    no_emojis: bool = Field(default=True, description="Strip emojis")
    silence_duration: float = Field(default=0.5, description="Silence between segments")


# Compilation Settings
class CompilationSettings(BaseModel):
    """Video compilation configuration."""
    enabled: bool = Field(default=True, description="Enable compilation feature")
    source_dir: str = Field(default="results", description="Source videos directory")
    output_dir: str = Field(default="compilations", description="Output directory")
    temp_dir: str = Field(default="compilations/temp", description="Temporary files directory")
    video_extensions: str = Field(default="['mp4', 'mov', 'mkv']", description="Allowed formats")
    selection_mode: str = Field(default="all", description="Clip selection strategy")
    respect_chronological: bool = Field(default=True, description="Sort by creation date")
    max_clips: int = Field(default=0, description="Max clips (0=unlimited)")
    intro_default_path: str = Field(default="assets/intro/default_intro.mp4", description="Default intro")
    intro_custom_path: str = Field(default="", description="Custom intro path")
    pause_seconds: float = Field(default=0.2, description="Pause duration between clips")
    target_width: int = Field(default=1080, description="Output width")
    target_height: int = Field(default=1920, description="Output height")
    target_fps: int = Field(default=30, description="Output FPS")
    letterbox: bool = Field(default=True, description="Letterbox clips")
    use_crf: bool = Field(default=True, description="Use CRF mode")
    crf: int = Field(default=18, ge=0, le=51, description="Quality level")
    bitrate: str = Field(default="8M", description="Bitrate fallback")
    audio_bitrate: str = Field(default="192k", description="Audio quality")
    preset: str = Field(default="medium", description="Encoding speed preset")
    fast_ffmpeg: bool = Field(default=True, description="Use fast FFmpeg")
    decode_hw: str = Field(default="cuda", description="Hardware decode")
    nvenc_preset: str = Field(default="p1", description="NVENC preset")
    nvenc_cq: int = Field(default=23, ge=0, le=51, description="NVENC quality")
    nvenc_rc_lookahead: int = Field(default=8, ge=0, le=32, description="Lookahead frames")
    nvenc_b_frames: int = Field(default=2, ge=0, le=4, description="B-frames")
    gop: int = Field(default=60, description="GOP size")
    generate_videos_before_compilation: bool = Field(default=True, description="Auto-generate")
    default_compilation_size: int = Field(default=2, description="Default clip count")
    transition_type: str = Field(default="tv_color_bars", description="Transition effect")
    tv_noise_intensity: int = Field(default=30, ge=0, le=100, description="TV static intensity")
    tv_beep_frequency: int = Field(default=1000, ge=100, le=2000, description="TV beep pitch")
    tv_beep_duration: float = Field(default=0.2, ge=0, le=1, description="TV beep duration")
    tv_transition_duration: float = Field(default=0.5, ge=0, le=5, description="Transition duration")


# Playwright Settings
class PlaywrightSettings(BaseModel):
    """Playwright browser automation settings."""
    reuse_browser: bool = Field(default=False, description="Reuse browser instance")
    launch_timeout: int = Field(default=30000, description="Browser launch timeout (ms)")


# GPU Settings
class GPUSettings(BaseModel):
    """GPU encoder configuration."""
    encoder: str = Field(default="nvidia", description="Video encoder")


# Reddit Settings
class RedditThreadSettings(BaseModel):
    """Reddit thread configuration."""
    random: bool = Field(default=False, description="Use random subreddit")
    subreddit: str = Field(default="AmItheAsshole", description="Default subreddit")
    post_id: str = Field(default="", description="Specific post ID")
    max_comment_length: int = Field(default=500, description="Max comment length")
    min_comment_length: int = Field(default=1, description="Min comment length")
    post_lang: str = Field(default="English", description="Content language")
    min_comments: int = Field(default=20, description="Minimum comments")


# Upload Platform Settings
class TikTokUploadSettings(BaseModel):
    """TikTok upload configuration."""
    session_id: str = Field(default="", description="TikTok session ID")
    profile_dir: str = Field(default="profiles/tiktok", description="Profile directory")
    default_hashtags: str = Field(default="['reddit', 'redditstories', 'storytime', 'fyp']", description="Default hashtags")
    max_hashtags: int = Field(default=5, description="Maximum hashtags")
    schedule_timezone: str = Field(default="local", description="Schedule timezone")
    visibility: str = Field(default="public", description="Video visibility")


# App Settings
class AppSettings(BaseModel):
    """General app settings."""
    allow_nsfw: bool = Field(default=False, description="Allow NSFW content")
    theme: str = Field(default="transparent", description="UI theme")
    opacity: float = Field(default=1.0, description="UI opacity")
    channel_name: str = Field(default="Scazzer Clips", description="Channel name")


# Combined Settings Response
class ComprehensiveConfigSettings(BaseModel):
    """All configuration settings."""
    video_generation: VideoGenerationSettings = Field(default_factory=VideoGenerationSettings)
    background: BackgroundSettings = Field(default_factory=BackgroundSettings)
    tts: TTSSettings = Field(default_factory=TTSSettings)
    compilations: CompilationSettings = Field(default_factory=CompilationSettings)
    playwright: PlaywrightSettings = Field(default_factory=PlaywrightSettings)
    gpu: GPUSettings = Field(default_factory=GPUSettings)
    reddit: RedditThreadSettings = Field(default_factory=RedditThreadSettings)
    tiktok_upload: TikTokUploadSettings = Field(default_factory=TikTokUploadSettings)
    app: AppSettings = Field(default_factory=AppSettings)


# Background Video/Music Management Models
class BackgroundResource(BaseModel):
    """Background video or music resource."""
    key: str = Field(..., description="Resource key/identifier")
    youtube_url: Optional[str] = Field(None, description="YouTube URL")
    filename: Optional[str] = Field(None, description="Local filename")
    citation: Optional[str] = Field(None, description="Attribution/citation")
    position: Optional[int] = Field(None, description="Sort position")
    duration: Optional[float] = Field(None, description="Duration in seconds (for music)")


class BackgroundResourceList(BaseModel):
    """List of background resources."""
    videos: List[BackgroundResource] = Field(default_factory=list)
    music: List[BackgroundResource] = Field(default_factory=list)


# Subreddit Favorites
class SubredditFavorites(BaseModel):
    """Favorite subreddit list."""
    favorites: List[str] = Field(default_factory=list, description="List of favorite subreddits")


# Compilation Request
class CompilationRequest(BaseModel):
    """Request to create a video compilation."""
    video_ids: List[str] = Field(..., description="List of video IDs to compile")
    intro_path: Optional[str] = Field(None, description="Intro video path")
    pause_seconds: float = Field(default=0.2, description="Pause between clips")
    quality_settings: Optional[Dict[str, Any]] = Field(None, description="Override quality settings")


# Shutdown Request
class ShutdownRequest(BaseModel):
    """Request to shutdown the server."""
    confirm: bool = Field(default=False, description="Confirmation flag")

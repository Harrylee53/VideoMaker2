# FREE-ONLY Enhanced Features

This document describes the free-only enhanced features added to the Reddit Video Maker Bot.

## Overview

We've implemented a comprehensive suite of FREE-ONLY features that require no paid API keys or subscriptions:

1. **Edge TTS** - Microsoft Edge online TTS (100+ voices, no API key)
2. **OpenRouter LLM** - Access to 15+ free AI models
3. **Free Material Management** - Pexels & Pixabay stock videos/images
4. **FFmpeg Optimization** - Hardware-accelerated video encoding

---

## 1. Edge TTS (Microsoft Edge Online TTS)

### Features
- **100% FREE** - No API key required
- **100+ voices** across multiple languages
- **High quality** neural voices
- **Online service** - requires internet connection
- **No rate limits** - unlimited usage

### Supported Languages
- English (US, UK, AU, CA, IN) - 16 voices
- Spanish (ES, MX, US) - 4 voices
- French (FR, CA) - 4 voices
- German - 2 voices
- Italian - 2 voices
- Portuguese (BR, PT) - 3 voices
- Japanese - 2 voices
- Korean - 3 voices
- Chinese (CN, HK, TW) - 4 voices
- Russian - 2 voices
- Arabic - 2 voices
- Dutch - 2 voices
- Hindi - 2 voices
- Polish, Turkish, Swedish, Indonesian + more

### API Endpoints

```bash
# List all Edge TTS voices
GET /api/v1/tts/edge/voices

# Get Edge TTS status
GET /api/v1/tts/edge/status

# Generate preview with Edge TTS
POST /api/v1/tts/edge/preview
{
  "text": "Hello world",
  "voice_id": "en-US-JennyNeural"
}
```

### Python Usage

```python
from TTS.edge_tts import EdgeTTS

# Check if available
if EdgeTTS.check_availability():
    # Create TTS instance
    tts = EdgeTTS()
    
    # Generate speech
    duration = tts.run(
        text="Hello, this is a test",
        filepath="output.mp3",
        random_voice=False
    )
    
    print(f"Generated {duration:.2f} seconds of audio")
```

---

## 2. OpenRouter LLM Access (15+ Free Models)

### Features
- **15+ FREE models** from top AI providers
- **No credit card** required
- **Free tier** with generous limits
- **Streaming support** for real-time responses
- **JSON mode** for structured outputs

### Available Free Models

| Model | Provider | Context | Best For |
|-------|----------|---------|----------|
| Gemini 2.0 Flash | Google | 1M tokens | Fast multimodal |
| Gemini 2.0 Flash Thinking | Google | 1M tokens | Complex reasoning |
| Llama 3.3 70B Instruct | Meta | 128K | General tasks |
| Llama 3.2 3B Instruct | Meta | 128K | Quick tasks |
| Llama 3.1 8B Instruct | Meta | 128K | Balanced |
| Llama 3.1 70B Instruct | Meta | 128K | Complex reasoning |
| Mistral 7B Instruct | Mistral AI | 32K | Everyday tasks |
| DeepSeek R1 | DeepSeek | 64K | Advanced reasoning |
| DeepSeek R1 Distill 70B | DeepSeek | 128K | Efficient inference |
| DeepSeek V3 | DeepSeek | 64K | General chat |
| Hermes 3 Llama 405B | Nous Research | 128K | Largest model |
| Phi-3 Medium 128K | Microsoft | 128K | Efficient |
| Zephyr 7B Beta | Hugging Face | 32K | Helpful assistant |
| Qwen2 7B Instruct | Alibaba | 32K | Multilingual |
| OpenChat 7B | OpenChat | 8K | Conversational |
| Rogue Rose 103B | Sophosympatheia | 32K | Creative writing |

### Setup

1. Get a free API key at [openrouter.ai](https://openrouter.ai)
2. Set the API key via the API:

```bash
POST /api/v1/llm/apikey
{
  "api_key": "your-openrouter-key"
}
```

### API Endpoints

```bash
# List available models
GET /api/v1/llm/models?free_only=true

# Check service status
GET /api/v1/llm/status

# Chat completion
POST /api/v1/llm/chat
{
  "messages": [
    {"role": "user", "content": "Hello!"}
  ],
  "model": "google/gemini-2.0-flash-exp:free",
  "temperature": 0.7
}

# Streaming chat
POST /api/v1/llm/chat/stream

# Generate video script
POST /api/v1/llm/generate-script
{
  "topic": "A funny cat story",
  "style": "reddit_story",
  "duration_seconds": 60
}

# Enhance Reddit post
POST /api/v1/llm/enhance-post
{
  "post_title": "AITA for...",
  "post_content": "Original content..."
}
```

### Python Usage

```python
from backend.services.llm_service import LLMService

service = LLMService()
service.set_api_key("your-openrouter-key")

# Generate video script
script = await service.generate_video_script(
    topic="A funny work story",
    style="reddit_story",
    duration_seconds=60
)

# Enhance Reddit post
enhanced = await service.enhance_reddit_post(
    post_title="Original title",
    post_content="Original content"
)
```

---

## 3. Free Material Management (Pexels & Pixabay)

### Features
- **FREE stock videos** and images
- **Pexels**: 200 requests/hour (free tier)
- **Pixabay**: 100 requests/minute (free tier)
- **No attribution required** (but appreciated)
- **Vertical video optimized** for TikTok/Reels

### Setup

Get free API keys:
- Pexels: [pexels.com/api](https://www.pexels.com/api/)
- Pixabay: [pixabay.com/api/docs](https://pixabay.com/api/docs/)

```bash
POST /api/v1/materials/apikeys
{
  "pexels_key": "your-pexels-key",
  "pixabay_key": "your-pixabay-key"
}
```

### API Endpoints

```bash
# Search media
POST /api/v1/materials/search
{
  "query": "nature landscape",
  "media_type": "video",
  "per_page": 20,
  "vertical_only": true
}

# Get background videos
POST /api/v1/materials/background-videos
{
  "category": "nature",
  "count": 10,
  "min_duration": 30,
  "vertical_only": true
}

# List categories
GET /api/v1/materials/categories

# Check service status
GET /api/v1/materials/status
```

### Available Categories

- `nature` - Nature & Landscapes
- `urban` - Urban & City
- `ocean` - Ocean & Water
- `forest` - Forest & Trees
- `cozy` - Cozy & Coffee
- `lofi` - Lo-fi Aesthetic
- `abstract` - Abstract Backgrounds
- `sunset` - Sunset & Sky
- `space` - Space & Stars
- `rain` - Rain & Weather

### Python Usage

```python
from backend.services.material_service import MaterialService, MediaType

service = MaterialService()
service.set_api_keys(
    pexels_key="your-pexels-key",
    pixabay_key="your-pixabay-key"
)

# Search videos
videos = await service.search_media(
    query="nature landscape",
    media_type=MediaType.VIDEO,
    vertical_only=True
)

# Get background videos
backgrounds = await service.get_background_videos(
    category="nature",
    count=10,
    min_duration=30
)
```

---

## 4. FFmpeg Optimization Service

### Features
- **Hardware acceleration** detection (NVIDIA, AMD, Intel)
- **Optimized presets** for TikTok, YouTube, Instagram, Twitter
- **Batch processing** with concurrent encoding
- **Progress tracking** for long operations
- **Smart encoder selection** based on available hardware

### Supported Encoders

| Encoder | Hardware | Quality | Speed |
|---------|----------|---------|-------|
| H.264 (CPU) | No | Excellent | Slow-Medium |
| H.265/HEVC (CPU) | No | Superior | Very Slow |
| H.264 (NVIDIA NVENC) | Yes | Good | Very Fast |
| H.265/HEVC (NVIDIA NVENC) | Yes | Very Good | Very Fast |
| H.264 (AMD VCE) | Yes | Good | Fast |
| H.264 (Intel QSV) | Yes | Good | Fast |
| VP9 (CPU) | No | Excellent | Very Slow |

### Platform Presets

| Platform | Resolution | Aspect | Max Size | Max Duration |
|----------|------------|--------|----------|--------------|
| TikTok | 1080x1920 | 9:16 | 287MB | 10min |
| YouTube | 1920x1080 | 16:9 | 256GB | 12hrs |
| Instagram | 1080x1920 | 9:16 | 100MB | 90sec |
| Twitter | 1280x720 | 16:9 | 512MB | 140sec |

### API Endpoints

```bash
# Get service status
GET /api/v1/ffmpeg/status

# List platform presets
GET /api/v1/ffmpeg/platforms

# List available encoders
GET /api/v1/ffmpeg/encoders

# Get encoding settings for platform
GET /api/v1/ffmpeg/settings/presets/tiktok?quality=balanced

# Transcode video
POST /api/v1/ffmpeg/transcode
{
  "input_path": "input.mp4",
  "output_path": "output.mp4",
  "platform": "tiktok",
  "quality": "balanced"
}

# Optimize for platform
POST /api/v1/ffmpeg/optimize
{
  "input_path": "input.mp4",
  "output_path": "output.mp4",
  "platform": "tiktok",
  "quality": "balanced"
}

# Batch transcode
POST /api/v1/ffmpeg/batch-transcode
{
  "files": [
    ["input1.mp4", "output1.mp4"],
    ["input2.mp4", "output2.mp4"]
  ],
  "max_concurrent": 2
}

# Get video info
GET /api/v1/ffmpeg/info/path/to/video.mp4

# Concatenate videos
POST /api/v1/ffmpeg/concatenate
{
  "video_paths": ["video1.mp4", "video2.mp4"],
  "output_path": "combined.mp4"
}
```

### Python Usage

```python
from backend.services.ffmpeg_service import FFmpegService, PlatformPreset

service = FFmpegService()
await service.initialize()

# Check detected GPU
print(f"GPU: {service.detected_gpu}")
print(f"Optimal encoder: {service.get_optimal_encoder().value}")

# Optimize for TikTok
success = await service.optimize_for_platform(
    input_path="input.mp4",
    output_path="output_tiktok.mp4",
    platform=PlatformPreset.TIKTOK,
    quality="balanced"
)

# Get encoding settings
settings = service.get_encoding_settings(
    platform=PlatformPreset.TIKTOK,
    quality="balanced"
)
```

---

## Configuration

### Environment Variables

```bash
# OpenRouter API Key
OPENROUTER_API_KEY=your-key-here

# Pexels API Key
PEXELS_API_KEY=your-key-here

# Pixabay API Key
PIXABAY_API_KEY=your-key-here
```

### Config.toml Settings

```toml
[settings.tts]
voice_choice = "edgetts"  # Use Edge TTS as default
edge_voice = "en-US-JennyNeural"  # Default Edge voice

[settings.ffmpeg]
encoder = "nvidia"  # auto-detects hardware
quality_preset = "balanced"  # fast, balanced, quality
```

---

## Installation

### Install Edge TTS
```bash
pip install edge-tts==6.1.12
```

### Install All New Dependencies
```bash
pip install aiohttp==3.9.5 edge-tts==6.1.12
```

---

## API Summary

All new endpoints are under `/api/v1/`:

| Endpoint | Description |
|----------|-------------|
| `/tts/edge/*` | Edge TTS endpoints |
| `/llm/*` | OpenRouter LLM endpoints |
| `/materials/*` | Pexels/Pixabay endpoints |
| `/ffmpeg/*` | FFmpeg optimization endpoints |

---

## Cost Comparison

| Service | Old Cost | New Cost | Savings |
|---------|----------|----------|---------|
| TTS (ElevenLabs) | $5-50/month | **FREE** | 100% |
| LLM (OpenAI) | $10-100/month | **FREE** | 100% |
| Stock Videos | $15-50/month | **FREE** | 100% |
| **Total** | $30-200/month | **$0** | **100%** |

---

## Notes

1. **Edge TTS** requires internet connection (online service)
2. **OpenRouter** free tier has rate limits but no hard caps
3. **Pexels/Pixabay** have API rate limits on free tiers
4. **FFmpeg hardware acceleration** requires compatible GPU
5. All services work independently - use only what you need

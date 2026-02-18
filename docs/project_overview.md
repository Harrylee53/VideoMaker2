# Reddit Video Maker Bot - Project Overview

## What This Project Is

The **Reddit Video Maker Bot** is a comprehensive Python application that automatically creates narrated, vertical video clips from Reddit threads. The bot scrapes Reddit posts, converts text to speech, takes screenshots of the content, and composites everything into engaging short-form videos suitable for platforms like TikTok, YouTube Shorts, and Instagram Reels.

## Core Functionality

### Video Generation Pipeline
The bot follows a 4-step automated pipeline:

1. **Reddit Content Discovery**: Uses the PRAW (Python Reddit API Wrapper) to fetch threads from specified subreddits
2. **Text-to-Speech Conversion**: Converts post titles and comments to audio narration using multiple TTS engines
3. **Visual Content Creation**: Takes screenshots of Reddit posts using Playwright browser automation
4. **Video Composition**: Combines screenshots, audio narration, and background music/video into final videos using MoviePy and FFmpeg

### Multi-Platform Upload System
The bot supports automatic uploads to major social media platforms:
- **YouTube** (via YouTube Data API v3)
- **TikTok** (via browser automation and session management)
- **Instagram** (via Facebook Graph API)
- **Facebook** (via Facebook Graph API)

### Text-to-Speech Engines
Supports multiple TTS providers for flexible voice options:
- **Google Text-to-Speech (gTTS)**: Free, online TTS
- **Piper TTS**: High-quality offline TTS with downloadable voice models
- **ElevenLabs**: Premium AI voices via API
- **AWS Polly**: Professional-grade voices via Amazon Web Services
- **TikTok TTS**: Uses TikTok's internal TTS service
- **pyttsx3**: System-native TTS voices
- **Streamlabs Polly**: Alternative AWS Polly wrapper

## Architecture Overview

### Directory Structure
```
├── main.py                 # CLI entry point and main pipeline orchestration
├── GUInew_optimized.py     # Tkinter-based desktop GUI application
├── launcher.py             # Cross-platform application launcher
├── backend/                # FastAPI web API server
├── frontend/               # React web frontend (optional web interface)
├── video_creation/         # Core video generation modules
│   ├── background.py       # Background video/audio processing
│   ├── final_video.py      # Video composition and rendering
│   ├── screenshot_downloader.py  # Reddit post screenshot capture
│   ├── voices.py           # TTS audio generation coordination
│   └── platform_renderer.py # Multi-platform video optimization
├── uploads/                # Social media upload system
│   ├── workflow.py         # Upload job queue and orchestration
│   ├── manager.py          # Platform-specific upload managers
│   ├── youtube.py          # YouTube Data API integration
│   ├── tiktok.py           # TikTok upload automation
│   ├── instagram.py        # Instagram/Facebook API integration
│   └── credential_flows.py # Automated authentication flows
├── TTS/                    # Text-to-speech engine implementations
├── config/                 # Modular configuration system
├── utils/                  # Shared utilities and helpers
├── reddit/                 # Reddit API integration
├── tests/                  # Comprehensive test suite
└── diagnostics/            # System diagnostics and health checks
```

### Key Components

#### Configuration Management
- **Modular Config System**: Splits configuration across focused TOML files (App, VideoGenerator, TTS, Reddit, Background, Compilations, Upload)
- **Legacy Compatibility**: Maintains backward compatibility with single `config.toml` file
- **Automatic Migration**: Guides users through config modernization

#### Video Creation Pipeline
- **Lazy Loading**: Heavy dependencies (MoviePy, PRAW, Playwright) load on-demand for fast startup
- **Platform Optimization**: Renders platform-specific video variants (YouTube Shorts, TikTok, Instagram)
- **Background Assets**: Downloads and processes background videos/audio from YouTube or arbitrary URLs

#### Upload Workflow
- **Event-Driven Architecture**: Asynchronous job queue with progress tracking
- **Credential Automation**: Browser-driven OAuth flows for seamless authentication
- **Multi-Threading**: Parallel upload workers for efficient processing
- **Error Recovery**: Robust retry logic and failure handling

#### User Interfaces
- **Desktop GUI**: Feature-rich Tkinter application with tabbed interface
- **Web Interface**: Optional FastAPI + React web dashboard
- **CLI Tools**: Command-line interface for automation and scripting

## Technical Stack

### Core Dependencies
- **Python 3.10+**: Primary programming language
- **MoviePy**: Video editing and composition
- **FFmpeg**: Video/audio processing backend
- **Playwright**: Browser automation for screenshots and authentication
- **PRAW**: Reddit API integration
- **FastAPI**: Web API framework
- **Rich**: Terminal UI and formatting

### TTS Dependencies
- **gTTS**: Google Translate TTS API
- **Piper TTS**: Local neural TTS with high-quality voices
- **ElevenLabs API**: Premium AI voice synthesis
- **AWS Polly**: Cloud-based professional TTS
- **TikTok TTS**: Platform-native voice synthesis

### Upload Dependencies
- **Google API Client**: YouTube Data API v3 integration
- **Facebook SDK**: Instagram and Facebook Graph API
- **Browser Automation**: Playwright for TikTok authentication flows

### Optional AI/ML Features
- **spaCy + Transformers**: AI-powered post similarity filtering
- **Sentence Transformers**: Semantic text understanding for content selection

## Key Features

### Content Processing
- **Thread Selection**: Automated or manual Reddit thread selection
- **Comment Filtering**: Configurable comment inclusion/exclusion rules
- **Text Cleaning**: Automatic text normalization and emoji handling
- **Multi-language Support**: Translation capabilities via multiple APIs

### Video Production
- **Vertical Format**: Optimized for mobile viewing (9:16 aspect ratio)
- **Platform Variants**: Different video specs for each target platform
- **Background Integration**: Seamless video/audio background overlay
- **Quality Optimization**: GPU acceleration support for faster rendering

### Upload Automation
- **OAuth Integration**: Secure, automated authentication flows
- **Batch Processing**: Queue multiple videos for upload
- **Progress Tracking**: Real-time upload status and error reporting
- **Platform Optimization**: Platform-specific metadata and formatting

### User Experience
- **Accessibility**: Screen reader support, high contrast themes, keyboard navigation
- **Progress Visualization**: Detailed progress bars and status updates
- **Error Handling**: Comprehensive error reporting with actionable guidance
- **Configuration GUI**: Visual configuration editor with validation

## Development & Testing

### Testing Infrastructure
- **pytest Framework**: Comprehensive unit and integration tests
- **Mock Systems**: Isolated testing of external API dependencies
- **Diagnostic Tools**: Built-in system health checks and troubleshooting
- **Performance Monitoring**: Upload workflow analytics and debugging

### Build System
- **PyInstaller**: Cross-platform executable generation
- **Docker Support**: Containerized deployment options
- **CI/CD Ready**: Automated testing and build pipelines

## Configuration & Deployment

### Configuration Modes
- **Legacy Mode**: Single `config.toml` file (backward compatible)
- **Modular Mode**: Split configuration across focused TOML files
- **GUI Configuration**: Visual configuration editor
- **Environment Variables**: Runtime configuration overrides

### Deployment Options
- **Standalone Executable**: PyInstaller-built binaries for easy distribution
- **Python Package**: Traditional pip installation
- **Docker Container**: Isolated container deployment
- **Web Service**: FastAPI backend with React frontend

## Community & Support

### Documentation
- **Comprehensive README**: Setup and usage guides
- **API Documentation**: Technical reference for developers
- **Changelog**: Detailed change history and migration guides
- **Troubleshooting**: Common issues and solutions

### Development
- **Open Source**: MIT licensed for community contributions
- **GitHub Repository**: Full version control and issue tracking
- **Discord Community**: User support and discussion
- **Regular Updates**: Active maintenance and feature development

## Project Goals

The Reddit Video Maker Bot aims to democratize content creation by:
- **Automating Tedious Tasks**: Converting manual video creation workflows to automated processes
- **Multi-Platform Distribution**: Enabling creators to reach audiences across multiple social platforms
- **Quality Content Generation**: Producing engaging, narrated video content from text-based discussions
- **Flexible Configuration**: Supporting diverse use cases through comprehensive customization options

This project represents a complete solution for automated social media content creation, combining web scraping, AI-powered content processing, video production, and multi-platform distribution into a single, user-friendly application.

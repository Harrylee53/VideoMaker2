import re
from pathlib import Path
from typing import Dict, Tuple

import toml
from rich.console import Console

from utils.console import handle_input

console = Console()
config = dict  # autocomplete

# Define validation rules based on debug output
checks = {
    "reddit.creds.client_id": {
        "optional": False,
        "nmin": 12,
        "nmax": 30,
        "explanation": "The ID of your Reddit app of SCRIPT type",
        "example": "fFAGRNJru1FTz70BzhT3Zg",
        "regex": "^[-a-zA-Z0-9._~+/]+=*$",
        "input_error": "The client ID can only contain printable characters.",
        "oob_error": "The ID should be over 12 and under 30 characters, double check your input.",
    },
    "reddit.creds.client_secret": {
        "optional": False,
        "nmin": 20,
        "nmax": 40,
        "explanation": "The SECRET of your Reddit app of SCRIPT type",
        "example": "fFAGRNJru1FTz70BzhT3Zg",
        "regex": "^[-a-zA-Z0-9._~+/]+=*$",
        "input_error": "The client ID can only contain printable characters.",
        "oob_error": "The secret should be over 20 and under 40 characters, double check your input.",
    },
    "reddit.creds.username": {
        "optional": False,
        "nmin": 3,
        "nmax": 20,
        "explanation": "The username of your reddit account",
        "example": "JasonLovesDoggo",
        "regex": "^[-_0-9a-zA-Z]+$",
        "oob_error": "A username HAS to be between 3 and 20 characters",
    },
    "reddit.creds.password": {
        "optional": False,
        "nmin": 8,
        "explanation": "The password of your reddit account",
        "example": "fFAGRNJru1FTz70BzhT3Zg",
        "oob_error": "Password too short",
    },
    "reddit.creds.2fa": {
        "optional": True,
        "type": "bool",
        "options": [True, False],
        "default": False,
        "explanation": "Whether you have Reddit 2FA enabled, Valid options are True and False",
        "example": True,
    },
    "reddit.thread.random": {
        "optional": True,
        "options": [True, False],
        "default": False,
        "type": "bool",
        "explanation": "If set to no, it will ask you a thread link to extract the thread, if yes it will randomize it. Default: 'False'",
        "example": "True",
    },
    "reddit.thread.subreddit": {
        "optional": False,
        "regex": "[_0-9a-zA-Z\\+]+$",
        "nmin": 3,
        "explanation": "What subreddit to pull posts from, the name of the sub, not the URL. You can have multiple subreddits, add an + with no spaces.",
        "example": "AskReddit+Redditdev",
        "oob_error": "A subreddit name HAS to be between 3 and 20 characters",
    },
    "reddit.thread.post_id": {
        "optional": True,
        "default": "",
        "regex": "^((?!://|://)[+a-zA-Z0-9])*$",
        "explanation": "Used if you want to use a specific post.",
        "example": "urdtfx",
    },
    "reddit.thread.max_comment_length": {
        "default": 500,
        "optional": False,
        "nmin": 10,
        "nmax": 10000,
        "type": "int",
        "explanation": "max number of characters a comment can have. default is 500",
        "example": 500,
        "oob_error": "the max comment length should be between 10 and 10000",
    },
    "reddit.thread.min_comment_length": {
        "default": 1,
        "optional": True,
        "nmin": 0,
        "nmax": 10000,
        "type": "int",
        "explanation": "min_comment_length number of characters a comment can have. default is 0",
        "example": 50,
        "oob_error": "the max comment length should be between 1 and 100",
    },
    "reddit.thread.post_lang": {
        "default": "",
        "optional": True,
        "explanation": "The language you would like to translate to.",
        "example": "es-cr",
        "options": [
            "", "af", "ak", "am", "ar", "as", "ay", "az", "be", "bg", "bho", "bm",
            "bn", "bs", "ca", "ceb", "ckb", "co", "cs", "cy", "da", "de", "doi",
            "dv", "ee", "el", "en", "en-US", "eo", "es", "et", "eu", "fa", "fi",
            "fr", "fy", "ga", "gd", "gl", "gn", "gom", "gu", "ha", "haw", "hi",
            "hmn", "hr", "ht", "hu", "hy", "id", "ig", "ilo", "is", "it", "iw",
            "ja", "jw", "ka", "kk", "km", "kn", "ko", "kri", "ku", "ky", "la",
            "lb", "lg", "ln", "lo", "lt", "lus", "lv", "mai", "mg", "mi", "mk",
            "ml", "mn", "mni-Mtei", "mr", "ms", "mt", "my", "ne", "nl", "no",
            "nso", "ny", "om", "or", "pa", "pl", "ps", "pt", "qu", "ro", "ru",
            "rw", "sa", "sd", "si", "sk", "sl", "sm", "sn", "so", "sq", "sr",
            "st", "su", "sv", "sw", "ta", "te", "tg", "th", "ti", "tk", "tl",
            "tr", "ts", "tt", "ug", "uk", "ur", "uz", "vi", "xh", "yi", "yo",
            "zh-CN", "zh-TW", "zu"
        ],
    },
    "reddit.thread.min_comments": {
        "default": 20,
        "optional": False,
        "nmin": 10,
        "type": "int",
        "explanation": "The minimum number of comments a post should have to be included. default is 20",
        "example": 29,
        "oob_error": "the minimum number of comments should be between 15 and 999999",
    },
    "ai.ai_similarity_enabled": {
        "optional": True,
        "options": [True, False],
        "default": False,
        "type": "bool",
        "explanation": "Threads read from Reddit are sorted based on their similarity to the keywords given below",
    },
    "ai.ai_similarity_keywords": {
        "optional": True,
        "type": "str",
        "example": "Elon Musk, Twitter, Stocks",
        "explanation": "Every keyword or even sentence, separated with comma, is used to sort the reddit threads based on similarity",
    },
    "settings.allow_nsfw": {
        "optional": False,
        "type": "bool",
        "default": False,
        "example": False,
        "options": [True, False],
        "explanation": "Whether to allow NSFW content, True or False",
    },
    "settings.theme": {
        "optional": False,
        "default": "dark",
        "example": "light",
        "options": ["dark", "light", "transparent"],
        "explanation": "Sets the Reddit theme, either LIGHT or DARK. For story mode you can also use a transparent background.",
    },
    "settings.times_to_run": {
        "optional": False,
        "default": 1,
        "example": 2,
        "explanation": "Used if you want to run multiple times. Set to an int e.g. 4 or 29 or 1",
        "type": "int",
        "nmin": 1,
        "oob_error": "It's very hard to run something less than once.",
    },
    "settings.opacity": {
        "optional": False,
        "default": 0.9,
        "example": 0.8,
        "explanation": "Sets the opacity of the comments when overlayed over the background",
        "type": "float",
        "nmin": 0,
        "nmax": 1,
        "oob_error": "The opacity HAS to be between 0 and 1",
        "input_error": "The opacity HAS to be a decimal number between 0 and 1",
    },
    "settings.storymode": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": False,
        "options": [True, False],
        "explanation": "Only read out title and post content, great for subreddits with stories",
    },
    "settings.storymodemethod": {
        "optional": True,
        "default": 1,
        "example": 1,
        "explanation": "Style that's used for the storymode. Set to 0 for single picture display in whole video, set to 1 for fancy looking video ",
        "type": "int",
        "nmin": 0,
        "oob_error": "It's very hard to run something less than once.",
        "options": [0, 1],
    },
    "settings.storymode_max_length": {
        "optional": True,
        "default": 1000,
        "example": 1000,
        "explanation": "Max length of the storymode video in characters. 200 characters are approximately 50 seconds.",
        "type": "int",
        "nmin": 1,
        "oob_error": "It's very hard to make a video under a second.",
    },
    "settings.resolution_w": {
        "optional": False,
        "default": 1080,
        "example": 1440,
        "explanation": "Sets the width in pixels of the final video",
        "type": "int",
    },
    "settings.resolution_h": {
        "optional": False,
        "default": 1920,
        "example": 2560,
        "explanation": "Sets the height in pixels of the final video",
        "type": "int",
    },
    "settings.zoom": {
        "optional": True,
        "default": 1,
        "example": 1.1,
        "explanation": "Sets the browser zoom level. Useful if you want the text larger.",
        "type": "float",
        "nmin": 0.1,
        "nmax": 2,
        "oob_error": "The text is really difficult to read at a zoom level higher than 2",
    },
    "settings.channel_name": {
        "optional": True,
        "default": "Reddit Tales",
        "example": "Reddit Stories",
        "explanation": "Sets the channel name for the video",
    },
    "settings.background.background_video": {
        "optional": True,
        "default": "minecraft",
        "example": "rocket-league",
        "options": [
            "minecraft", "gta", "rocket-league", "motor-gta", "csgo-surf",
            "cluster-truck", "minecraft-2", "multiversus", "fall-guys", "steep", "", "arsenal"
        ],
        "explanation": "Sets the background for the video based on game name",
    },
    "settings.background.background_audio": {
        "optional": True,
        "default": "lofi",
        "example": "chill-summer",
        "options": ["lofi", "lofi-2", "chill-summer", ""],
        "explanation": "Sets the background audio for the video",
    },
    "settings.background.background_audio_volume": {
        "optional": True,
        "type": "float",
        "nmin": 0,
        "nmax": 1,
        "default": 0.15,
        "example": 0.05,
        "explanation": "Sets the volume of the background audio. If you don't want background audio, set it to 0.",
        "oob_error": "The volume HAS to be between 0 and 1",
        "input_error": "The volume HAS to be a float number between 0 and 1",
    },
    "settings.background.enable_extra_audio": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": False,
        "explanation": "Used if you want to render another video without background audio in a separate folder",
        "input_error": "The value HAS to be true or false",
    },
    "settings.background.background_thumbnail": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": False,
        "options": [True, False],
        "explanation": "Generate a thumbnail for the video (put a thumbnail.png file in the assets/backgrounds directory.)",
    },
    "settings.background.background_thumbnail_font_family": {
        "optional": True,
        "default": "arial",
        "example": "arial",
        "explanation": "Font family for the thumbnail text",
    },
    "settings.background.background_thumbnail_font_size": {
        "optional": True,
        "type": "int",
        "default": 96,
        "example": 96,
        "explanation": "Font size in pixels for the thumbnail text",
    },
    "settings.background.background_thumbnail_font_color": {
        "optional": True,
        "default": "255,255,255",
        "example": "255,255,255",
        "explanation": "Font color in RGB format for the thumbnail text",
    },
    "settings.tts.voice_choice": {
        "optional": False,
        "default": "tiktok",
        "options": ["elevenlabs", "streamlabspolly", "tiktok", "googletranslate", "awspolly", "pyttsx"],
        "example": "tiktok",
        "explanation": "The voice platform used for TTS generation.",
    },
    "settings.tts.parallel_synthesis": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": False,
        "options": [True, False],
        "explanation": "Enable parallel TTS synthesis (only works with compatible engines like googletranslate)",
    },
    "settings.tts.max_workers": {
        "optional": True,
        "type": "int",
        "default": 4,
        "example": 4,
        "nmin": 1,
        "nmax": 16,
        "explanation": "Maximum number of concurrent TTS threads (only used when parallel_synthesis is true)",
        "oob_error": "The max_workers must be between 1 and 16",
    },
    "settings.tts.retry_attempts": {
        "optional": True,
        "type": "int",
        "default": 3,
        "example": 3,
        "nmin": 1,
        "nmax": 10,
        "explanation": "Number of retry attempts for failed TTS jobs",
        "oob_error": "The retry_attempts must be between 1 and 10",
    },
    "settings.tts.random_voice": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": False,
        "options": [True, False],
        "explanation": "Use random voice for TTS",
    },
    "settings.tts.no_emojis": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": False,
        "options": [True, False],
        "explanation": "Remove emojis from text before TTS",
    },
    "settings.tts.silence_duration": {
        "optional": True,
        "type": "float",
        "default": 0.5,
        "example": 0.5,
        "nmin": 0.0,
        "nmax": 10.0,
        "explanation": "Duration of silence between audio clips in seconds",
        "oob_error": "The silence_duration must be between 0 and 10 seconds",
    },
    "settings.playwright.reuse_browser": {
        "optional": True,
        "type": "bool",
        "default": False,
        "example": True,
        "options": [True, False],
        "explanation": "Reuse Playwright browser across multiple runs for better performance",
    },
    "settings.playwright.launch_timeout": {
        "optional": True,
        "type": "int",
        "default": 30000,
        "example": 60000,
        "nmin": 0,
        "nmax": 120000,
        "explanation": "Browser launch timeout in milliseconds (0-120000)",
        "oob_error": "The launch_timeout must be between 0 and 120000 milliseconds",
    },
    "settings.ffmpeg.preset": {
        "optional": True,
        "default": "medium",
        "example": "medium",
        "options": ["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"],
        "explanation": "CPU encoder preset for libx264 (faster = lower quality, slower = higher quality)",
    },
    "settings.ffmpeg.crf": {
        "optional": True,
        "type": "int",
        "default": 23,
        "example": 23,
        "nmin": 0,
        "nmax": 51,
        "explanation": "Constant Rate Factor for quality (0=lossless, 51=worst quality, 23=good default)",
        "oob_error": "The CRF must be between 0 and 51",
    },
    "settings.ffmpeg.bitrate": {
        "optional": True,
        "default": "20M",
        "example": "20M",
        "explanation": "Video bitrate (e.g., '20M', '10M', '5M')",
    },
    "settings.ffmpeg.audio_bitrate": {
        "optional": True,
        "default": "192k",
        "example": "192k",
        "explanation": "Audio bitrate (e.g., '192k', '128k', '96k')",
    },
    "settings.ffmpeg.nvenc.preset": {
        "optional": True,
        "default": "p4",
        "example": "p4",
        "options": ["p1", "p2", "p3", "p4", "p5", "p6", "p7"],
        "explanation": "NVENC preset (p1=fastest, p7=slowest/best quality)",
    },
    "settings.ffmpeg.nvenc.cq": {
        "optional": True,
        "type": "int",
        "default": 23,
        "example": 23,
        "nmin": 0,
        "nmax": 51,
        "explanation": "NVENC CQ level (0-51, similar to CRF)",
        "oob_error": "The NVENC CQ must be between 0 and 51",
    },
    "settings.ffmpeg.nvenc.rc": {
        "optional": True,
        "default": "vbr",
        "example": "vbr",
        "options": ["cbr", "vbr", "cbr_fd_hq", "vbr_hq"],
        "explanation": "NVENC rate control mode",
    },
    "settings.ffmpeg.nvenc.rc_lookahead": {
        "optional": True,
        "type": "int",
        "default": 32,
        "example": 32,
        "nmin": 0,
        "nmax": 60,
        "explanation": "NVENC rate control lookahead frames",
        "oob_error": "The NVENC rc_lookahead must be between 0 and 60",
    },
    "settings.ffmpeg.nvenc.b_frames": {
        "optional": True,
        "type": "int",
        "default": 2,
        "example": 2,
        "nmin": 0,
        "nmax": 4,
        "explanation": "NVENC B-frames between I and P frames",
        "oob_error": "The NVENC b_frames must be between 0 and 4",
    },
    "settings.ffmpeg.nvenc.surfaces": {
        "optional": True,
        "type": "int",
        "default": 64,
        "example": 64,
        "nmin": 16,
        "nmax": 256,
        "explanation": "NVENC decode surfaces for GPU memory management",
        "oob_error": "The NVENC surfaces must be between 16 and 256",
    },
    "settings.ffmpeg.qsv.preset": {
        "optional": True,
        "default": "medium",
        "example": "medium",
        "options": ["veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"],
        "explanation": "Intel QSV preset (faster = lower quality, slower = higher quality)",
    },
    "settings.ffmpeg.qsv.cq": {
        "optional": True,
        "type": "int",
        "default": 23,
        "example": 23,
        "nmin": 0,
        "nmax": 51,
        "explanation": "Intel QSV CQ level (0-51, similar to CRF)",
        "oob_error": "The QSV CQ must be between 0 and 51",
    },
    "settings.ffmpeg.qsv.look_ahead": {
        "optional": True,
        "type": "bool",
        "default": True,
        "example": True,
        "options": [True, False],
        "explanation": "Enable Intel QSV look ahead",
    },
    "settings.ffmpeg.qsv.b_frames": {
        "optional": True,
        "type": "int",
        "default": 2,
        "example": 2,
        "nmin": 0,
        "nmax": 4,
        "explanation": "Intel QSV B-frames between I and P frames",
        "oob_error": "The QSV b_frames must be between 0 and 4",
    },
    "settings.ffmpeg.qsv.async_depth": {
        "optional": True,
        "type": "int",
        "default": 4,
        "example": 4,
        "nmin": 1,
        "nmax": 8,
        "explanation": "Intel QSV asynchronous depth for parallel processing",
        "oob_error": "The QSV async_depth must be between 1 and 8",
    },
    "settings.ffmpeg.videotoolbox.preset": {
        "optional": True,
        "default": "medium",
        "example": "medium",
        "options": ["medium", "slow", "slower", "veryslow"],
        "explanation": "Apple VideoToolbox preset (faster = lower quality, slower = higher quality)",
    },
    "settings.ffmpeg.videotoolbox.cq": {
        "optional": True,
        "type": "int",
        "default": 23,
        "example": 23,
        "nmin": 0,
        "nmax": 51,
        "explanation": "Apple VideoToolbox CQ level (0-51, similar to CRF)",
        "oob_error": "The VideoToolbox CQ must be between 0 and 51",
    },
    "settings.ffmpeg.videotoolbox.b_frames": {
        "optional": True,
        "type": "int",
        "default": 2,
        "example": 2,
        "nmin": 0,
        "nmax": 4,
        "explanation": "Apple VideoToolbox B-frames between I and P frames",
        "oob_error": "The VideoToolbox b_frames must be between 0 and 4",
    },
    "settings.ffmpeg.videotoolbox.realtime": {
        "optional": True,
        "type": "bool",
        "default": True,
        "example": True,
        "options": [True, False],
        "explanation": "Enable Apple VideoToolbox realtime encoding (lower latency)",
    },
}


def crawl(obj: dict, func=None, path=None):
    if func is None:
        return
    if path is None:
        path = []
    for key in obj.keys():
        if type(obj[key]) is dict:
            crawl(obj[key], func, path + [key])
            continue
        func(path + [key], obj[key])


def check(value, checks, name):
    print(f"Debug: Checking {name}, value = {value}, checks = {checks}")
    def get_check_value(key, default_result):
        return checks[key] if key in checks else default_result

    incorrect = False
    if value == {}:
        incorrect = True
    if not incorrect and "type" in checks:
        try:
            value = eval(checks["type"])(value)
        except:
            incorrect = True

    # Normalize post_lang and voice_choice case
    if name == "reddit.thread.post_lang" and isinstance(value, str):
        value = value.replace('Us', 'US').replace('us', 'US').replace('Uk', 'UK').replace('uk', 'UK')
    if name == "settings.tts.voice_choice" and isinstance(value, str):
        value = value.lower()

    if (
        not incorrect and "options" in checks and value not in checks["options"]
    ):
        incorrect = True
    if (
        not incorrect
        and "regex" in checks
        and (
            (isinstance(value, str) and re.match(checks["regex"], value) is None)
            or not isinstance(value, str)
        )
    ):
        incorrect = True

    if (
        not incorrect
        and not hasattr(value, "__iter__")
        and (
            ("nmin" in checks and checks["nmin"] is not None and value < checks["nmin"])
            or ("nmax" in checks and checks["nmax"] is not None and value > checks["nmax"])
        )
    ):
        incorrect = True
    if (
        not incorrect
        and hasattr(value, "__iter__")
        and (
            ("nmin" in checks and checks["nmin"] is not None and len(value) < checks["nmin"])
            or ("nmax" in checks and checks["nmax"] is not None and len(value) > checks["nmax"])
        )
    ):
        incorrect = True

    if incorrect:
        if name == "reddit.thread.post_lang":
            value = "en-US"
            print(f"Set default post_lang to 'en-US' for {name}")
        elif name == "settings.tts.voice_choice":
            value = "googletranslate"
            print(f"Set default voice_choice to 'googletranslate' for {name}")
        else:
            value = handle_input(
                message=f"{name}=",
                default=get_check_value("default", ""),
                optional=get_check_value("optional", False),
                extra_info=get_check_value("explanation", ""),
                options=get_check_value("options", None),
                check_type=get_check_value("type", False),
                match=get_check_value("regex", ""),
                err_message=get_check_value("input_error", ""),
                nmin=get_check_value("nmin", None),
                nmax=get_check_value("nmax", None),
                oob_error=get_check_value("oob_error", ""),
            )
    return value


def crawl_and_check(toml_dict: dict, path: list, checks: dict):
    for key in toml_dict:
        new_path = path + [key]
        new_key = ".".join(new_path)
        if type(toml_dict[key]) is dict:
            crawl_and_check(toml_dict[key], new_path, checks)
        else:
            if new_key in checks:
                toml_dict[key] = check(toml_dict[key], checks[new_key], new_key)


def ensure_tts_defaults(config_dict: Dict) -> None:
    settings_dict = config_dict.setdefault("settings", {})
    tts_dict = settings_dict.setdefault("tts", {})
    tts_dict.setdefault("parallel_synthesis", False)
    tts_dict.setdefault("max_workers", 4)
    tts_dict.setdefault("retry_attempts", 3)
    tts_dict.setdefault("random_voice", False)
    tts_dict.setdefault("no_emojis", False)
    tts_dict.setdefault("silence_duration", 0.5)


def ensure_playwright_defaults(config_dict: Dict) -> None:
    settings_dict = config_dict.setdefault("settings", {})
    playwright_dict = settings_dict.setdefault("playwright", {})
    playwright_dict.setdefault("reuse_browser", False)
    playwright_dict.setdefault("launch_timeout", 30000)


def ensure_ffmpeg_defaults(config_dict: Dict) -> None:
    """Ensure FFmpeg configuration has proper defaults"""
    settings_dict = config_dict.setdefault("settings", {})
    ffmpeg_dict = settings_dict.setdefault("ffmpeg", {})
    
    # Main FFmpeg settings
    ffmpeg_dict.setdefault("preset", "medium")
    ffmpeg_dict.setdefault("crf", 23)
    ffmpeg_dict.setdefault("bitrate", "20M")
    ffmpeg_dict.setdefault("audio_bitrate", "192k")
    
    # NVENC defaults
    nvenc_dict = ffmpeg_dict.setdefault("nvenc", {})
    nvenc_dict.setdefault("preset", "p4")
    nvenc_dict.setdefault("cq", 23)
    nvenc_dict.setdefault("rc", "vbr")
    nvenc_dict.setdefault("rc_lookahead", 32)
    nvenc_dict.setdefault("b_frames", 2)
    nvenc_dict.setdefault("surfaces", 64)
    
    # QSV defaults
    qsv_dict = ffmpeg_dict.setdefault("qsv", {})
    qsv_dict.setdefault("preset", "medium")
    qsv_dict.setdefault("cq", 23)
    qsv_dict.setdefault("look_ahead", True)
    qsv_dict.setdefault("b_frames", 2)
    qsv_dict.setdefault("async_depth", 4)
    
    # VideoToolbox defaults
    videotoolbox_dict = ffmpeg_dict.setdefault("videotoolbox", {})
    videotoolbox_dict.setdefault("preset", "medium")
    videotoolbox_dict.setdefault("cq", 23)
    videotoolbox_dict.setdefault("b_frames", 2)
    videotoolbox_dict.setdefault("realtime", True)


def check_toml(template_file, config_file) -> Dict:
    global config
    config = None
    try:
        template = toml.load(template_file)
    except Exception as error:
        console.print(f"[red bold]Encountered error when trying to load {template_file}: {error}")
        return False
    try:
        config = toml.load(config_file)
        if config is None:
            config = {}
        ensure_tts_defaults(config)
        ensure_playwright_defaults(config)
        ensure_ffmpeg_defaults(config)
        print(f"Debug: Loaded voice_choice: {config.get('settings', {}).get('tts', {}).get('voice_choice', 'Not found')}")
        print(f"Debug: Loaded post_lang: {config.get('reddit', {}).get('thread', {}).get('post_lang', 'Not found')}")
    except toml.TomlDecodeError:
        console.print(
            f"""[blue]Couldn't read {config_file}.
Overwrite it?(y/n)"""
        )
        if not input().startswith("y"):
            print("Unable to read config, and not allowed to overwrite it. Giving up.")
            return False
        else:
            try:
                with open(config_file, "w") as f:
                    f.write("")
            except:
                console.print(
                    f"[red bold]Failed to overwrite {config_file}. Giving up.\nSuggestion: check {config_file} permissions for the user."
                )
                return False
    except FileNotFoundError:
        console.print(
            f"""[blue]Couldn't find {config_file}
Creating it now."""
        )
        try:
            with open(config_file, "x") as f:
                f.write("")
            config = {}
            ensure_tts_defaults(config)
            ensure_playwright_defaults(config)
            ensure_ffmpeg_defaults(config)
        except:
            console.print(
                f"[red bold]Failed to write to {config_file}. Giving up.\nSuggestion: check the folder's permissions for the user."
                )
            return False

    console.print(
        """\
[blue bold]###############################
#                             #
# Checking TOML configuration #
#                             #
###############################
If you see any prompts, that means that you have unset/incorrectly set variables, please input the correct values.\
"""
    )
    crawl(template, check_vars)
    with open(config_file, "w") as f:
        toml.dump(config, f)
    return config


def check_vars(path: list, value):
    global config
    crawl_and_check(config, path, checks)


if __name__ == "__main__":
    directory = Path().absolute()
    check_toml(f"{directory}/utils/.config.template.toml", "config.toml")

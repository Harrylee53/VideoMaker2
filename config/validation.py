"""
Configuration validation rules split by module.

This module contains the validation rules for each configuration module,
making it easier to validate individual module files.
"""

# App module validation rules
app_checks = {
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
}

# Background module validation rules
background_checks = {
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
}

# TTS module validation rules
tts_checks = {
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
}

# Video Generator module validation rules
video_generator_checks = {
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
}

# Reddit module validation rules
reddit_checks = {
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
}

# Combined checks for backward compatibility
all_checks = {}
all_checks.update(app_checks)
all_checks.update(background_checks)
all_checks.update(tts_checks)
all_checks.update(video_generator_checks)
all_checks.update(reddit_checks)

# Module to checks mapping
module_checks_map = {
    "app": app_checks,
    "background": background_checks,
    "tts": tts_checks,
    "video_generator": video_generator_checks,
    "reddit": reddit_checks,
    "compilations": {},  # No specific validations defined yet
    "upload": {},  # No specific validations defined yet
}

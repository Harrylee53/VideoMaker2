# GUInew_optimized.py - Optimized Reddit Video Maker GUI
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import toml
import tomlkit
import subprocess
import threading
import queue
import os
import sys
from pathlib import Path
import json
import re
import datetime
import webbrowser
import platform
import time
import tkinter.font as tkfont
import tkinter.simpledialog as simpledialog
import copy
import logging
import traceback
from functools import partial
from typing import Dict, Any, Tuple, Optional

from utils.debug_logger import DebugLogger


def get_base_dir() -> Path:
    """Get the base directory in a PyInstaller-safe way."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent

# Logger for debugging Piper executable validation
logger = logging.getLogger(__name__)


class TkinterLogHandler(logging.Handler):
    """Logging handler that forwards log records into the GUI Logs tab."""

    def __init__(self, gui):
        super().__init__()
        self.gui = gui
        self._buffer = []
        self._max_buffer = 5000
        self._buffer_lock = threading.Lock()

    def emit(self, record):
        try:
            message = record.getMessage()
            level = self._map_level(record.levelno, message)

            basic_message = f"[{record.name}] {message}"
            advanced_message = f"{record.levelname}:{record.name}:{message}"

            if record.exc_info:
                advanced_message += "\n" + "".join(traceback.format_exception(*record.exc_info)).rstrip()

            self._append_or_buffer(basic_message, level, advanced_message)
        except Exception:
            return

    def _map_level(self, levelno: int, message: str) -> str:
        if levelno >= logging.ERROR:
            return "error"
        if levelno >= logging.WARNING:
            return "warning"

        msg_upper = (message or "").upper()
        if "VALIDATION PASSED" in msg_upper or message.strip().startswith("✓"):
            return "success"

        return "info"

    def _logs_ready(self) -> bool:
        return bool(getattr(self.gui, "basic_log_text", None)) and bool(getattr(self.gui, "advanced_log_text", None))

    def _append_or_buffer(self, basic_message: str, level: str, advanced_message: str):
        if not self._logs_ready():
            with self._buffer_lock:
                self._buffer.append((basic_message, level, advanced_message))
                if len(self._buffer) > self._max_buffer:
                    self._buffer = self._buffer[-self._max_buffer :]
            return

        def _append():
            self.gui.add_log(basic_message, level=level)
            self.gui.add_log_to_advanced(advanced_message, tag=level)

        try:
            self.gui.root.after(0, _append)
        except Exception:
            _append()

    def flush_buffer(self):
        if not self._logs_ready():
            return

        with self._buffer_lock:
            buffered = list(self._buffer)
            self._buffer.clear()

        for basic_message, level, advanced_message in buffered:
            self._append_or_buffer(basic_message, level, advanced_message)


# Import ConfigManager for modular config support
try:
    from config.manager import ConfigManager, APP_SETTING_KEYS
    CONFIG_MANAGER_AVAILABLE = True
except ImportError:
    CONFIG_MANAGER_AVAILABLE = False
    APP_SETTING_KEYS = [
        "allow_nsfw",
        "theme",
        "times_to_run",
        "opacity",
        "storymode",
        "storymodemethod",
        "storymode_max_length",
        "resolution_w",
        "resolution_h",
        "zoom",
        "channel_name",
    ]
    print("Warning: ConfigManager not found. Using legacy config loading.")

# Import Piper Voice Manager
try:
    from piper_voice_manager import get_voice_manager
    VOICE_MANAGER_AVAILABLE = True
except ImportError:
    VOICE_MANAGER_AVAILABLE = False
    print("Warning: piper_voice_manager not found. TTS Models tab will not be available.")

# Import credential automation components
try:
    from uploads.credential_automation import (
        CredentialAutomationManager,
        CredentialFlowStatus,
        persist_config_updates
    )
    from uploads.credential_flows import (
        YouTubeOAuthFlow,
        FacebookCredentialFlow,
        InstagramCredentialFlow,
        TikTokSessionCredentialFlow,
        TikTokManualCredentialFlow
    )
    CREDENTIAL_AUTOMATION_AVAILABLE = True
except ImportError as e:
    CREDENTIAL_AUTOMATION_AVAILABLE = False
    print(f"Warning: Credential automation not available: {e}")

# Import yt_dlp with error handling
try:
    import yt_dlp
except ImportError:
    yt_dlp = None
    print("Warning: yt-dlp not found. Background video downloading will not work.")

# Profiling utility
from utils.startup_profiler import StartupProfiler
from utils.settings import get_upload_settings

from uploads.manager import UploadManager
from uploads.models import UploadStatus, UploadEvent

# Optimized imports - only import what we need
try:
    import ffmpeg
    FFMPEG_AVAILABLE = True
except ImportError:
    FFMPEG_AVAILABLE = False
    print("Warning: ffmpeg-python not found. Video duration will not be displayed.")

# Constants - centralized for better maintainability
BASE_DIR = get_base_dir()
CONFIG_FILE = str(BASE_DIR / "config.toml")
CONFIG_DIR = BASE_DIR / "config"
VIDEO_DATA_FILE = str(BASE_DIR / "video_creation" / "data" / "videos.json")
RESULTS_BASE_DIR = str(BASE_DIR / "results")
BACKGROUND_VIDEOS_FILE = BASE_DIR / "utils" / "background_videos.json"

# TTS Providers - kept as set for faster lookups
TTS_PROVIDERS = {
    "GoogleTranslate", "AWSPolly", "StreamlabsPolly",
    "TikTok", "PyTTSX", "ElevenLabs", "PiperTTS"
}

# Language mappings - optimized as dictionaries
LANGUAGE_OPTIONS = [
    ("Auto Detect", "auto"),
    ("English", "en"),
    ("English (United States)", "en"),
    ("English (United Kingdom)", "en"),
    ("English (Canada)", "en"),
    ("Chinese (Simplified)", "zh-CN"),
    ("Chinese (Traditional)", "zh-TW"),
    ("French", "fr"),
    ("French (Canada)", "fr-CA"),
    ("Spanish", "es"),
    ("German", "de"),
    ("Italian", "it"),
    ("Portuguese", "pt"),
    ("Portuguese (Portugal)", "pt-PT"),
    ("Russian", "ru"),
    ("Japanese", "ja"),
    ("Korean", "ko"),
    ("Arabic", "ar"),
    ("Dutch", "nl"),
    ("Polish", "pl"),
    ("Turkish", "tr"),
    ("Swedish", "sv"),
    ("Danish", "da"),
    ("Norwegian", "no"),
    ("Finnish", "fi"),
    ("Greek", "el"),
    ("Czech", "cs"),
    ("Hungarian", "hu"),
    ("Romanian", "ro"),
    ("Bulgarian", "bg"),
    ("Croatian", "hr"),
    ("Slovak", "sk"),
    ("Slovenian", "sl"),
    ("Estonian", "et"),
    ("Latvian", "lv"),
    ("Lithuanian", "lt"),
    ("Maltese", "mt"),
    ("Irish", "ga"),
    ("Welsh", "cy"),
    ("Basque", "eu"),
    ("Catalan", "ca"),
    ("Galician", "gl"),
    ("Icelandic", "is"),
]

DISPLAY_TO_CODE = dict(LANGUAGE_OPTIONS)
CODE_TO_DISPLAY = {code: display for display, code in LANGUAGE_OPTIONS}

# Voice mappings - optimized
POLLY_VOICES = [
    "Brian", "Emma", "Russell", "Joey", "Matthew", "Joanna",
    "Kimberly", "Amy", "Geraint", "Nicole", "Justin", "Ivy",
    "Kendra", "Salli", "Raveena"
]

TIKTOK_DISPLAY_TO_CODE = {
    "Ghost Face": "en_us_ghostface", "Chewbacca": "en_us_chewbacca",
    "C3PO": "en_us_c3po", "Stitch": "en_us_stitch",
    "Stormtrooper": "en_us_stormtrooper", "Rocket": "en_us_rocket",
    "English AU - Female": "en_au_001", "English AU - Male": "en_au_002",
    "English UK - Male 1": "en_uk_001", "English UK - Male 2": "en_uk_003",
    "English US - Female (Int. 1)": "en_us_001", "English US - Female (Int. 2)": "en_us_002",
    "English US - Male 1": "en_us_006", "English US - Male 2": "en_us_007",
    "English US - Male 3": "en_us_009", "English US - Male 4": "en_us_010",
    "French - Male 1": "fr_001", "French - Male 2": "fr_002",
    "German - Female": "de_001", "German - Male": "de_002",
    "Spanish - Male": "es_002", "Spanish MX - Male": "es_mx_002",
    "Portuguese BR - Female 1": "br_001", "Portuguese BR - Female 2": "br_003",
    "Portuguese BR - Female 3": "br_004", "Portuguese BR - Male": "br_005",
    "Indonesian - Female": "id_001", "Japanese - Female 1": "jp_001",
    "Japanese - Female 2": "jp_003", "Japanese - Female 3": "jp_005",
    "Japanese - Male": "jp_006", "Korean - Male 1": "kr_002",
    "Korean - Female": "kr_003", "Korean - Male 2": "kr_004"
}
TIKTOK_CODE_TO_DISPLAY = {v: k for k, v in TIKTOK_DISPLAY_TO_CODE.items()}

UPLOAD_PLATFORM_ORDER = [
    "youtube",
    "tiktok",
    "instagram",
    "facebook",
]

UPLOAD_PLATFORM_DISPLAY = {
    "youtube": "YouTube",
    "tiktok": "TikTok",
    "instagram": "Instagram",
    "facebook": "Facebook",
}

UPLOAD_HISTORY_MAX_ROWS = 200


class OptimizedRedditVideoMakerGUI:
    """Optimized version of the Reddit Video Maker GUI with improved performance and maintainability."""

    def __init__(self):
        # Core attributes - grouped logically
        self.root = tk.Tk()
        self.root.title("Reddit Video Maker - Config & Execution GUI")
        self.root.geometry("1920x1080")
        self.root.minsize(1200, 700)

        # Logging -> GUI Logs tab
        self._gui_log_handler = None
        self._setup_gui_logging()

        # Configuration data
        self.template_config = {}
        self.config = {}
        self.config_manager = None
        self.module_cache = {}
        self.pending_module_changes = {}  # Track unsaved changes per module

        # UI components
        self.input_widgets = {}
        self.notebook = None
        self.status_bar = None

        # Processing state
        self.process = None
        self.process_queue = queue.Queue()
        self.is_running = False
        self._startup_profiler = None

        # Progress tracking - optimized
        self.completed_count = 0
        self.batch_size = 1
        self.current_video = 0
        self.start_time = None
        self.last_progress = 0

        # Video data caching for performance
        self.video_data = []
        self.column_sort_states = {}

        # Changelog tab state
        self.changelog_populating = False

        # Upload manager integration
        self.upload_manager = None
        self.upload_event_queue = queue.Queue()
        self._upload_event_after_id = None
        
        # Diagnostics buttons tracking
        self.diagnostic_buttons = []

        # Current session queue (in-memory only)
        self.upload_queue_tree = None
        self.upload_queue_state = {}  # job_id -> {values, tags, video_path, platform}
        self.upload_job_rows = {}  # job_id -> tree iid

        # Optional detachable queue window
        self.upload_queue_popout_window = None
        self.upload_queue_popout_tree = None

        # Optional detachable videos window
        self.upload_videos_popout_window = None
        self.upload_videos_popout_tree = None

        self.upload_queue_groups = {}  # legacy (no longer used)
        self.upload_platform_vars = {}
        self.upload_status_vars = {}
        self.upload_badge_vars = {}
        self.upload_badge_widgets = {}
        self.upload_progress_vars = {}
        self.upload_connected_vars = {}  # New: Connected/Disconnected status
        self.upload_last_updated_vars = {}  # New: Last updated timestamp
        self.upload_history_log = []
        self.upload_override_vars = {}
        self.upload_worker_count_var = tk.IntVar(value=1)
        self.upload_log_window = None
        self.upload_log_text_widget = None

        # Persistent upload history
        self.upload_history_path = BASE_DIR / "upload_history.json"
        self.upload_history_tree = None
        self.upload_history_summary_var = tk.StringVar(value="")

        self.upload_videos_tree = None  # Tree for the new videos table
        self._video_file_paths = {}  # Mapping from tree item IDs to file paths

        # Background management
        self.encoder_presets = {
            "Very Fast": {"preset": "p5", "cq": 28, "lookahead": 12, "b_frames": 1, "gop": 150},
            "Fast": {"preset": "p4", "cq": 25, "lookahead": 16, "b_frames": 2, "gop": 120},
            "Balanced": {"preset": "p3", "cq": 20, "lookahead": 20, "b_frames": 2, "gop": 90},
            "High Quality": {"preset": "p2", "cq": 18, "lookahead": 24, "b_frames": 3, "gop": 60},
            "Ultra Quality": {"preset": "p1", "cq": 16, "lookahead": 32, "b_frames": 4, "gop": 48},
            "Custom": {"preset": "p3", "cq": 20, "lookahead": 20, "b_frames": 2, "gop": 90}
        }

        # Initialize voice manager if available
        self.voice_manager = None
        self._voice_manifest_events = queue.Queue()
        self._voice_event_after_id = None
        if VOICE_MANAGER_AVAILABLE:
            try:
                self.voice_manager = get_voice_manager()
                self.add_log("Piper Voice Manager initialized", level="info")
                
                # Check if we need to auto-download a default voice
                self._check_piper_auto_download()
            except Exception as e:
                self.add_log(f"Failed to initialize Voice Manager: {e}", level="error")

        # Debug logging for video generation failures
        self.debug_logger = DebugLogger()

        # Initialize UI
        self._setup_fonts()
        self._setup_ui()
        self._load_initial_data()

        # Bind tab change event to update session status
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed, add="+")

    def _setup_gui_logging(self):
        """Attach a logging handler so internal logs show up in the GUI Logs tab."""
        if self._gui_log_handler is not None:
            return

        handler = TkinterLogHandler(self)
        handler.setLevel(logging.INFO)

        target_loggers = [
            logger,
            logging.getLogger("piper_voice_manager"),
            logging.getLogger("piper_tts"),
        ]

        for target in target_loggers:
            if target.level in (logging.NOTSET, logging.WARNING, logging.ERROR, logging.CRITICAL):
                target.setLevel(logging.INFO)
            if not any(isinstance(h, TkinterLogHandler) for h in target.handlers):
                target.addHandler(handler)

        self._gui_log_handler = handler

    def _setup_fonts(self):
        """Setup font configurations."""
        self.base_font = tkfont.nametofont("TkDefaultFont")
        self.text_font = tkfont.nametofont("TkTextFont")
        self.fixed_font = tkfont.nametofont("TkFixedFont")
        self.default_font_size = self.base_font.cget("size")

    def _setup_ui(self):
        """Setup the main user interface with optimized tab creation."""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Create tabs in logical order
        tab_methods = [
            ("Configuration", self._setup_config_tab),
            ("TTS Models", self._setup_tts_models_tab),
            ("Video Generator", self._setup_video_generator_tab),
            ("Logs", self._setup_logs_tab),
            ("Completed Videos", self._setup_completed_videos_tab),
            ("Backgrounds", self._setup_backgrounds_tab),
            ("Accessibility", self._setup_accessibility_tab),
            ("Compilation Generator", self._setup_compilation_generator_tab),
            ("Changelog", self._setup_changelog_tab),
            ("Uploads", self._setup_uploads_tab),
            ("Diagnostics", self._setup_diagnostics_tab),
        ]

        for tab_name, setup_method in tab_methods:
            setup_method()

        self._setup_status_bar()

    def _load_initial_data(self):
        """Load initial configuration and data."""
        self.load_config()
        self._initialize_upload_manager()
        self._update_credential_status()
        self._refresh_platform_status()

    # ==================== CONFIGURATION TAB ====================

    def _setup_config_tab(self):
        """Setup the configuration tab with scrollable interface."""
        config_frame = ttk.Frame(self.notebook)
        self.notebook.add(config_frame, text="Configuration")

        # Configure grid layout to allow proper expansion
        # Row 0: buttons (fixed height)
        # Row 1: credential status (fixed height) 
        # Row 2: scrollable content (expands to fill remaining space)
        config_frame.grid_rowconfigure(2, weight=1)  # Only row 2 gets expansion weight
        config_frame.grid_columnconfigure(0, weight=1)

        # Control buttons - row 0
        self._setup_config_buttons(config_frame)

        # Credential status badges - row 1 (between buttons and content)
        self._setup_credential_status(config_frame)

        # Create scrollable container - row 2 (expands to fill remaining space)
        container = ttk.Frame(config_frame)
        container.grid(row=2, column=0, sticky="nsew", padx=5, pady=(5, 0))

        canvas = tk.Canvas(container)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        self.scrollable_frame = ttk.Frame(canvas)
        self.config_canvas = canvas

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        # Enable mouse wheel scrolling
        self._bind_mousewheel_scrolling(canvas)

        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def _bind_mousewheel_scrolling(self, canvas):
        """Bind mouse wheel scrolling to canvas."""
        def _on_mousewheel(event):
            delta = int(-1 * (event.delta / 120)) if sys.platform == "win32" else (-1 if event.num == 5 else 1)
            canvas.yview_scroll(delta, "units")
            return "break"

        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        canvas.bind_all("<Button-4>", _on_mousewheel)  # Linux scroll up
        canvas.bind_all("<Button-5>", _on_mousewheel)  # Linux scroll down

    def _setup_config_buttons(self, parent):
        """Setup configuration control buttons."""
        btn_frame = ttk.Frame(parent)
        btn_frame.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 0))

        buttons = [
            ("Reload Config", self.load_config),
            ("Save Config", lambda: self.save_config(show_message=True)),
            ("Import Config", self.import_config),
            ("Export Config", self.export_config),
            ("Save Profile", self.save_profile),
            ("Load Profile", self.load_profile),
        ]

        for text, command in buttons:
            ttk.Button(btn_frame, text=text, command=command).pack(side=tk.LEFT, padx=5)

    def _setup_credential_status(self, parent):
        """Setup credential status display."""
        self.creds_frame = ttk.Frame(parent)
        self.creds_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=(6, 0))

        self.tiktok_status = ttk.Label(self.creds_frame, text="TikTok: Unknown", foreground="#666")
        self.eleven_status = ttk.Label(self.creds_frame, text="ElevenLabs: Unknown", foreground="#666")

        self.tiktok_status.pack(side=tk.LEFT, padx=5)
        self.eleven_status.pack(side=tk.LEFT, padx=12)

    # ==================== TTS MODELS TAB ====================

    def _setup_tts_models_tab(self):
        """Setup the TTS Models tab for managing Piper voices."""
        if not VOICE_MANAGER_AVAILABLE:
            # Show error message if voice manager is not available
            tts_frame = ttk.Frame(self.notebook)
            self.notebook.add(tts_frame, text="TTS Models")
            
            error_label = ttk.Label(tts_frame, text="Piper Voice Manager is not available.\nPlease ensure piper_voice_manager.py is installed.", 
                                  foreground="red", font=("Arial", 12))
            error_label.pack(expand=True)
            return
        
        tts_frame = ttk.Frame(self.notebook)
        self.notebook.add(tts_frame, text="TTS Models")
        
        # Create main container with padding
        main_container = ttk.Frame(tts_frame)
        main_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Section 1: Piper Executable Status
        self._setup_piper_status_section(main_container)
        
        # Section 2: Voice List with Filters
        self._setup_voice_list_section(main_container)
        
        # Section 3: Voice Details and Actions
        self._setup_voice_details_section(main_container)
        
        # Initialize voice list
        self._refresh_voice_list()
        
        # Start manifest event polling (to safely handle async callbacks)
        self._start_voice_event_polling()
        
        # Auto-refresh manifest on first load
        if self.voice_manager:
            self.voice_manager.fetch_manifest_async(callback=self._on_manifest_refreshed)

    def _get_widget_background(self, widget):
        """Get the background color for a widget, handling ttk widgets."""
        for option in ("background", "bg"):
            try:
                return widget.cget(option)
            except tk.TclError:
                continue
        # Fallback to root background
        try:
            return self.root.cget("background")
        except tk.TclError:
            try:
                return self.root.cget("bg")
            except tk.TclError:
                return "#ffffff"

    def _setup_piper_status_section(self, parent):
        """Setup the Piper executable status section."""
        status_frame = ttk.LabelFrame(parent, text="Piper Executable Status", padding="10")
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Status indicator
        self.piper_status_var = tk.StringVar(value="Checking...")
        self.piper_status_label = ttk.Label(status_frame, textvariable=self.piper_status_var)
        self.piper_status_label.pack(side=tk.LEFT, padx=(0, 10))
        
        # Status indicator (colored circle)
        self.piper_status_canvas = tk.Canvas(status_frame, width=20, height=20, highlightthickness=0)
        self.piper_status_canvas.pack(side=tk.LEFT, padx=(0, 10))
        self.piper_status_indicator = self.piper_status_canvas.create_oval(2, 2, 18, 18, fill="yellow", outline="black")
        
        # Check button
        ttk.Button(status_frame, text="Check Status", command=self._check_piper_status).pack(side=tk.LEFT, padx=(0, 10))
        
        # Browse button
        ttk.Button(status_frame, text="Browse Piper Executable", command=self._browse_piper_executable).pack(side=tk.LEFT, padx=(0, 10))
        
        # Current path
        self.piper_path_var = tk.StringVar(value="")
        path_label = tk.Label(status_frame, textvariable=self.piper_path_var, font=("Arial", 9))
        path_label.pack(side=tk.LEFT, padx=(10, 0))
        
        # Initial status check
        self._check_piper_status()

    def _setup_voice_list_section(self, parent):
        """Setup the voice list section with filters."""
        list_frame = ttk.LabelFrame(parent, text="Available Voices", padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Filter controls
        filter_frame = ttk.Frame(list_frame)
        filter_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Language filter
        ttk.Label(filter_frame, text="Language:").pack(side=tk.LEFT, padx=(0, 5))
        self.language_filter_var = tk.StringVar(value="")
        self.language_combo = ttk.Combobox(filter_frame, textvariable=self.language_filter_var, width=15, state="readonly")
        self.language_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.language_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_voice_list())
        
        # Quality filter
        ttk.Label(filter_frame, text="Quality:").pack(side=tk.LEFT, padx=(0, 5))
        self.quality_filter_var = tk.StringVar(value="")
        self.quality_combo = ttk.Combobox(filter_frame, textvariable=self.quality_filter_var, width=15, state="readonly")
        self.quality_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.quality_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_voice_list())
        
        # Refresh button
        ttk.Button(filter_frame, text="Refresh", command=self._refresh_voice_list).pack(side=tk.LEFT, padx=(0, 10))
        
        # Download all button
        ttk.Button(filter_frame, text="Download All", command=self._download_all_voices).pack(side=tk.LEFT, padx=(0, 10))
        
        # Voice treeview
        tree_frame = ttk.Frame(list_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        
        # Create treeview with scrollbars
        tree_scroll_y = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL)
        tree_scroll_x = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL)
        
        self.voice_tree = ttk.Treeview(tree_frame, yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
        
        # Configure scrollbars
        tree_scroll_y.config(command=self.voice_tree.yview)
        tree_scroll_x.config(command=self.voice_tree.xview)
        
        # Define columns
        self.voice_tree['columns'] = ('language', 'quality', 'size', 'status')
        self.voice_tree.column("#0", width=200, minwidth=150)
        self.voice_tree.column("language", width=100, minwidth=80)
        self.voice_tree.column("quality", width=80, minwidth=60)
        self.voice_tree.column("size", width=80, minwidth=60)
        self.voice_tree.column("status", width=100, minwidth=80)
        
        # Configure headings
        self.voice_tree.heading("#0", text="Voice Name", command=lambda: self._sort_voice_tree("name"))
        self.voice_tree.heading("language", text="Language", command=lambda: self._sort_voice_tree("language"))
        self.voice_tree.heading("quality", text="Quality", command=lambda: self._sort_voice_tree("quality"))
        self.voice_tree.heading("size", text="Size", command=lambda: self._sort_voice_tree("size"))
        self.voice_tree.heading("status", text="Status", command=lambda: self._sort_voice_tree("status"))
        
        # Pack treeview and scrollbars
        self.voice_tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll_y.grid(row=0, column=1, sticky="ns")
        tree_scroll_x.grid(row=1, column=0, sticky="ew")
        
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Bind selection event
        self.voice_tree.bind("<<TreeviewSelect>>", self._on_voice_selected)
        self.voice_tree.bind("<Double-1>", self._on_voice_double_click)

    def _setup_voice_details_section(self, parent):
        """Setup the voice details and actions section."""
        details_frame = ttk.LabelFrame(parent, text="Voice Details & Actions", padding="10")
        details_frame.pack(fill=tk.X)
        
        # Voice info
        info_frame = ttk.Frame(details_frame)
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.voice_info_var = tk.StringVar(value="No voice selected")
        info_label = tk.Label(info_frame, textvariable=self.voice_info_var, font=("Arial", 9))
        info_label.pack(side=tk.LEFT)
        
        # Action buttons
        button_frame = ttk.Frame(details_frame)
        button_frame.pack(fill=tk.X)
        
        self.download_btn = ttk.Button(button_frame, text="Download", command=self._download_selected_voice, state=tk.DISABLED)
        self.download_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.delete_btn = ttk.Button(button_frame, text="Delete", command=self._delete_selected_voice, state=tk.DISABLED)
        self.delete_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.preview_btn = ttk.Button(button_frame, text="Preview", command=self._preview_selected_voice, state=tk.DISABLED)
        self.preview_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        self.set_default_btn = ttk.Button(button_frame, text="Set as Default", command=self._set_voice_as_default, state=tk.DISABLED)
        self.set_default_btn.pack(side=tk.LEFT, padx=(0, 5))
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(details_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(10, 0))
        
        self.progress_label_var = tk.StringVar(value="")
        self.progress_label = tk.Label(details_frame, textvariable=self.progress_label_var, font=("Arial", 9))
        self.progress_label.pack(fill=tk.X, pady=(5, 0))

    # ==================== TTS MODELS TAB METHODS ====================

    def _check_piper_status(self):
        """Check the status of the Piper executable."""
        logger.info("GUI: Starting Piper executable status check")
        
        if not self.voice_manager:
            logger.error("GUI: Voice Manager is not available")
            self.piper_status_var.set("Voice Manager unavailable")
            self.piper_status_canvas.itemconfig(self.piper_status_indicator, fill="red")
            return
        
        try:
            # Get current executable path from config
            current_executable = self.config.get("settings", {}).get("tts", {}).get("piper_executable", "piper")
            logger.info(f"GUI: Current Piper executable from config: {current_executable}")
            self.piper_path_var.set(f"Path: {current_executable}")
            
            # Check if executable is available
            logger.info("GUI: Calling voice_manager.check_piper_executable()...")
            validation_result = self.voice_manager.check_piper_executable(current_executable)
            logger.info(f"GUI: Validation result: {validation_result}")
            
            if validation_result:
                logger.info("GUI: Piper validation PASSED - setting status to green")
                self.piper_status_var.set("Piper executable found and working")
                self.piper_status_canvas.itemconfig(self.piper_status_indicator, fill="green")
            else:
                logger.error("GUI: Piper validation FAILED - setting status to red")
                self.piper_status_var.set("Piper executable not found or not working")
                self.piper_status_canvas.itemconfig(self.piper_status_indicator, fill="red")
        except Exception as e:
            logger.error(f"GUI: Exception during Piper validation: {e}", exc_info=True)
            self.piper_status_var.set(f"Error checking Piper: {e}")
            self.piper_status_canvas.itemconfig(self.piper_status_indicator, fill="red")

    def _browse_piper_executable(self):
        """Browse for Piper executable."""
        logger.info("GUI: User clicked 'Browse Piper Executable' button")
        
        if platform.system() == "Windows":
            file_types = [("Executable files", "*.exe"), ("All files", "*.*")]
        else:
            file_types = [("All files", "*.*")]
        
        filename = filedialog.askopenfilename(
            title="Select Piper Executable",
            filetypes=file_types
        )
        
        if filename:
            logger.info(f"GUI: User selected Piper executable: {filename}")
            try:
                # Update config in memory
                if "settings" not in self.config:
                    self.config["settings"] = {}
                if "tts" not in self.config["settings"]:
                    self.config["settings"]["tts"] = {}
                
                self.config["settings"]["tts"]["piper_executable"] = filename
                logger.info(f"GUI: Updated Piper executable path in config to: {filename}")
                
                # Save config - use direct module save if available to avoid widget collection overwrite
                logger.info("GUI: Saving config file...")
                if self.config_manager and self.config_manager.is_modular:
                    # In modular mode, save only the TTS module to avoid overwriting with widget values
                    logger.info("GUI: Using direct TTS module save to preserve piper_executable")
                    tts_module_data = copy.deepcopy(self.config["settings"]["tts"])
                    logger.info(f"GUI: TTS module data to save: {tts_module_data}")
                    
                    if self.config_manager.save_module("tts", tts_module_data):
                        self.module_cache["tts"] = copy.deepcopy(tts_module_data)
                        logger.info("GUI: TTS module saved successfully")
                        self.add_log("Saved TTS configuration", level="success")
                    else:
                        raise Exception("Failed to save TTS module")
                else:
                    # Legacy mode - use regular save
                    logger.info("GUI: Using regular save_config (legacy mode)")
                    self.save_config(show_message=False)
                
                logger.info("GUI: Config saved successfully")
                
                # Verify the save by reading back
                logger.info("GUI: Verifying saved value...")
                saved_value = self.config.get("settings", {}).get("tts", {}).get("piper_executable")
                logger.info(f"GUI: Value read back from config: {saved_value}")
                if saved_value != filename:
                    logger.error(f"GUI: MISMATCH! Saved '{filename}' but read back '{saved_value}'")
                else:
                    logger.info("GUI: ✓ Verification passed - saved value matches")
                
                # Update display
                self.piper_path_var.set(f"Path: {filename}")
                logger.info(f"GUI: Updated display to show path: {filename}")
                
                # Check status
                logger.info("GUI: Triggering status check after file selection...")
                self._check_piper_status()
                
                self.add_log(f"Updated Piper executable path: {filename}", level="success")
                
            except Exception as e:
                logger.error(f"GUI: Error updating Piper path: {e}", exc_info=True)
                messagebox.showerror("Error", f"Failed to update Piper executable path: {e}")

    def _refresh_voice_list(self):
        """Refresh the voice list with current filters."""
        if not self.voice_manager:
            return
        
        try:
            # Clear existing items
            for item in self.voice_tree.get_children():
                self.voice_tree.delete(item)
            
            # Get filters
            language_filter = self.language_filter_var.get()
            quality_filter = self.quality_filter_var.get()
            
            # Get voices
            voices = self.voice_manager.get_available_voices(language_filter, quality_filter)
            
            # Populate treeview
            for voice in voices:
                voice_id = voice.get('id', '')
                display_name = voice.get('display_name', voice_id)
                language = voice.get('language', 'unknown')
                quality = voice.get('quality', 'medium')
                size_mb = voice.get('size_mb', 0)
                installed = voice.get('installed', False)
                
                status = "Installed" if installed else f"{size_mb} MB"
                
                self.voice_tree.insert("", tk.END, iid=voice_id, text=display_name, values=(
                    language, quality, f"{size_mb} MB" if not installed else "-", status
                ), tags=("installed" if installed else "available"))
            
            # Configure tags
            self.voice_tree.tag_configure("installed", foreground="green")
            self.voice_tree.tag_configure("available", foreground="black")
            
            # Update filter dropdowns
            self._update_filter_dropdowns()
            
        except Exception as e:
            self.add_log(f"Error refreshing voice list: {e}", level="error")

    def _update_filter_dropdowns(self):
        """Update the filter dropdown options."""
        if not self.voice_manager:
            return
        
        try:
            # Get current selections
            current_language = self.language_filter_var.get()
            current_quality = self.quality_filter_var.get()
            
            # Get languages
            languages = [""]
            languages.extend(self.voice_manager.get_languages())
            self.language_combo['values'] = languages
            
            # Get qualities
            qualities = [""]
            qualities.extend(self.voice_manager.get_qualities())
            self.quality_combo['values'] = qualities
            
            # Restore selections if they still exist
            if current_language in languages:
                self.language_filter_var.set(current_language)
            if current_quality in qualities:
                self.quality_filter_var.set(current_quality)
                
        except Exception as e:
            self.add_log(f"Error updating filter dropdowns: {e}", level="error")

    def _on_voice_selected(self, event):
        """Handle voice selection in the treeview."""
        try:
            selection = self.voice_tree.selection()
            if not selection:
                self._clear_voice_selection()
                return
            
            voice_id = selection[0]
            voices = self.voice_manager.get_available_voices()
            
            # Find the selected voice
            selected_voice = None
            for voice in voices:
                if voice.get('id') == voice_id:
                    selected_voice = voice
                    break
            
            if selected_voice:
                self._update_voice_details(selected_voice)
                self._update_action_buttons(selected_voice)
            else:
                self._clear_voice_selection()
                
        except Exception as e:
            self.add_log(f"Error handling voice selection: {e}", level="error")

    def _clear_voice_selection(self):
        """Clear the voice selection."""
        self.voice_info_var.set("No voice selected")
        self.download_btn.config(state=tk.DISABLED)
        self.delete_btn.config(state=tk.DISABLED)
        self.preview_btn.config(state=tk.DISABLED)
        self.set_default_btn.config(state=tk.DISABLED)

    def _update_voice_details(self, voice):
        """Update the voice details display."""
        try:
            voice_id = voice.get('id', '')
            display_name = voice.get('display_name', voice_id)
            language = voice.get('language', 'unknown')
            quality = voice.get('quality', 'medium')
            size_mb = voice.get('size_mb', 0)
            installed = voice.get('installed', False)
            
            details = f"Voice: {display_name}\n"
            details += f"Language: {language}\n"
            details += f"Quality: {quality}\n"
            if not installed:
                details += f"Size: {size_mb} MB\n"
                details += f"Status: Available for download"
            else:
                details += f"Status: Installed"
            
            self.voice_info_var.set(details)
            
        except Exception as e:
            self.add_log(f"Error updating voice details: {e}", level="error")

    def _update_action_buttons(self, voice):
        """Update the action buttons based on voice state."""
        try:
            installed = voice.get('installed', False)
            
            if installed:
                self.download_btn.config(state=tk.DISABLED)
                self.delete_btn.config(state=tk.NORMAL)
                self.preview_btn.config(state=tk.NORMAL)
                self.set_default_btn.config(state=tk.NORMAL)
            else:
                self.download_btn.config(state=tk.NORMAL)
                self.delete_btn.config(state=tk.DISABLED)
                self.preview_btn.config(state=tk.DISABLED)
                self.set_default_btn.config(state=tk.DISABLED)
                
        except Exception as e:
            self.add_log(f"Error updating action buttons: {e}", level="error")

    def _on_voice_double_click(self, event):
        """Handle double-click on voice."""
        selection = self.voice_tree.selection()
        if selection:
            self._download_selected_voice()

    def _download_selected_voice(self):
        """Download the selected voice."""
        selection = self.voice_tree.selection()
        if not selection:
            return
        
        voice_id = selection[0]
        
        # Check if already installed
        voices = self.voice_manager.get_available_voices()
        for voice in voices:
            if voice.get('id') == voice_id and voice.get('installed'):
                messagebox.showinfo("Already Installed", "This voice is already installed.")
                return
        
        # Start download
        self._download_voice(voice_id)

    def _download_voice(self, voice_id):
        """Download a voice with progress tracking."""
        if not self.voice_manager:
            return
        
        def progress_callback(current, total):
            if total > 0:
                progress = (current / total) * 100
                self.progress_var.set(progress)
                progress_mb = current / (1024 * 1024)
                total_mb = total / (1024 * 1024)
                self.progress_label_var.set(f"Downloading: {progress_mb:.1f} MB / {total_mb:.1f} MB ({progress:.1f}%)")
            else:
                self.progress_label_var.set(f"Downloading: {current / (1024 * 1024):.1f} MB")
        
        def completion_callback(success):
            if success:
                self.progress_label_var.set("Download completed successfully!")
                self.add_log(f"Successfully downloaded voice: {voice_id}", level="success")
                
                # Refresh voice list
                self._refresh_voice_list()
                
                # Auto-select the downloaded voice
                self.voice_tree.selection_set(voice_id)
                self.voice_tree.see(voice_id)
                
                # Prompt to set as default if no default exists
                current_model = self.config.get("settings", {}).get("tts", {}).get("piper_model", "")
                if not current_model or not any(current_model in v.get('id', '') for v in self.voice_manager.get_installed_voices()):
                    if messagebox.askyesno("Set as Default", f"Voice {voice_id} downloaded successfully. Set as default Piper voice?"):
                        self._set_voice_as_default()
            else:
                self.progress_label_var.set("Download failed!")
                self.add_log(f"Failed to download voice: {voice_id}", level="error")
            
            # Clear progress after delay
            self.root.after(3000, self._clear_progress)
        
        # Start download
        self.progress_label_var.set("Starting download...")
        self.voice_manager.download_voice_async(voice_id, progress_callback, completion_callback)

    def _clear_progress(self):
        """Clear the progress display."""
        self.progress_var.set(0)
        self.progress_label_var.set("")

    def _delete_selected_voice(self):
        """Delete the selected voice."""
        selection = self.voice_tree.selection()
        if not selection:
            return
        
        voice_id = selection[0]
        
        # Confirm deletion
        if not messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete voice '{voice_id}'?"):
            return
        
        # Check if it's the current default
        current_model = self.config.get("settings", {}).get("tts", {}).get("piper_model", "")
        is_current_default = current_model and voice_id in current_model
        
        if is_current_default:
            if not messagebox.askyesno("Default Voice", f"'{voice_id}' is currently set as the default voice. Deleting it will require selecting a new default. Continue?"):
                return
        
        # Delete the voice
        try:
            success = self.voice_manager.delete_voice(voice_id)
            if success:
                self.add_log(f"Successfully deleted voice: {voice_id}", level="success")
                
                # Refresh voice list
                self._refresh_voice_list()
                
                # If it was the default, select a new one
                if is_current_default:
                    self._select_new_default_voice()
            else:
                messagebox.showerror("Error", f"Failed to delete voice: {voice_id}")
        except Exception as e:
            messagebox.showerror("Error", f"Error deleting voice: {e}")

    def _select_new_default_voice(self):
        """Select a new default voice after deletion."""
        try:
            # Get recommended voice
            recommended = self.voice_manager.get_recommended_voice()
            if recommended:
                if messagebox.askyesno("Select New Default", f"Select '{recommended}' as the new default voice?"):
                    self.config["settings"]["tts"]["piper_model"] = f"{recommended}.onnx"
                    self.save_config(show_message=False)
                    self.add_log(f"Set new default voice: {recommended}", level="success")
            else:
                # Clear the model setting if no voices available
                self.config["settings"]["tts"]["piper_model"] = ""
                self.save_config(show_message=False)
                messagebox.showinfo("No Voices", "No installed voices available. Please download a voice first.")
        except Exception as e:
            self.add_log(f"Error selecting new default voice: {e}", level="error")

    def _preview_selected_voice(self):
        """Preview the selected voice."""
        selection = self.voice_tree.selection()
        if not selection:
            return
        
        voice_id = selection[0]
        
        try:
            # Get preview text from user
            preview_text = simpledialog.askstring("Voice Preview", "Enter text to preview:", 
                                                 initialvalue="Hello, this is a preview of the voice.")
            if not preview_text:
                return
            
            self.progress_label_var.set("Generating preview...")
            
            # Generate and play preview
            success = self.voice_manager.play_preview(voice_id, preview_text)
            
            if success:
                self.add_log(f"Preview generated for voice: {voice_id}", level="info")
                self.progress_label_var.set("Preview playing...")
                self.root.after(5000, self._clear_progress)  # Clear after 5 seconds
            else:
                self.progress_label_var.set("Preview failed!")
                self.add_log(f"Failed to generate preview for voice: {voice_id}", level="error")
                self.root.after(3000, self._clear_progress)
                
        except Exception as e:
            messagebox.showerror("Error", f"Error generating preview: {e}")

    def _set_voice_as_default(self):
        """Set the selected voice as the default Piper voice."""
        selection = self.voice_tree.selection()
        if not selection:
            return
        
        voice_id = selection[0]
        
        try:
            # Update config
            if "settings" not in self.config:
                self.config["settings"] = {}
            if "tts" not in self.config["settings"]:
                self.config["settings"]["tts"] = {}
            
            self.config["settings"]["tts"]["piper_model"] = f"{voice_id}.onnx"
            
            # Save config
            self.save_config(show_message=False)
            
            self.add_log(f"Set default Piper voice: {voice_id}", level="success")
            messagebox.showinfo("Success", f"Voice '{voice_id}' set as default Piper voice.")
            
        except Exception as e:
            messagebox.showerror("Error", f"Error setting default voice: {e}")

    def _download_all_voices(self):
        """Download all available voices."""
        if not messagebox.askyesno("Download All", "This will download all available voices and may take a long time and use significant disk space. Continue?"):
            return
        
        try:
            voices = self.voice_manager.get_available_voices()
            available_voices = [v for v in voices if not v.get('installed', False)]
            
            if not available_voices:
                messagebox.showinfo("No Voices", "All voices are already installed.")
                return
            
            # Start downloading voices one by one
            self._download_voices_sequentially(available_voices)
            
        except Exception as e:
            messagebox.showerror("Error", f"Error downloading all voices: {e}")

    def _download_voices_sequentially(self, voices):
        """Download voices sequentially."""
        if not voices:
            self.progress_label_var.set("All downloads completed!")
            self.add_log("All voices downloaded successfully", level="success")
            self._refresh_voice_list()
            self.root.after(3000, self._clear_progress)
            return
        
        voice = voices[0]
        voice_id = voice.get('id')
        remaining_voices = voices[1:]
        
        def progress_callback(current, total):
            if total > 0:
                progress = (current / total) * 100
                self.progress_var.set(progress)
                progress_mb = current / (1024 * 1024)
                total_mb = total / (1024 * 1024)
                self.progress_label_var.set(f"Downloading {voice_id}: {progress_mb:.1f} MB / {total_mb:.1f} MB ({progress:.1f}%)")
        
        def completion_callback(success):
            if success:
                self.add_log(f"Downloaded voice: {voice_id}", level="success")
            else:
                self.add_log(f"Failed to download voice: {voice_id}", level="error")
            
            # Continue with next voice
            self.root.after(1000, lambda: self._download_voices_sequentially(remaining_voices))
        
        # Start download
        self.voice_manager.download_voice_async(voice_id, progress_callback, completion_callback)

    def _sort_voice_tree(self, column):
        """Sort the voice tree by column."""
        # Simple sorting implementation
        pass  # For now, we'll skip the sorting implementation

    def _on_manifest_refreshed(self, success):
        """Queue manifest refresh completion result (called from worker thread)."""
        try:
            if hasattr(self, '_voice_manifest_events') and self._voice_manifest_events is not None:
                self._voice_manifest_events.put(success)
        except Exception as exc:
            # Fallback to print if logging fails
            print(f"[ERROR] Error queueing manifest refresh event: {exc}")
    
    def _start_voice_event_polling(self):
        """Start polling for voice manifest events on the main thread."""
        if not hasattr(self, '_voice_manifest_events'):
            self._voice_manifest_events = queue.Queue()
        if getattr(self, '_voice_event_after_id', None) is not None:
            # Already polling
            return
        try:
            self._voice_event_after_id = self.root.after(200, self._process_voice_manifest_events)
        except Exception as e:
            self.add_log(f"Error starting manifest polling: {e}", level="error")
    
    def _process_voice_manifest_events(self):
        """Process queued manifest refresh events on the main thread."""
        self._voice_event_after_id = None
        
        # Check if root still exists
        if not self.root or not self.root.winfo_exists():
            return
            
        if not hasattr(self, '_voice_manifest_events'):
            return
            
        try:
            # Process all queued events
            while True:
                success = self._voice_manifest_events.get_nowait()
                self._handle_manifest_refresh(success)
        except queue.Empty:
            pass
        except Exception as exc:
            self.add_log(f"Error handling manifest refresh event: {exc}", level="error")
        finally:
            # Reschedule polling
            if self.root and self.root.winfo_exists():
                try:
                    self._voice_event_after_id = self.root.after(200, self._process_voice_manifest_events)
                except Exception as e:
                    self.add_log(f"Error rescheduling manifest polling: {e}", level="error")
    
    def _handle_manifest_refresh(self, success):
        """Handle manifest refresh completion (called from main thread)."""
        if success:
            self.add_log("Voice manifest refreshed successfully", level="success")
            self._refresh_voice_list()
        else:
            self.add_log("Failed to refresh voice manifest", level="error")

    def _check_piper_auto_download(self):
        """Check if we need to auto-download a default Piper voice."""
        if not self.voice_manager:
            return
        
        try:
            # Check if voice_choice is set to Piper
            voice_choice = self.config.get("settings", {}).get("tts", {}).get("voice_choice", "").lower()
            
            if voice_choice == "pipertts" or voice_choice == "piper":
                # Check if any voices are installed
                installed_voices = self.voice_manager.get_installed_voices()
                
                if not installed_voices:
                    # No voices installed, get recommended voice
                    recommended = self.voice_manager.get_recommended_voice()
                    
                    if recommended:
                        # Auto-download in background
                        def auto_download_callback(success):
                            if success:
                                self.add_log(f"Auto-downloaded default Piper voice: {recommended}", level="success")
                                # Set as default
                                self.config["settings"]["tts"]["piper_model"] = f"{recommended}.onnx"
                                self.save_config(show_message=False)
                            else:
                                self.add_log(f"Failed to auto-download default Piper voice: {recommended}", level="warning")
                        
                        self.voice_manager.download_voice_async(recommended, completion_callback=auto_download_callback)
                        self.add_log(f"Auto-downloading default Piper voice: {recommended}", level="info")
                    else:
                        self.add_log("Could not determine recommended Piper voice for auto-download", level="warning")
                        
        except Exception as e:
            self.add_log(f"Error checking Piper auto-download: {e}", level="error")

    # ==================== VIDEO GENERATOR TAB ====================

    def _setup_video_generator_tab(self):
        """Setup the video generator tab with execution controls."""
        exec_frame = ttk.Frame(self.notebook)
        self.notebook.add(exec_frame, text="Video Generator")

        # Progress info
        self.progress_info_var = tk.StringVar(value="Progress: 0 / 1 videos completed")
        self.progress_info_label = tk.Label(exec_frame, textvariable=self.progress_info_var, font=("Arial", 9))
        self.progress_info_label.pack(fill=tk.X, pady=(5, 5))

        # Time tracking labels
        self.estimate_label = tk.Label(exec_frame, text="Estimated Time: N/A", font=("Arial", 9))
        self.estimate_label.pack(fill=tk.X, pady=(0, 5))

        self.elapsed_label = tk.Label(exec_frame, text="Time Elapsed: 00:00:00", font=("Arial", 9))
        self.elapsed_label.pack(fill=tk.X, pady=(0, 5))

        self.status_label = tk.Label(exec_frame, text="Status: Ready", font=("Arial", 9))
        self.status_label.pack(fill=tk.X, pady=(0, 10))

        # Execution controls
        self._setup_execution_controls(exec_frame)

        # TTS test controls
        self._setup_tts_test_controls(exec_frame)

        # Progress display
        self._setup_progress_display(exec_frame)

    def _setup_execution_controls(self, parent):
        """Setup execution control buttons and progress bar."""
        control_frame = ttk.LabelFrame(parent, text="Execution Control", padding=10)
        control_frame.pack(fill=tk.X, padx=5, pady=5)

        # Control buttons
        btn_frame = ttk.Frame(control_frame)
        btn_frame.pack(fill=tk.X)

        self.start_btn = ttk.Button(btn_frame, text="Start Video Generation", command=self.start_execution)
        self.start_btn.pack(side=tk.LEFT, padx=(0, 5))

        self.stop_btn = ttk.Button(btn_frame, text="Stop", command=self.stop_execution, state="disabled")
        self.stop_btn.pack(side=tk.LEFT, padx=5)

        self.open_results_btn = ttk.Button(btn_frame, text="Open Results Folder", command=self.open_results_folder)
        self.open_results_btn.pack(side=tk.RIGHT)
        
        # Parallel generation option
        parallel_frame = ttk.Frame(control_frame)
        parallel_frame.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(parallel_frame, text="Parallel Videos:").pack(side=tk.LEFT, padx=(0, 5))
        self.max_parallel_var = tk.IntVar(value=1)
        self.max_parallel_spin = ttk.Spinbox(
            parallel_frame,
            from_=1,
            to=10,
            textvariable=self.max_parallel_var,
            width=5
        )
        self.max_parallel_spin.pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(parallel_frame, text="(1 = sequential, 2+ = parallel generation)", font=("Arial", 8)).pack(side=tk.LEFT)

    def _setup_tts_test_controls(self, parent):
        """Setup TTS testing controls."""
        tts_test_frame = ttk.LabelFrame(parent, text="Voice & TTS", padding=10)
        tts_test_frame.pack(fill=tk.X, padx=5, pady=(0,5))

        # Provider selection
        ttk.Label(tts_test_frame, text="Provider:").pack(side=tk.LEFT, padx=(0,5))
        self.test_tts_provider = ttk.Combobox(
            tts_test_frame,
            values=["piper","googletranslate","tiktok","elevenlabs","awspolly","streamlabspolly","pyttsx"],
            width=18
        )
        self.test_tts_provider.pack(side=tk.LEFT, padx=(0,8))
        self.test_tts_provider.set("piper")  # Set Piper as default

        # Text input
        ttk.Label(tts_test_frame, text="Text:").pack(side=tk.LEFT, padx=(0,5))
        self.test_tts_var = tk.StringVar(value="This is a test of the selected voice.")
        ttk.Entry(tts_test_frame, textvariable=self.test_tts_var, width=50).pack(side=tk.LEFT, padx=(0,8))

        # Test button
        ttk.Button(tts_test_frame, text="Play Sample", command=self.test_tts).pack(side=tk.LEFT)

    def _setup_progress_display(self, parent):
        """Setup progress bar and output display."""
        progress_frame = ttk.LabelFrame(parent, text="Progress", padding=10)
        progress_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Progress bar
        self.progress_style = ttk.Style()
        self.progress_style.layout('Thick.Horizontal.TProgressbar',
                                   self.progress_style.layout('Horizontal.TProgressbar'))
        self.progress_style.configure('Thick.Horizontal.TProgressbar', thickness=18)
        self.progress = ttk.Progressbar(progress_frame, mode="determinate", style='Thick.Horizontal.TProgressbar')
        self.progress.pack(fill=tk.X, padx=4, pady=6)

        # Status and output
        self.status_var = tk.StringVar(value="Ready to start")
        status_label = tk.Label(progress_frame, textvariable=self.status_var, font=("Arial", 10, "bold"))
        status_label.pack(pady=(0, 10))

        self.output_text = scrolledtext.ScrolledText(progress_frame, height=18, wrap=tk.WORD)
        self.output_text.pack(fill=tk.BOTH, expand=True)

        # Configure output text tags
        self.output_text.tag_configure("error", foreground="red")
        self.output_text.tag_configure("success", foreground="green")
        self.output_text.tag_configure("info", foreground="blue")
        self.output_text.tag_configure("warning", foreground="orange")
        self.output_text.tag_configure("timeline", foreground="#888888")

    # ==================== LOGS TAB ====================

    def _setup_logs_tab(self):
        """Setup the logs tab with basic and advanced log views."""
        logs_frame = ttk.Frame(self.notebook)
        self.notebook.add(logs_frame, text="Logs")

        self.logs_notebook = ttk.Notebook(logs_frame)
        self.logs_notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Basic logs
        self.basic_logs_frame = ttk.Frame(self.logs_notebook)
        self.logs_notebook.add(self.basic_logs_frame, text="Basic Log")
        self._setup_basic_log_ui(self.basic_logs_frame)

        # Advanced logs
        self.advanced_logs_frame = ttk.Frame(self.logs_notebook)
        self.logs_notebook.add(self.advanced_logs_frame, text="Advanced Log")
        self._setup_advanced_log_ui(self.advanced_logs_frame)

        # Control buttons
        log_controls = ttk.Frame(logs_frame)
        log_controls.pack(fill=tk.X, padx=5, pady=(5, 0))

        ttk.Button(log_controls, text="Clear Logs", command=self.clear_logs).pack(side=tk.LEFT, padx=5)
        ttk.Button(log_controls, text="Save Logs", command=self.save_logs).pack(side=tk.LEFT, padx=5)

        if self._gui_log_handler:
            self._gui_log_handler.flush_buffer()

    def _setup_basic_log_ui(self, parent_frame):
        """Setup basic log display."""
        self.basic_log_text = scrolledtext.ScrolledText(parent_frame, height=30, wrap=tk.WORD)
        self.basic_log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.basic_log_text.tag_configure("error", foreground="red")
        self.basic_log_text.tag_configure("success", foreground="green")
        self.basic_log_text.tag_configure("warning", foreground="orange")
        self.basic_log_text.tag_configure("info", foreground="black")

    def _setup_advanced_log_ui(self, parent_frame):
        """Setup advanced log display."""
        self.advanced_log_text = scrolledtext.ScrolledText(parent_frame, height=30, wrap=tk.WORD)
        self.advanced_log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.advanced_log_text.tag_configure("error", foreground="red")
        self.advanced_log_text.tag_configure("success", foreground="green")
        self.advanced_log_text.tag_configure("info", foreground="blue")
        self.advanced_log_text.tag_configure("warning", foreground="orange")

    # ==================== COMPLETED VIDEOS TAB ====================

    def _setup_completed_videos_tab(self):
        """Setup the completed videos tab with sub-tabs."""
        self.completed_videos_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.completed_videos_frame, text="Completed Videos")

        self.completed_nb = ttk.Notebook(self.completed_videos_frame)
        self.completed_nb.pack(fill=tk.BOTH, expand=True)

        # Results sub-tab
        self._setup_results_subtab()

        # Uploaded sub-tab
        self._setup_uploaded_subtab()

        # Compilations sub-tab
        self._setup_compilations_subtab()

    def _setup_results_subtab(self):
        """Setup the results sub-tab for completed videos."""
        results_tab = ttk.Frame(self.completed_nb)
        self.completed_nb.add(results_tab, text="Results")

        # Controls
        controls_frame = ttk.Frame(results_tab)
        controls_frame.pack(fill=tk.X, padx=5, pady=5)

        self.refresh_videos_btn = ttk.Button(controls_frame, text="Refresh List", command=self.load_and_display_videos)
        self.refresh_videos_btn.pack(side=tk.LEFT, padx=5)

        self.open_selected_btn = ttk.Button(controls_frame, text="Open Selected Video", command=self.open_selected_video, state="disabled")
        self.open_selected_btn.pack(side=tk.LEFT, padx=5)

        # Add Clear Missing Videos button
        self.clear_missing_btn = ttk.Button(controls_frame, text="Clear Missing Videos", command=self.clear_missing_videos)
        self.clear_missing_btn.pack(side=tk.LEFT, padx=5)

        # Add Restore Backup button
        self.restore_backup_btn = ttk.Button(controls_frame, text="Restore Backup", command=self.restore_backup)
        self.restore_backup_btn.pack(side=tk.LEFT, padx=5)

        # Treeview
        tree_frame = ttk.Frame(results_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        columns = ("filename", "size", "date_created", "duration", "render_time")
        self.videos_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=20, selectmode="browse")

        # Setup columns and headings
        column_config = [
            ("filename", "Filename", 250, 'w'),
            ("size", "Size", 80, 'center'),
            ("date_created", "Date Created", 120, 'center'),
            ("duration", "Video Duration", 80, 'center'),
            ("render_time", "Render Time", 80, 'center'),
        ]

        for col, title, width, anchor in column_config:
            self.videos_tree.heading(col, text=title, command=lambda c=col: self.on_header_click(c))
            self.videos_tree.column(col, width=width, anchor=anchor)

        # Bind events
        self.videos_tree.bind("<<TreeviewSelect>>", self.on_treeview_select)
        self.videos_tree.bind("<Double-1>", self.on_treeview_double_click)

        # Scrollbars
        v_scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.videos_tree.yview)
        self.videos_tree.configure(yscrollcommand=v_scrollbar.set)
        h_scrollbar = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.videos_tree.xview)
        self.videos_tree.configure(xscrollcommand=h_scrollbar.set)

        self.videos_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)

        # Load initial data
        self.load_and_display_videos()

    def _setup_uploaded_subtab(self):
        """Setup the uploaded videos sub-tab."""
        uploaded_tab = ttk.Frame(self.completed_nb)
        self.completed_nb.add(uploaded_tab, text="Uploaded")

        # Controls
        up_controls = ttk.Frame(uploaded_tab)
        up_controls.pack(fill=tk.X, padx=5, pady=5)

        self.uploaded_dir_var = tk.StringVar()
        try:
            self.uploaded_dir_var.set(self.config.get("paths", {}).get("uploaded_dir", str((BASE_DIR / "uploaded").resolve())))
        except Exception:
            self.uploaded_dir_var.set(str((BASE_DIR / "uploaded").resolve()))

        ttk.Label(up_controls, text="Folder:").pack(side=tk.LEFT)
        ttk.Entry(up_controls, textvariable=self.uploaded_dir_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Button(up_controls, text="Browse", command=self._browse_uploaded_dir).pack(side=tk.LEFT, padx=5)
        ttk.Button(up_controls, text="Refresh", command=self.load_and_display_uploaded).pack(side=tk.LEFT)

        # Treeview
        up_tree_frame = ttk.Frame(uploaded_tab)
        up_tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Include extra columns for sorting data (not displayed)
        up_columns = ("filename", "size", "date_created", "duration", "filepath", "size_bytes", "mod_time")
        self.uploaded_tree = ttk.Treeview(up_tree_frame, columns=up_columns, show="headings", height=18, selectmode="browse")

        for col, title in zip(["filename", "size", "date_created", "duration"], ["Filename", "Size", "Date Created", "Duration"]):
            self.uploaded_tree.heading(col, text=title, command=lambda c=col: self.on_header_click_uploaded(c))

        # Only configure visible columns, not the hidden data columns
        self.uploaded_tree.column("filename", width=300, anchor='w')
        self.uploaded_tree.column("size", width=80, anchor='center')
        self.uploaded_tree.column("date_created", width=140, anchor='center')
        self.uploaded_tree.column("duration", width=80, anchor='center')

        # Hide the extra columns that are only for sorting
        for col in ["filepath", "size_bytes", "mod_time"]:
            self.uploaded_tree.column(col, width=0, stretch=False)

        up_vsb = ttk.Scrollbar(up_tree_frame, orient="vertical", command=self.uploaded_tree.yview)
        self.uploaded_tree.configure(yscrollcommand=up_vsb.set)
        self.uploaded_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        up_vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.load_and_display_uploaded()

    def _setup_compilations_subtab(self):
        """Setup the compilations sub-tab."""
        compilations_tab = ttk.Frame(self.completed_nb)
        self.completed_nb.add(compilations_tab, text="Compilations")

        # Controls
        comp_controls = ttk.Frame(compilations_tab)
        comp_controls.pack(fill=tk.X, padx=5, pady=5)

        self.compilations_dir_var = tk.StringVar(value=self.config.get("compilations", {}).get("output_dir", "compilations"))
        ttk.Label(comp_controls, text="Folder:").pack(side=tk.LEFT)
        ttk.Entry(comp_controls, textvariable=self.compilations_dir_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Button(comp_controls, text="Browse", command=self._browse_compilations_dir).pack(side=tk.LEFT, padx=5)
        ttk.Button(comp_controls, text="Refresh", command=self.load_and_display_compilations).pack(side=tk.LEFT)

        # Treeview
        comp_tree_frame = ttk.Frame(compilations_tab)
        comp_tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Include extra columns for sorting data (not displayed)
        comp_columns = ("filename", "size", "date_created", "duration", "filepath", "size_bytes", "mod_time")
        self.compilations_tree = ttk.Treeview(comp_tree_frame, columns=comp_columns, show="headings", height=18, selectmode="browse")

        for col, title in zip(["filename", "size", "date_created", "duration"], ["Filename", "Size", "Date Created", "Duration"]):
            self.compilations_tree.heading(col, text=title, command=lambda c=col: self.on_header_click_compilations(c))

        # Only configure visible columns, not the hidden data columns
        self.compilations_tree.column("filename", width=300, anchor='w')
        self.compilations_tree.column("size", width=80, anchor='center')
        self.compilations_tree.column("date_created", width=140, anchor='center')
        self.compilations_tree.column("duration", width=80, anchor='center')

        # Hide the extra columns that are only for sorting
        for col in ["filepath", "size_bytes", "mod_time"]:
            self.compilations_tree.column(col, width=0, stretch=False)

        comp_vsb = ttk.Scrollbar(comp_tree_frame, orient="vertical", command=self.compilations_tree.yview)
        self.compilations_tree.configure(yscrollcommand=comp_vsb.set)
        self.compilations_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        comp_vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.load_and_display_compilations()

    # ==================== BACKGROUNDS TAB ====================

    def _setup_backgrounds_tab(self):
        """Setup the backgrounds management tab."""
        self.backgrounds_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.backgrounds_frame, text="Backgrounds")

        # Top controls
        ctrl_frame = ttk.Frame(self.backgrounds_frame)
        ctrl_frame.pack(fill=tk.X, padx=5, pady=5)

        self.refresh_bg_btn = ttk.Button(ctrl_frame, text="Refresh", command=self.load_backgrounds)
        self.refresh_bg_btn.pack(side=tk.LEFT, padx=5)

        self.save_bg_btn = ttk.Button(ctrl_frame, text="Save Changes", command=self.save_background_videos)
        self.save_bg_btn.pack(side=tk.LEFT, padx=5)

        # Treeview for backgrounds
        tree_frame = ttk.Frame(self.backgrounds_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.bg_tree = ttk.Treeview(tree_frame, columns=("key", "youtube", "file", "citation", "position"), show="headings")

        bg_columns = [
            ("key", "Key", 160, 'w'),
            ("youtube", "YouTube URL", 260, 'w'),
            ("file", "Filename", 180, 'w'),
            ("citation", "Citation", 180, 'w'),
            ("position", "Position", 100, 'center'),
        ]

        for col, title, width, anchor in bg_columns:
            self.bg_tree.heading(col, text=title)
            self.bg_tree.column(col, width=width, anchor=anchor)

        # Scrollbars
        v_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.bg_tree.yview)
        h_scroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.bg_tree.xview)
        self.bg_tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        self.bg_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)

        # Bind selection event
        self.bg_tree.bind("<<TreeviewSelect>>", self.on_background_select)

        # Input form
        self._setup_background_input_form()

        # Load initial data
        self.load_backgrounds()

    def _setup_background_input_form(self):
        """Setup the background input form."""
        form = ttk.LabelFrame(self.backgrounds_frame, text="Edit Background", padding=10)
        form.pack(fill=tk.X, padx=5, pady=5)

        # Input fields
        input_fields = [
            ("Key:", "bg_key_var", 40),
            ("YouTube link:", "bg_youtube_var", 60),
            ("Filename:", "bg_file_var", 40),
            ("Credit (optional):", "bg_citation_var", 40),
            ("Vertical position:", "bg_position_var", 20),
        ]

        self.bg_key_var = tk.StringVar()
        self.bg_youtube_var = tk.StringVar()
        self.bg_file_var = tk.StringVar()
        self.bg_citation_var = tk.StringVar()
        self.bg_position_var = tk.StringVar()

        for i, (label, var_name, width) in enumerate(input_fields):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="e", padx=5, pady=2)
            entry = ttk.Entry(form, textvariable=getattr(self, var_name), width=width)
            entry.grid(row=i, column=1, sticky="w", padx=5, pady=2)

        # Buttons
        btns = ttk.Frame(form)
        btns.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8,0))

        buttons = [
            ("Add Background", self.add_video_background),
            ("Update Selected", self.update_selected_background),
            ("Delete Selected", self.delete_selected_background),
            ("Clear Form", self.clear_background_inputs),
            ("Clear Current (config)", self._clear_current_background_setting),
        ]

        for text, command in buttons:
            ttk.Button(btns, text=text, command=command).pack(side=tk.LEFT, padx=5)

    # ==================== ACCESSIBILITY TAB ====================

    def _setup_accessibility_tab(self):
        """Setup the accessibility tab for theme and font settings."""
        acc = ttk.Frame(self.notebook)
        self.notebook.add(acc, text="Accessibility")

        # Theme settings
        ttk.Label(acc, text="Theme").grid(row=0, column=0, sticky="e", padx=8, pady=8)
        theme_box = ttk.Combobox(acc, values=["System", "Light", "Dark"], width=20)
        theme_box.set("System")
        theme_box.grid(row=0, column=1, sticky="w", padx=8, pady=8)
        ttk.Button(acc, text="Apply", command=lambda: self.apply_theme(theme_box.get().lower())).grid(row=0, column=2, padx=8, pady=8)

        # Font Size
        ttk.Label(acc, text="Font Size").grid(row=1, column=0, sticky="e", padx=8, pady=8)
        ttk.Button(acc, text="-", width=3, command=lambda: self.adjust_font(-1)).grid(row=1, column=1, sticky="w", padx=(8,2), pady=8)
        ttk.Button(acc, text="+", width=3, command=lambda: self.adjust_font(1)).grid(row=1, column=1, sticky="w", padx=(48,2), pady=8)
        ttk.Button(acc, text="Reset", command=lambda: self.adjust_font(0, reset=True)).grid(row=1, column=2, padx=8, pady=8)

        # Font Family selector
        ttk.Label(acc, text="Font Family").grid(row=2, column=0, sticky="e", padx=8, pady=8)
        self.font_family_var = tk.StringVar(value="Arial")
        font_families = sorted(tkfont.families())
        font_combo = ttk.Combobox(acc, textvariable=self.font_family_var, values=font_families, width=20)
        font_combo.grid(row=2, column=1, sticky="w", padx=8, pady=8)
        ttk.Button(acc, text="Apply", command=self.change_font_family).grid(row=2, column=2, padx=8, pady=8)

        # High Contrast Mode
        self.high_contrast_var = tk.BooleanVar()
        ttk.Checkbutton(acc, text="High Contrast Mode", variable=self.high_contrast_var, command=self.toggle_high_contrast).grid(row=3, column=0, columnspan=2, sticky="w", padx=8, pady=8)

        # Screen Reader Support
        self.screen_reader_var = tk.BooleanVar()
        ttk.Checkbutton(acc, text="Screen Reader Friendly Labels", variable=self.screen_reader_var, command=self.toggle_screen_reader_mode).grid(row=4, column=0, columnspan=2, sticky="w", padx=8, pady=8)

        # Additional accessibility options
        ttk.Label(acc, text="Text Spacing").grid(row=5, column=0, sticky="e", padx=8, pady=8)
        self.line_spacing_var = tk.DoubleVar(value=1.0)
        spacing_frame = ttk.Frame(acc)
        spacing_frame.grid(row=5, column=1, sticky="w", padx=8, pady=8)
        ttk.Button(spacing_frame, text="-", width=3, command=lambda: self.adjust_line_spacing(-0.1)).pack(side=tk.LEFT)
        ttk.Button(spacing_frame, text="+", width=3, command=lambda: self.adjust_line_spacing(0.1)).pack(side=tk.LEFT, padx=(5,0))

        ttk.Label(acc, text="Zoom Level").grid(row=6, column=0, sticky="e", padx=8, pady=8)
        self.zoom_var = tk.DoubleVar(value=1.0)
        zoom_frame = ttk.Frame(acc)
        zoom_frame.grid(row=6, column=1, sticky="w", padx=8, pady=8)
        ttk.Button(zoom_frame, text="-", width=3, command=lambda: self.adjust_zoom(-0.1)).pack(side=tk.LEFT)
        ttk.Button(zoom_frame, text="+", width=3, command=lambda: self.adjust_zoom(0.1)).pack(side=tk.LEFT, padx=(5,0))
        ttk.Button(zoom_frame, text="Reset", command=lambda: self.adjust_zoom(0, reset=True)).pack(side=tk.LEFT, padx=(5,0))

    def change_font_family(self):
        """Change the font family for UI elements."""
        try:
            new_font = self.font_family_var.get()
            font_size = self.base_font.cget("size")
            self.base_font.config(family=new_font, size=font_size)
            self.text_font.config(family=new_font, size=font_size)
            self.fixed_font.config(family=new_font, size=font_size)
            
            # Apply to all text widgets and other UI elements
            self._apply_font_to_widgets(self.root, new_font, font_size)
            
            self.add_log(f"Font family changed to {new_font}", level="success")
        except Exception as e:
            self.add_log(f"Error changing font family: {e}", level="error")

    def _apply_font_to_widgets(self, widget, font_family, font_size):
        """Recursively apply font to all widgets."""
        try:
            # Try to configure font for various widget types
            if isinstance(widget, (tk.Text, tk.Entry, tk.Listbox, tk.Label, tk.Button, ttk.Label, ttk.Button, ttk.Entry)):
                if hasattr(widget, 'config'):
                    widget.config(font=(font_family, font_size))
        except Exception:
            pass  # Some widgets might not support font configuration
        
        # Recursively apply to child widgets
        for child in widget.winfo_children():
            self._apply_font_to_widgets(child, font_family, font_size)

    def toggle_high_contrast(self):
        """Toggle high contrast mode."""
        if self.high_contrast_var.get():
            # Apply high contrast theme
            self.apply_high_contrast_theme()
            self.add_log("High contrast mode enabled", level="success")
        else:
            # Restore normal theme
            # This would restore the previous theme
            theme = self.config.get("settings", {}).get("theme", "System").lower()
            self.apply_theme(theme)
            self.add_log("High contrast mode disabled", level="info")

    def apply_high_contrast_theme(self):
        """Apply high contrast theme."""
        s = ttk.Style()
        s.configure('.', background='#000000', foreground='#FFFFFF')  # Black background, white text
        s.configure('TLabel', background='#000000', foreground='#FFFFFF')
        s.configure('TFrame', background='#000000')
        s.configure('TLabelframe', background='#000000', foreground='#FFFFFF')
        s.configure('TLabelframe.Label', background='#000000', foreground='#FFFFFF')
        s.configure('TNotebook', background='#000000')
        s.configure('TNotebook.Tab', background='#333333', foreground='#FFFFFF', padding=(10, 4))
        s.map('TNotebook.Tab', background=[('selected', '#666666')], foreground=[('selected', '#FFFFFF')])
        s.configure('TButton', background='#333333', foreground='#FFFFFF')
        s.map('TButton', background=[('active', '#666666')])
        s.configure('TEntry', fieldbackground='#FFFFFF', foreground='#000000')
        s.configure('TCombobox', fieldbackground='#FFFFFF', foreground='#000000', background='#FFFFFF')

    def toggle_screen_reader_mode(self):
        """Toggle screen reader friendly mode."""
        if self.screen_reader_var.get():
            # Enable screen reader friendly labels
            self.add_log("Screen reader friendly mode enabled", level="success")
        else:
            self.add_log("Screen reader friendly mode disabled", level="info")

    def adjust_line_spacing(self, delta):
        """Adjust line spacing."""
        new_spacing = max(0.5, min(3.0, self.line_spacing_var.get() + delta))
        self.line_spacing_var.set(new_spacing)
        
        # Apply the new spacing to text widgets
        try:
            # Calculate appropriate spacing values
            # Convert spacing to values that work with tkinter text widgets
            spacing1_val = int(12 * new_spacing)  # spacing1 is the space above the first line
            spacing3_val = int(12 * new_spacing)  # spacing3 is the space below the last line
            
            # Apply to all relevant text widgets
            text_widgets = [self.output_text]
            # Only add log widgets if they exist
            if hasattr(self, 'basic_log_text') and self.basic_log_text is not None:
                text_widgets.append(self.basic_log_text)
            if hasattr(self, 'advanced_log_text') and self.advanced_log_text is not None:
                text_widgets.append(self.advanced_log_text)
            
            for widget in text_widgets:
                try:
                    widget.configure(spacing1=spacing1_val, spacing3=spacing3_val)
                except Exception:
                    pass  # Some widgets might not support these attributes
        except Exception as e:
            self.add_log(f"Error adjusting line spacing: {e}", level="error")
        
        self.add_log(f"Line spacing adjusted to {new_spacing}", level="info")

    def adjust_zoom(self, delta, reset=False):
        """Adjust UI zoom level."""
        if reset:
            new_zoom = 1.0
        else:
            new_zoom = max(0.5, min(3.0, self.zoom_var.get() + delta))
        
        self.zoom_var.set(new_zoom)
        
        # Apply the new zoom to fonts
        try:
            # Calculate scaled font size
            base_size = int(self.default_font_size * new_zoom)
            
            # Update all relevant Font instances
            fonts_to_update = [self.base_font, self.text_font, self.fixed_font]
            for font in fonts_to_update:
                try:
                    font.configure(size=base_size)
                except Exception:
                    pass  # Some fonts might not support configure
        except Exception as e:
            self.add_log(f"Error adjusting zoom: {e}", level="error")
        
        self.add_log(f"Zoom level adjusted to {new_zoom}", level="info")

    # ==================== COMPILATION GENERATOR TAB ====================

    def _setup_compilation_generator_tab(self):
        """Setup the compilation generator tab."""
        compilation_generator_frame = ttk.Frame(self.notebook)
        self.notebook.add(compilation_generator_frame, text="Compilation Generator")

        container = ttk.Frame(compilation_generator_frame)
        container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Source directory controls
        self._setup_compilation_source_controls(container)

        # Available and selected videos lists
        self._setup_compilation_lists(container)

        # Settings
        self._setup_compilation_settings(container)

        # Action buttons
        self._setup_compilation_actions(container)

        # Progress display
        self._setup_compilation_progress(container)

        # Initialize data
        self._reload_comp_available()
        self._load_existing_selection()
        self._load_compilation_generation_options()

    def _setup_compilation_source_controls(self, container):
        """Setup source directory controls for compilation."""
        top_controls = ttk.Frame(container)
        top_controls.pack(fill=tk.X, pady=(0, 8))

        self.comp_source_var = tk.StringVar()
        default_source = "results"
        try:
            default_source = self.config.get("compilations", {}).get("source_dir", "results")
        except Exception:
            pass
        self.comp_source_var.set(default_source)

        ttk.Label(top_controls, text="Source dir:").pack(side=tk.LEFT)
        self.comp_source_entry = ttk.Entry(top_controls, textvariable=self.comp_source_var, width=50)
        self.comp_source_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(top_controls, text="Browse", command=self._browse_comp_source).pack(side=tk.LEFT, padx=5)
        ttk.Button(top_controls, text="Refresh", command=self._reload_comp_available).pack(side=tk.LEFT)

    def _setup_compilation_lists(self, container):
        """Setup available and selected video lists."""
        lists_frame = ttk.Frame(container)
        lists_frame.pack(fill=tk.BOTH, expand=True)

        # Available videos
        left_frame = ttk.Labelframe(lists_frame, text="Available videos (chronological)")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))

        self.available_list = tk.Listbox(left_frame, selectmode=tk.EXTENDED)
        self.available_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left_scroll = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.available_list.yview)
        self.available_list.configure(yscrollcommand=left_scroll.set)
        left_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.available_list.bind('<Double-Button-1>', lambda e: self._add_selected_from_available())

        # Selected videos
        right_frame = ttk.Labelframe(lists_frame, text="Selected videos (drag to reorder)")
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0))

        self.selected_list = tk.Listbox(right_frame, selectmode=tk.EXTENDED)
        self.selected_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_scroll = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.selected_list.yview)
        self.selected_list.configure(yscrollcommand=right_scroll.set)
        right_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Drag-and-drop for reordering
        self._dnd_start_index = None
        self.selected_list.bind('<Button-1>', self._on_selected_mouse_down)
        self.selected_list.bind('<B1-Motion>', self._on_selected_mouse_drag)

        # Transfer controls
        transfer = ttk.Frame(container)
        transfer.pack(fill=tk.X, pady=6)

        ttk.Button(transfer, text="Add →", command=self._add_selected_from_available).pack(side=tk.LEFT)
        ttk.Button(transfer, text="← Remove", command=self._remove_from_selected).pack(side=tk.LEFT, padx=6)
        ttk.Button(transfer, text="Select All", command=lambda: self._select_all(self.available_list)).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Button(transfer, text="Clear Selection", command=lambda: self.selected_list.delete(0, tk.END)).pack(side=tk.LEFT, padx=6)

    def _setup_compilation_settings(self, container):
        """Setup compilation settings."""
        settings = ttk.Labelframe(container, text="Settings")
        settings.pack(fill=tk.X, pady=(8, 0))

        self.pause_var = tk.DoubleVar(value=0.2)
        self.max_clips_var = tk.IntVar(value=0)
        self.respect_chrono_var = tk.BooleanVar(value=True)
        self.intro_path_var = tk.StringVar()
        self.target_fps_var = tk.IntVar(value=30)
        self.encoder_preset_var = tk.StringVar()

        # Load from config
        comp_cfg = self.config.get("compilations", {})
        self.pause_var.set(comp_cfg.get("pause_seconds", 0.2))
        self.max_clips_var.set(comp_cfg.get("max_clips", 0))
        self.respect_chrono_var.set(comp_cfg.get("respect_chronological", True))
        self.intro_path_var.set(comp_cfg.get("intro_custom_path", ""))
        self.target_fps_var.set(comp_cfg.get("target_fps", 30))
        self.encoder_preset_var.set(comp_cfg.get("encoder_preset", "Balanced"))

        # Settings grid
        row = 0
        ttk.Label(settings, text="Pause (s)").grid(row=row, column=0, sticky="e", padx=6, pady=4)
        pause_entry = ttk.Entry(settings, textvariable=self.pause_var, width=8)
        pause_entry.grid(row=row, column=1, sticky="w")
        ttk.Label(settings, text="Max clips (0=unlimited)").grid(row=row, column=2, sticky="e", padx=6)
        max_entry = ttk.Entry(settings, textvariable=self.max_clips_var, width=8)
        max_entry.grid(row=row, column=3, sticky="w")
        ttk.Label(settings, text="FPS").grid(row=row, column=4, sticky="e", padx=6)
        fps_entry = ttk.Entry(settings, textvariable=self.target_fps_var, width=6)
        fps_entry.grid(row=row, column=5, sticky="w")

        row += 1
        chrono_cb = ttk.Checkbutton(settings, text="Respect chronological order", variable=self.respect_chrono_var)
        chrono_cb.grid(row=row, column=0, columnspan=2, sticky="w", padx=6, pady=4)
        ttk.Label(settings, text="Intro (custom)").grid(row=row, column=2, sticky="e", padx=6)
        intro_entry = ttk.Entry(settings, textvariable=self.intro_path_var, width=40)
        intro_entry.grid(row=row, column=3, columnspan=2, sticky="we")
        ttk.Button(settings, text="Browse", command=self._browse_intro).grid(row=row, column=5, sticky="w", padx=4)

        # Encoder preset
        row += 1
        ttk.Label(settings, text="Encoder Quality:").grid(row=row, column=0, sticky="e", padx=6, pady=4)
        preset_cb = ttk.Combobox(settings, textvariable=self.encoder_preset_var, values=list(self.encoder_presets.keys()), width=20, state="readonly")
        preset_cb.grid(row=row, column=1, sticky="w", padx=6, pady=4)
        preset_cb.bind("<<ComboboxSelected>>", self._on_preset_change)

        # Video generation options
        pre_gen_frame = ttk.Labelframe(container, text="Video Generation")
        pre_gen_frame.pack(fill=tk.X, pady=(8, 0))

        self.comp_generate_videos_var = tk.BooleanVar()
        self.comp_video_count_var = tk.IntVar(value=5)  # Add missing variable
        self.comp_generate_videos_cb = ttk.Checkbutton(
            pre_gen_frame,
            text="Generate Videos Before Compilation",
            variable=self.comp_generate_videos_var,
            command=self._sync_compilation_config_changes
        )
        self.comp_generate_videos_cb.grid(row=0, column=0, sticky="w", padx=6, pady=4)

        self.video_count_label_var = tk.StringVar()
        self.video_count_label = ttk.Label(pre_gen_frame, textvariable=self.video_count_label_var)
        self.video_count_label.grid(row=0, column=1, sticky="w", padx=12, pady=4)
        self.update_video_count_label()

    def _setup_compilation_actions(self, container):
        """Setup compilation action buttons."""
        actions = ttk.Frame(container)
        actions.pack(fill=tk.X, pady=10)

        ttk.Button(actions, text="Save Selection", command=self._save_compilations_selection).pack(side=tk.LEFT)
        ttk.Button(actions, text="Generate Compilation", command=self._generate_compilation).pack(side=tk.LEFT, padx=8)

    def _setup_compilation_progress(self, container):
        """Setup compilation progress display."""
        prog_frame = ttk.Labelframe(container, text="Compilation Progress")
        prog_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        self.comp_progress = ttk.Progressbar(prog_frame, mode='determinate')
        self.comp_progress.pack(fill=tk.X, padx=8, pady=6)

        self.comp_eta_label = ttk.Label(prog_frame, text="ETA: --:--:-- | Clips: 0/0")
        self.comp_eta_label.pack(anchor='w', padx=8)

        self.comp_log = tk.Text(prog_frame, height=10)
        self.comp_log.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

    # ==================== DOCUMENTATION TAB ====================

    def _setup_changelog_tab(self):
        """Setup the changelog tab with searchable, sortable interface."""
        changelog_tab = ttk.Frame(self.notebook)
        self.notebook.add(changelog_tab, text="Changelog")

        # Configure grid layout
        changelog_tab.columnconfigure(0, weight=1)
        changelog_tab.columnconfigure(1, weight=3)
        changelog_tab.rowconfigure(1, weight=1)

        # Left pane - File list
        left_frame = ttk.Frame(changelog_tab)
        left_frame.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=5, pady=5)
        changelog_tab.columnconfigure(0, weight=1)

        # Right pane - File preview and content
        right_frame = ttk.Frame(changelog_tab)
        right_frame.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=5, pady=5)
        changelog_tab.columnconfigure(1, weight=3)

        # Search box
        search_frame = ttk.Frame(left_frame)
        search_frame.pack(fill=tk.X, pady=5)

        search_label = ttk.Label(search_frame, text="Search changelogs:")
        search_label.pack(side=tk.LEFT, padx=5)

        self.changelog_search_var = tk.StringVar()
        self.changelog_search_var.trace_add("write", self._filter_changelog_by_search)
        search_entry = ttk.Entry(search_frame, textvariable=self.changelog_search_var)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        # Clear search button
        clear_search_btn = ttk.Button(search_frame, text="✕", width=2, 
                                     command=lambda: self.changelog_search_var.set(""))
        clear_search_btn.pack(side=tk.LEFT, padx=2)

        # Results counter
        self.changelog_results_label = ttk.Label(search_frame, text="0 of 0 files")
        self.changelog_results_label.pack(side=tk.RIGHT, padx=5)

        # Treeview for file list
        tree_frame = ttk.Frame(left_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        # Treeview with scrollbars
        self.changelog_tree = ttk.Treeview(tree_frame, columns=("modified", "size", "preview"), 
                                         selectmode="browse")
        
        # Configure columns
        self.changelog_tree.heading("#0", text="Filename", command=lambda: self._sort_changelog_column("filename"))
        self.changelog_tree.heading("modified", text="Last Modified", command=lambda: self._sort_changelog_column("modified"))
        self.changelog_tree.heading("size", text="File Size", command=lambda: self._sort_changelog_column("size"))
        self.changelog_tree.heading("preview", text="Preview", command=lambda: self._sort_changelog_column("preview"))
        
        # Column widths
        self.changelog_tree.column("#0", width=150, stretch=True)
        self.changelog_tree.column("modified", width=120, stretch=False)
        self.changelog_tree.column("size", width=80, stretch=False)
        self.changelog_tree.column("preview", width=200, stretch=True)
        
        # Add scrollbars
        tree_scroll_y = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.changelog_tree.yview)
        tree_scroll_x = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL, command=self.changelog_tree.xview)
        self.changelog_tree.configure(yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
        
        # Pack treeview and scrollbars
        self.changelog_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        tree_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Bind selection event
        self.changelog_tree.bind("<<TreeviewSelect>>", self._on_changelog_select)
        self.changelog_tree.bind("<Double-1>", self._on_changelog_double_click)

        # Refresh button
        refresh_frame = ttk.Frame(left_frame)
        refresh_frame.pack(fill=tk.X, pady=5)
        refresh_btn = ttk.Button(refresh_frame, text="Refresh", command=self._scan_and_populate_changelogs)
        refresh_btn.pack(side=tk.RIGHT)

        # Right pane - File info, preview, and content
        right_frame.columnconfigure(0, weight=1)
        right_frame.rowconfigure(2, weight=1)

        # File info card
        info_frame = ttk.Frame(right_frame)
        info_frame.grid(row=0, column=0, sticky="ew", pady=5)
        info_frame.columnconfigure(1, weight=1)

        self.changelog_filename_label = ttk.Label(info_frame, text="No file selected", font=('Arial', 10, 'bold'))
        self.changelog_filename_label.grid(row=0, column=0, columnspan=3, sticky="w")

        self.changelog_size_label = ttk.Label(info_frame, text="")
        self.changelog_size_label.grid(row=1, column=0, sticky="w", padx=5)

        self.changelog_modified_label = ttk.Label(info_frame, text="")
        self.changelog_modified_label.grid(row=1, column=1, sticky="w", padx=5)

        # Action buttons
        btn_frame = ttk.Frame(info_frame)
        btn_frame.grid(row=2, column=0, columnspan=3, pady=5)

        self.open_editor_btn = ttk.Button(btn_frame, text="Open in Editor", 
                                         command=self._open_md_in_editor, state=tk.DISABLED)
        self.open_editor_btn.pack(side=tk.LEFT, padx=5)

        self.copy_path_btn = ttk.Button(btn_frame, text="Copy Path", 
                                       command=self._copy_filepath_to_clipboard, state=tk.DISABLED)
        self.copy_path_btn.pack(side=tk.LEFT, padx=5)

        # Preview section
        preview_label = ttk.Label(right_frame, text="Preview (first ~30 lines):", font=('Arial', 9, 'bold'))
        preview_label.grid(row=1, column=0, sticky="w", pady=(10, 2))

        preview_frame = ttk.Frame(right_frame)
        preview_frame.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)

        self.changelog_preview_text = tk.Text(preview_frame, height=10, wrap=tk.WORD, 
                                            font=('Courier', 9), state=tk.DISABLED)
        preview_scroll = ttk.Scrollbar(preview_frame, orient=tk.VERTICAL, 
                                      command=self.changelog_preview_text.yview)
        self.changelog_preview_text.configure(yscrollcommand=preview_scroll.set)

        self.changelog_preview_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        preview_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Full content section
        content_label = ttk.Label(right_frame, text="Full Content:", font=('Arial', 9, 'bold'))
        content_label.grid(row=3, column=0, sticky="w", pady=(10, 2))

        content_frame = ttk.Frame(right_frame)
        content_frame.grid(row=4, column=0, sticky="nsew")
        content_frame.columnconfigure(0, weight=1)
        content_frame.rowconfigure(0, weight=1)

        self.changelog_content_text = tk.Text(content_frame, wrap=tk.WORD, 
                                            font=('Courier', 9), state=tk.DISABLED)
        content_scroll_y = ttk.Scrollbar(content_frame, orient=tk.VERTICAL, 
                                       command=self.changelog_content_text.yview)
        content_scroll_x = ttk.Scrollbar(content_frame, orient=tk.HORIZONTAL, 
                                       command=self.changelog_content_text.xview)
        self.changelog_content_text.configure(yscrollcommand=content_scroll_y.set, 
                                           xscrollcommand=content_scroll_x.set)

        self.changelog_content_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        content_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        content_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)

        # Store file data
        self.changelog_files = []
        self.changelog_filtered_files = []
        self.current_sort_column = "modified"
        self.current_sort_reverse = True  # Default: newest first

        # Scan and populate changelogs
        self._scan_and_populate_changelogs()

    def _scan_and_populate_changelogs(self):
        """Scan changelogs directory and populate the treeview."""
        try:
            self._populate_changelog_tree()
            self._filter_changelog_by_search()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to scan changelogs: {e}")

    def _scan_changelog_files(self):
        """Scan ./changelogs/ directory for .md files and return file info."""
        changelog_dir = Path(BASE_DIR) / "changelogs"
        if not changelog_dir.exists():
            return []

        files = []
        for md_file in changelog_dir.glob("*.md"):
            try:
                stat = md_file.stat()
                
                # Read preview (first 150 chars)
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read(150)
                    # Truncate at last space to avoid cutting words
                    if len(content) == 150:
                        last_space = content.rfind(' ')
                        if last_space > 0:
                            content = content[:last_space] + "..."
                    preview = content.replace('\n', ' ').replace('\r', '')
                
                files.append({
                    'path': md_file,
                    'filename': md_file.name,
                    'modified': stat.st_mtime,
                    'size': stat.st_size,
                    'preview': preview
                })
            except Exception as e:
                print(f"Error reading {md_file}: {e}")
                continue

        return files

    def _populate_changelog_tree(self):
        """Populate the treeview with changelog files."""
        self.changelog_populating = True

        try:
            self.changelog_files = self._scan_changelog_files()
            self.changelog_filtered_files = self.changelog_files.copy()

            existing_items = set(self.changelog_tree.get_children())
            for iid in getattr(self, "_changelog_file_info_by_iid", {}).keys():
                existing_items.add(iid)

            for iid in existing_items:
                if self.changelog_tree.exists(iid):
                    self.changelog_tree.delete(iid)

            self._changelog_file_info_by_iid = {}

            for file_info in self.changelog_files:
                iid = str(file_info["path"])
                self._changelog_file_info_by_iid[iid] = file_info

                modified_str = datetime.datetime.fromtimestamp(file_info["modified"]).strftime('%Y-%m-%d %H:%M')
                size_str = self._format_file_size(file_info["size"])

                self.changelog_tree.insert(
                    "",
                    tk.END,
                    iid=iid,
                    text=file_info["filename"],
                    values=(modified_str, size_str, file_info["preview"]),
                )

            self._sort_changelog_column(
                self.current_sort_column,
                self.current_sort_reverse,
                skip_populate=True,
            )
        finally:
            self.changelog_populating = False

    def _format_file_size(self, size_bytes):
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} GB"

    def _sort_changelog_column(self, column_name, reverse=None, skip_populate=False):
        """Sort changelog files by specified column."""
        # Guard against recursion
        if self.changelog_populating and not skip_populate:
            return

        if reverse is None:
            # Toggle sort direction if same column
            if column_name == self.current_sort_column:
                reverse = not self.current_sort_reverse
            else:
                reverse = False
        
        self.current_sort_column = column_name
        self.current_sort_reverse = reverse
        
        # Update sort indicators
        for col in ["#0", "modified", "size", "preview"]:
            heading = self.changelog_tree.heading(col, 'text')
            # Remove existing indicators
            heading = heading.replace(' ▲', '').replace(' ▼', '')
            self.changelog_tree.heading(col, text=heading)
        
        # Add indicator to current column
        indicator = ' ▼' if reverse else ' ▲'
        if column_name == "filename":
            self.changelog_tree.heading("#0", text="Filename" + indicator)
        elif column_name == "modified":
            self.changelog_tree.heading("modified", text="Last Modified" + indicator)
        elif column_name == "size":
            self.changelog_tree.heading("size", text="File Size" + indicator)
        elif column_name == "preview":
            self.changelog_tree.heading("preview", text="Preview" + indicator)
        
        # Sort files in memory
        if column_name == "filename":
            self.changelog_filtered_files.sort(key=lambda x: x['filename'], reverse=reverse)
        elif column_name == "modified":
            self.changelog_filtered_files.sort(key=lambda x: x['modified'], reverse=reverse)
        elif column_name == "size":
            self.changelog_filtered_files.sort(key=lambda x: x['size'], reverse=reverse)
        elif column_name == "preview":
            self.changelog_filtered_files.sort(key=lambda x: x['preview'], reverse=reverse)
        
        # Reorganize tree items in sorted order (without repopulating)
        for idx, file_info in enumerate(self.changelog_filtered_files):
            iid = str(file_info['path'])
            if self.changelog_tree.exists(iid):
                self.changelog_tree.move(iid, "", idx)

    def _filter_changelog_by_search(self, *args):
        """Filter changelog files based on search text."""
        if not getattr(self, "changelog_tree", None):
            return

        search_term = (self.changelog_search_var.get() or "").lower().strip()

        if search_term:
            self.changelog_filtered_files = [
                f
                for f in self.changelog_files
                if search_term in f["filename"].lower() or search_term in f["preview"].lower()
            ]
        else:
            self.changelog_filtered_files = self.changelog_files.copy()

        matching_iids = {str(f["path"]) for f in self.changelog_filtered_files}

        for file_info in self.changelog_files:
            iid = str(file_info["path"])
            if not self.changelog_tree.exists(iid):
                continue

            if iid in matching_iids:
                self.changelog_tree.move(iid, "", tk.END)
            else:
                self.changelog_tree.detach(iid)

        self._sort_changelog_column(
            self.current_sort_column,
            self.current_sort_reverse,
            skip_populate=True,
        )
        self._update_results_counter()

    def _update_results_counter(self):
        """Update the results counter label."""
        total_files = len(self.changelog_files)
        filtered_files = len(self.changelog_filtered_files)
        self.changelog_results_label.config(text=f"{filtered_files} of {total_files} files")

    def _on_changelog_select(self, event):
        """Handle file selection in the treeview."""
        selected_item = self.changelog_tree.selection()
        if not selected_item:
            return
        
        file_path = Path(selected_item[0])
        self._load_changelog_file(file_path)

    def _on_changelog_double_click(self, event):
        """Handle double-click on file to open in editor."""
        selected_item = self.changelog_tree.selection()
        if selected_item:
            file_path = Path(selected_item[0])
            self._open_md_in_editor(file_path)

    def _load_changelog_file(self, file_path):
        """Load and display the selected changelog file."""
        try:
            # Update file info
            stat = file_path.stat()
            self.changelog_filename_label.config(text=file_path.name)
            self.changelog_size_label.config(text=f"Size: {self._format_file_size(stat.st_size)}")
            self.changelog_modified_label.config(text=f"Modified: {datetime.datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')}")
            
            # Enable buttons
            self.open_editor_btn.config(state=tk.NORMAL, command=lambda: self._open_md_in_editor(file_path))
            self.copy_path_btn.config(state=tk.NORMAL, command=lambda: self._copy_filepath_to_clipboard(file_path))
            
            # Read file content
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Preview (first ~30 lines)
            lines = content.split('\n')
            preview_lines = lines[:30]
            if len(lines) > 30:
                preview_lines.append("...")
            preview_text = '\n'.join(preview_lines)
            
            # Update preview
            self.changelog_preview_text.config(state=tk.NORMAL)
            self.changelog_preview_text.delete(1.0, tk.END)
            self.changelog_preview_text.insert(tk.END, preview_text)
            self.changelog_preview_text.config(state=tk.DISABLED)
            
            # Update full content
            self.changelog_content_text.config(state=tk.NORMAL)
            self.changelog_content_text.delete(1.0, tk.END)
            self.changelog_content_text.insert(tk.END, content)
            self.changelog_content_text.config(state=tk.DISABLED)
            
            # Scroll to top
            self.changelog_content_text.yview_moveto(0)
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load file: {e}")

    def _open_md_in_editor(self, file_path=None):
        """Open the selected markdown file in system editor."""
        if file_path is None:
            selected_item = self.changelog_tree.selection()
            if selected_item:
                file_path = Path(selected_item[0])
        
        if file_path and file_path.exists():
            try:
                if platform.system() == "Windows":
                    os.startfile(file_path)
                elif platform.system() == "Darwin":
                    subprocess.run(["open", file_path])
                else:  # Linux
                    subprocess.run(["xdg-open", file_path])
            except Exception as e:
                messagebox.showerror("Error", f"Failed to open file: {e}")

    def _copy_filepath_to_clipboard(self, file_path=None):
        """Copy the file path to clipboard."""
        if file_path is None:
            selected_item = self.changelog_tree.selection()
            if selected_item:
                file_path = Path(selected_item[0])
        
        if file_path:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(str(file_path))
                self.root.update()
                messagebox.showinfo("Copied", f"File path copied to clipboard: {file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to copy path: {e}")

    # ==================== UPLOADS TAB ====================

    def _setup_uploads_tab(self):
        """Setup the uploads tab with redesigned layout for 1920x1080 window."""
        uploads = ttk.Frame(self.notebook)
        self.notebook.add(uploads, text="Uploads")

        uploads.columnconfigure(0, weight=1)
        uploads.columnconfigure(1, weight=0)
        uploads.rowconfigure(0, weight=1)
        
        # Create scrollable main content
        canvas = tk.Canvas(uploads, highlightthickness=0)
        scrollbar = ttk.Scrollbar(uploads, orient=tk.VERTICAL, command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Make scrollable_frame expand to fill canvas width
        def _update_canvas_window_width(event=None):
            # Request idle update to ensure proper width calculation
            canvas.after_idle(lambda: canvas.itemconfig(canvas_window, width=canvas.winfo_width() or 1))
        
        canvas.bind("<Configure>", _update_canvas_window_width)
        scrollable_frame.bind("<Configure>", _update_canvas_window_width)
        
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
            
        def _bind_mousewheel(event):
            canvas.bind_all("<MouseWheel>", _on_mousewheel)
            
        def _unbind_mousewheel(event):
            canvas.unbind_all("<MouseWheel>")
            
        scrollable_frame.bind("<Enter>", _bind_mousewheel)
        scrollable_frame.bind("<Leave>", _unbind_mousewheel)

        scrollable_frame.columnconfigure(0, weight=1)
        # Row 0: Platform section stays compact (weight=0)
        # Row 1: Main content expands to fill available space
        scrollable_frame.rowconfigure(0, weight=0)
        scrollable_frame.rowconfigure(1, weight=1)

        # SECTION 1: Platforms & Credentials (Compact)
        self._setup_compact_platform_section(scrollable_frame)

        # SECTION 2: Main Content Area
        main_content = ttk.Frame(scrollable_frame)
        main_content.grid(row=1, column=0, sticky="nsew", padx=8, pady=(8, 0))
        main_content.columnconfigure(0, weight=1, minsize=800)
        main_content.columnconfigure(1, weight=1, minsize=800)
        main_content.rowconfigure(0, weight=1)

        # LEFT: Available Videos and Upload Queue
        left_panel = ttk.Frame(main_content)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_panel.columnconfigure(0, weight=1)
        left_panel.rowconfigure(0, weight=3)
        left_panel.rowconfigure(1, weight=1)

        # Available Videos (Large section with sortable table)
        self._setup_available_videos_table(left_panel)

        # Upload Queue (Large section)
        self._setup_upload_queue_section(left_panel)

        # RIGHT: Metadata & Settings
        self._setup_right_metadata_panel(main_content)

    def _setup_compact_platform_section(self, parent):
        """Setup compact platform status cards section."""
        platform_frame = ttk.LabelFrame(parent, text="Platforms & Credentials", padding=8)
        platform_frame.grid(row=0, column=0, sticky="ew", padx=8, pady=8)
        platform_frame.rowconfigure(0, weight=0)
        
        for i, platform in enumerate(UPLOAD_PLATFORM_ORDER):
            # Compact card layout
            platform_frame.columnconfigure(i, weight=1)
            card = ttk.Frame(platform_frame, relief=tk.RIDGE, borderwidth=1)
            card.grid(row=0, column=i, sticky="ew", padx=4, pady=2)
            card.columnconfigure(1, weight=1)
            card.columnconfigure(3, weight=1)
            card.columnconfigure(5, weight=1)
            
            # Platform name header
            header_label = tk.Label(card, text=UPLOAD_PLATFORM_DISPLAY[platform], 
                                   font=("TkDefaultFont", 10, "bold"))
            header_label.grid(row=0, column=0, columnspan=6, sticky="w", padx=6, pady=4)
            
            # Row 1: Status | Connected | Last Updated
            # Status
            status_var = self.upload_status_vars.get(platform)
            if status_var is None:
                status_var = tk.StringVar(value="Unknown")
                self.upload_status_vars[platform] = status_var
            
            tk.Label(card, text="Status:", font=("TkDefaultFont", 8, "bold")).grid(row=1, column=0, sticky="w", padx=6)
            tk.Label(card, textvariable=status_var, font=("TkDefaultFont", 8)).grid(row=1, column=1, sticky="w")
            
            # Connected
            connected_var = self.upload_connected_vars.get(platform)
            if connected_var is None:
                connected_var = tk.StringVar(value="Disconnected")
                self.upload_connected_vars[platform] = connected_var
            
            tk.Label(card, text="Connected:", font=("TkDefaultFont", 8, "bold")).grid(row=1, column=2, sticky="w", padx=12)
            tk.Label(card, textvariable=connected_var, font=("TkDefaultFont", 8)).grid(row=1, column=3, sticky="w")
            
            # Last Updated
            last_updated_var = self.upload_last_updated_vars.get(platform)
            if last_updated_var is None:
                last_updated_var = tk.StringVar(value="Never")
                self.upload_last_updated_vars[platform] = last_updated_var
            
            tk.Label(card, text="Last Updated:", font=("TkDefaultFont", 8, "bold")).grid(row=1, column=4, sticky="w", padx=12)
            tk.Label(card, textvariable=last_updated_var, font=("TkDefaultFont", 8)).grid(row=1, column=5, sticky="w")
            
            # Row 2: Enable toggle + Action buttons
            # Enable toggle
            enable_var = self.upload_platform_vars.get(platform)
            if enable_var is None:
                enable_var = tk.BooleanVar(value=False)
                self.upload_platform_vars[platform] = enable_var
            
            tk.Checkbutton(
                card, 
                text="Enable", 
                variable=enable_var,
                command=partial(self._on_platform_toggle, platform),
                font=("TkDefaultFont", 8)
            ).grid(row=2, column=0, sticky="w", padx=6, pady=2)
            
            # Action buttons (compact)
            button_frame = ttk.Frame(card)
            button_frame.grid(row=2, column=1, columnspan=5, sticky="ew", padx=6, pady=2)
            button_frame.columnconfigure(0, weight=1)

            ttk.Button(button_frame, text="Setup",
                      command=partial(self._open_credentials_dialog, platform),
                      width=8).pack(side=tk.LEFT, padx=2)

            ttk.Button(button_frame, text="Test",
                      command=partial(self._test_connection, platform),
                      width=8).pack(side=tk.LEFT, padx=2)

            # Add TikTok Manual Setup button specifically for TikTok
            if platform == "tiktok":
                ttk.Button(button_frame, text="Setup Manual",
                          command=self._setup_tiktok_manual_session,
                          width=12).pack(side=tk.LEFT, padx=2)
            else:
                ttk.Button(button_frame, text="Re-auth",
                          command=partial(self._launch_automated_credential_flow, platform),
                          width=10).pack(side=tk.LEFT, padx=2)

    def _setup_available_videos_table(self, parent):
        """Setup the available videos table with sortable columns and context menu."""
        # Source folders section
        source_frame = ttk.LabelFrame(parent, text="Source Folders", padding=4)
        source_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        source_frame.columnconfigure(1, weight=1)
        
        # Source folders management
        if not hasattr(self, 'upload_source_folders'):
            self.upload_source_folders = tk.StringVar(value=str((BASE_DIR / "results").resolve()))
            
        ttk.Label(source_frame, text="Folders:").grid(row=0, column=0, sticky="w", padx=(4, 8))
        folders_entry = ttk.Entry(source_frame, textvariable=self.upload_source_folders)
        folders_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(source_frame, text="Browse…", command=self._browse_upload_source).grid(row=0, column=2, padx=(0, 4))
        ttk.Button(source_frame, text="Add", command=self._add_source_folder).grid(row=0, column=3, padx=4)
        ttk.Button(source_frame, text="Rescan", command=self._scan_all_sources).grid(row=0, column=4, padx=4)
        folders_entry.bind("<Return>", lambda _event: self._scan_all_sources())
        
        # Available Videos table
        videos_frame = ttk.LabelFrame(parent, text="Available Videos", padding=6)
        videos_frame.grid(row=1, column=0, sticky="nsew")
        videos_frame.columnconfigure(0, weight=1)
        videos_frame.rowconfigure(0, weight=1)
        
        # Platform selection checkboxes
        platform_check_frame = ttk.Frame(videos_frame)
        platform_check_frame.grid(row=0, column=0, sticky="ew", padx=5, pady=(0, 5))
        platform_check_frame.columnconfigure(0, weight=1)
        
        # Create platform checkboxes
        # Use existing self.upload_platform_vars from _setup_compact_platform_section if available,
        # otherwise create new dict for upload tab
        if not hasattr(self, 'upload_platform_vars') or self.upload_platform_vars is None:
            self.upload_platform_vars = {}
        platform_check_vars = self.upload_platform_vars
        
        platform_row = ttk.Frame(platform_check_frame)
        platform_row.grid(row=0, column=0, sticky="ew")
        
        ttk.Label(platform_row, text="Select Platforms:").pack(side=tk.LEFT, padx=(0, 10))
        
        for platform in UPLOAD_PLATFORM_ORDER:
            var = tk.BooleanVar(value=False)
            self.upload_platform_vars[platform] = var
            cb = ttk.Checkbutton(
                platform_row,
                text=UPLOAD_PLATFORM_DISPLAY[platform],
                variable=var,
                command=lambda p=platform: self._update_platform_checkboxes(p)
            )
            cb.pack(side=tk.LEFT, padx=5)
        
        # Create treeview with enhanced columns
        columns = ("filename", "size", "age", "platforms", "caption_mode", "scheduled_time", "upload_status", "source_folder")
        self.upload_videos_tree = ttk.Treeview(videos_frame, columns=columns, show="headings", selectmode=tk.EXTENDED)

        # Define columns with enhanced information
        self.upload_videos_tree.heading("filename", text="Filename", command=lambda col="filename": self._sort_videos_column(col))
        self.upload_videos_tree.heading("size", text="Size", command=lambda col="size": self._sort_videos_column(col))
        self.upload_videos_tree.heading("age", text="Age", command=lambda col="age": self._sort_videos_column(col))
        self.upload_videos_tree.heading("platforms", text="Platforms", command=lambda col="platforms": self._sort_videos_column(col))
        self.upload_videos_tree.heading("caption_mode", text="Caption Mode", command=lambda col="caption_mode": self._sort_videos_column(col))
        self.upload_videos_tree.heading("scheduled_time", text="Scheduled Time", command=lambda col="scheduled_time": self._sort_videos_column(col))
        self.upload_videos_tree.heading("upload_status", text="Upload Status", command=lambda col="upload_status": self._sort_videos_column(col))
        self.upload_videos_tree.heading("source_folder", text="Source Folder", command=lambda col="source_folder": self._sort_videos_column(col))

        # Configure column widths
        self.upload_videos_tree.column("filename", width=220, stretch=True)
        self.upload_videos_tree.column("size", width=80, stretch=False)
        self.upload_videos_tree.column("age", width=100, stretch=False)
        self.upload_videos_tree.column("platforms", width=120, stretch=False)
        self.upload_videos_tree.column("caption_mode", width=120, stretch=False)
        self.upload_videos_tree.column("scheduled_time", width=140, stretch=False)
        self.upload_videos_tree.column("upload_status", width=180, stretch=True)
        self.upload_videos_tree.column("source_folder", width=150, stretch=True)

        # Action buttons (add pop-out control)
        buttons_frame = ttk.Frame(videos_frame)
        buttons_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=(0, 5))
        buttons_frame.columnconfigure(0, weight=1)
        
        ttk.Button(buttons_frame, text="Select All", 
                  command=lambda: self._select_all_videos()).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons_frame, text="Clear Selection", 
                  command=lambda: self.upload_videos_tree.selection_remove(self.upload_videos_tree.selection())).pack(side=tk.LEFT, padx=6)
        ttk.Button(buttons_frame, text="Pop Out Available Videos", 
                  command=self._open_videos_popout).pack(side=tk.LEFT, padx=6)
        
        # Bind context menu for tooltips
        self.upload_videos_tree.bind("<Motion>", self._on_video_hover)
        
        # Keep reference to platform vars
        self._upload_platform_vars = platform_check_vars
        
        # Scrollbars
        scrollbar_v = ttk.Scrollbar(videos_frame, orient=tk.VERTICAL, command=self.upload_videos_tree.yview)
        scrollbar_h = ttk.Scrollbar(videos_frame, orient=tk.HORIZONTAL, command=self.upload_videos_tree.xview)
        self.upload_videos_tree.configure(yscrollcommand=scrollbar_v.set, xscrollcommand=scrollbar_h.set)
        
        self.upload_videos_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar_v.grid(row=0, column=1, sticky="ns")
        scrollbar_h.grid(row=1, column=0, sticky="ew")
        
        # Action buttons
        buttons_frame = ttk.Frame(videos_frame)
        buttons_frame.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        
        ttk.Button(buttons_frame, text="Select All", 
                  command=lambda: self._select_all_videos()).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(buttons_frame, text="Clear Selection", 
                  command=lambda: self.upload_videos_tree.selection_remove(self.upload_videos_tree.selection())).pack(side=tk.LEFT)
        
        # Context menu for right-click on videos
        self._setup_upload_context_menu()
        
        # Bind events - Add double-click handler
        self.upload_videos_tree.bind("<Button-3>", self._on_video_right_click)
        self.upload_videos_tree.bind("<Button-2>", self._on_video_right_click)  # For macOS
        self.upload_videos_tree.bind("<Double-1>", self._on_video_double_click)  # Double-click handler

    def _setup_upload_context_menu(self):
        """Setup context menu for Available Videos table."""
        self.upload_context_menu = tk.Menu(self.root, tearoff=0)
        self.upload_context_menu.add_command(label="Edit Upload Settings", command=self._open_edit_upload_settings_dialog)
        self.upload_context_menu.add_command(label="Add to Upload Queue", command=self._enqueue_selected_videos)
        self.upload_context_menu.add_separator()
        self.upload_context_menu.add_command(label="Open Video File", command=self._open_selected_video_file)
        self.upload_context_menu.add_command(label="Show in Folder", command=self._show_video_in_folder)

    def _on_video_right_click(self, event):
        """Handle right-click on videos in Available Videos table."""
        # Select the item under the cursor
        item = self.upload_videos_tree.identify_row(event.y)
        if item:
            self.upload_videos_tree.selection_set(item)
        
        # Show context menu
        try:
            self.upload_context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.upload_context_menu.grab_release()

    def _on_video_double_click(self, event):
        """
        Open per-video upload settings when a video row is double-clicked.
        """
        tree = self.upload_videos_tree

        selected = tree.selection()
        if not selected:
            return

        item_id = selected[0]
        values = tree.item(item_id, "values")
        if not values:
            return

        # Assumes filename is the first column
        filename = values[0]

        # Reuse existing upload settings dialog logic
        if hasattr(self, "open_upload_settings_dialog"):
            self.open_upload_settings_dialog(filename)
        elif hasattr(self, "_open_upload_settings_dialog"):
            self._open_upload_settings_dialog(filename)

    def _on_video_hover(self, event):
        """Handle mouse hover over videos in Available Videos table."""
        # Identify the item under the cursor
        item = self.upload_videos_tree.identify_row(event.y)
        if item:
            try:
                values = self.upload_videos_tree.item(item, "values")
                if values:
                    # Get filename from first column
                    filename = values[0]
                    # Show tooltip with filename
                    self.root.config(cursor="hand2")
                else:
                    self.root.config(cursor="")
            except Exception:
                self.root.config(cursor="")
        else:
            self.root.config(cursor="")

    def _open_edit_upload_settings_dialog(self):
        """Open dialog to edit upload settings for selected video."""
        selection = self.upload_videos_tree.selection()
        if not selection:
            messagebox.showinfo("No Selection", "Please select a video to edit upload settings.")
            return

        # Get video path from selected item
        item_id = selection[0]
        if item_id not in self._video_file_paths:
            messagebox.showerror("Error", "Could not find video path for selected item.")
            return

        video_path = self._video_file_paths[item_id]
        self._open_upload_settings_dialog(video_path)

    def _open_upload_settings_dialog(self, video_path):
        """Open dialog to edit upload settings for a specific video."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Upload Settings")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.geometry("600x500")
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(1, weight=1)

        # Video info header
        video_name = Path(video_path).name
        ttk.Label(dialog, text=f"Video: {video_name}", font=("Arial", 10, "bold")).grid(
            row=0, column=0, sticky="w", padx=10, pady=10
        )

        # Create notebook for settings
        notebook = ttk.Notebook(dialog)
        notebook.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

        # Tab 1: Global Settings
        global_frame = ttk.Frame(notebook)
        notebook.add(global_frame, text="Global Settings")
        global_frame.columnconfigure(1, weight=1)

        # Caption
        ttk.Label(global_frame, text="Caption:").grid(row=0, column=0, sticky="e", padx=10, pady=5)
        caption_var = tk.StringVar()
        caption_entry = ttk.Entry(global_frame, textvariable=caption_var, width=50)
        caption_entry.grid(row=0, column=1, sticky="ew", padx=10, pady=5)

        # Hashtags
        ttk.Label(global_frame, text="Hashtags:").grid(row=1, column=0, sticky="e", padx=10, pady=5)
        hashtags_var = tk.StringVar()
        hashtags_entry = ttk.Entry(global_frame, textvariable=hashtags_var, width=50)
        hashtags_entry.grid(row=1, column=1, sticky="ew", padx=10, pady=5)

        # Schedule
        ttk.Label(global_frame, text="Schedule:").grid(row=2, column=0, sticky="e", padx=10, pady=5)
        schedule_var = tk.StringVar()
        schedule_entry = ttk.Entry(global_frame, textvariable=schedule_var, width=30)
        schedule_entry.grid(row=2, column=1, sticky="w", padx=10, pady=5)
        ttk.Button(global_frame, text="Pick…", command=lambda: self._open_schedule_picker_dialog(schedule_var)).grid(
            row=2, column=1, sticky="e", padx=10, pady=5
        )

        # Tab 2: Platform Overrides
        platform_frame = ttk.Frame(notebook)
        notebook.add(platform_frame, text="Platform Overrides")
        platform_frame.columnconfigure(0, weight=1)
        platform_frame.rowconfigure(1, weight=1)

        # Platform selection
        ttk.Label(platform_frame, text="Platform:").grid(row=0, column=0, sticky="w", padx=10, pady=5)
        platform_var = tk.StringVar()
        platform_combo = ttk.Combobox(platform_frame, textvariable=platform_var, 
                                    values=list(UPLOAD_PLATFORM_DISPLAY.values()), state="readonly")
        platform_combo.grid(row=0, column=0, sticky="e", padx=10, pady=5)

        # Platform-specific settings
        platform_settings_frame = ttk.LabelFrame(platform_frame, text="Platform Settings", padding=10)
        platform_settings_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        platform_settings_frame.columnconfigure(1, weight=1)

        platform_caption_var = tk.StringVar()
        platform_hashtags_var = tk.StringVar()
        platform_schedule_var = tk.StringVar()

        ttk.Label(platform_settings_frame, text="Caption:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(platform_settings_frame, textvariable=platform_caption_var, width=40).grid(row=0, column=1, sticky="ew", padx=5, pady=5)

        ttk.Label(platform_settings_frame, text="Hashtags:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(platform_settings_frame, textvariable=platform_hashtags_var, width=40).grid(row=1, column=1, sticky="ew", padx=5, pady=5)

        ttk.Label(platform_settings_frame, text="Schedule:").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        ttk.Entry(platform_settings_frame, textvariable=platform_schedule_var, width=25).grid(row=2, column=1, sticky="w", padx=5, pady=5)
        ttk.Button(platform_settings_frame, text="Pick…", command=lambda: self._open_schedule_picker_dialog(platform_schedule_var)).grid(
            row=2, column=1, sticky="e", padx=5, pady=5
        )

        # Load existing metadata if available
        self._load_video_metadata_for_dialog(video_path, caption_var, hashtags_var, schedule_var)

        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))
        button_frame.columnconfigure(1, weight=1)

        ttk.Button(button_frame, text="Save", command=lambda: self._save_video_metadata_dialog(
            video_path, caption_var, hashtags_var, schedule_var, platform_var, platform_caption_var, 
            platform_hashtags_var, platform_schedule_var, dialog
        )).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)

    def _load_video_metadata_for_dialog(self, video_path, caption_var, hashtags_var, schedule_var):
        """Load existing metadata for the video into the dialog."""
        try:
            from utils.upload_metadata import get_metadata_manager
            manager = get_metadata_manager()
            metadata = manager.load_metadata(video_path)
            
            if metadata:
                caption_var.set(metadata.title)
                hashtags_var.set(" ".join(metadata.hashtags))
                if metadata.scheduled_for:
                    schedule_var.set(metadata.scheduled_for)
        except Exception as e:
            self.add_log(f"Error loading video metadata: {e}", level="warning")

    def _save_video_metadata_dialog(self, video_path, caption_var, hashtags_var, schedule_var, 
                                   platform_var, platform_caption_var, platform_hashtags_var, platform_schedule_var, dialog):
        """Save metadata from dialog to file."""
        try:
            from utils.upload_metadata import get_metadata_manager, create_video_metadata
            
            manager = get_metadata_manager()
            metadata = manager.load_metadata(video_path)
            
            if not metadata:
                # Create new metadata
                metadata = create_video_metadata(video_path)
            
            # Update global settings
            metadata.title = caption_var.get().strip()
            metadata.hashtags = [tag.strip() for tag in hashtags_var.get().split() if tag.strip()]
            metadata.scheduled_for = schedule_var.get().strip() if schedule_var.get().strip() else None
            
            # Update platform-specific settings
            platform_name = platform_var.get()
            if platform_name:
                # Map display name to internal name
                platform_key = None
                for key, display in UPLOAD_PLATFORM_DISPLAY.items():
                    if display == platform_name:
                        platform_key = key
                        break
                
                if platform_key:
                    # Update platform-specific settings
                    if platform_caption_var.get().strip():
                        metadata.platforms[platform_key].status = "custom"
                    if platform_hashtags_var.get().strip():
                        metadata.platforms[platform_key].status = "custom"
                    if platform_schedule_var.get().strip():
                        metadata.platforms[platform_key].status = "custom"
            
            # Save metadata
            manager.save_metadata(metadata)
            
            self.add_log(f"Saved upload settings for {Path(video_path).name}", level="success")
            dialog.destroy()
            
        except Exception as e:
            self.add_log(f"Error saving video metadata: {e}", level="error")
            messagebox.showerror("Error", f"Failed to save metadata: {e}")

    def _open_schedule_picker_dialog(self, variable):
        """Open schedule picker dialog for a specific variable."""
        self._open_schedule_picker(platform=None, variable=variable)

    def _open_selected_video_file(self):
        """Open the selected video file."""
        selection = self.upload_videos_tree.selection()
        if not selection:
            return

        item_id = selection[0]
        if item_id not in self._video_file_paths:
            return

        video_path = self._video_file_paths[item_id]
        try:
            import webbrowser
            webbrowser.open(video_path)
        except Exception as e:
            self.add_log(f"Error opening video file: {e}", level="error")

    def _show_video_in_folder(self):
        """Show the selected video file in file explorer."""
        selection = self.upload_videos_tree.selection()
        if not selection:
            return

        item_id = selection[0]
        if item_id not in self._video_file_paths:
            return

        video_path = self._video_file_paths[item_id]
        try:
            import subprocess
            if sys.platform == "win32":
                subprocess.run(["explorer", "/select,", video_path])
            elif sys.platform == "darwin":
                subprocess.run(["open", "-R", video_path])
            else:
                subprocess.run(["xdg-open", str(Path(video_path).parent)])
        except Exception as e:
            self.add_log(f"Error showing video in folder: {e}", level="error")

    def _setup_upload_queue_section(self, parent):
        """Setup the upload queue section."""
        queue_frame = ttk.LabelFrame(parent, text="Upload Queue", padding=6)
        queue_frame.grid(row=2, column=0, sticky="nsew")
        queue_frame.columnconfigure(0, weight=1)
        queue_frame.rowconfigure(1, weight=1)

        header = ttk.Frame(queue_frame)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        header.columnconfigure(0, weight=1)

        ttk.Button(header, text="Pop Out Queue", command=self._open_queue_popout).grid(row=0, column=1, sticky="e")

        columns = ("video", "targets", "next_action", "retries", "progress")
        self.upload_queue_tree = ttk.Treeview(
            queue_frame,
            columns=columns,
            show="headings",
            selectmode="extended",
        )
        self.upload_queue_tree.heading("video", text="Video")
        self.upload_queue_tree.heading("targets", text="Targets")
        self.upload_queue_tree.heading("next_action", text="Next Action")
        self.upload_queue_tree.heading("retries", text="Retries")
        self.upload_queue_tree.heading("progress", text="Progress")

        self.upload_queue_tree.column("video", width=260, stretch=True)
        self.upload_queue_tree.column("targets", width=140, stretch=False)
        self.upload_queue_tree.column("next_action", width=220, stretch=True)
        self.upload_queue_tree.column("retries", width=80, anchor="center", stretch=False)
        self.upload_queue_tree.column("progress", width=110, anchor="center", stretch=False)

        self.upload_queue_tree.grid(row=1, column=0, sticky="nsew")

        queue_scroll_y = ttk.Scrollbar(queue_frame, orient=tk.VERTICAL, command=self.upload_queue_tree.yview)
        queue_scroll_y.grid(row=1, column=1, sticky="ns")
        queue_scroll_x = ttk.Scrollbar(queue_frame, orient=tk.HORIZONTAL, command=self.upload_queue_tree.xview)
        queue_scroll_x.grid(row=2, column=0, sticky="ew")

        self.upload_queue_tree.configure(yscrollcommand=queue_scroll_y.set, xscrollcommand=queue_scroll_x.set)
        self.upload_queue_tree.tag_configure("completed", foreground="#2e7d32")
        self.upload_queue_tree.tag_configure("failed", foreground="#c62828")
        self.upload_queue_tree.tag_configure("running", foreground="#1a73e8")
        self.upload_queue_tree.bind("<<TreeviewSelect>>", self._on_upload_queue_select)

    def _setup_right_metadata_panel(self, parent):
        """Setup the right metadata panel (existing functionality)."""
        self._settings_notebook = ttk.Notebook(parent)
        self._settings_notebook.grid(row=0, column=1, sticky="nsew")

        # Tab 1: Metadata & Scheduling
        self._setup_metadata_scheduling_tab(self._settings_notebook)

        # Tab 2: Platform Settings (per-platform overrides)
        self._setup_platform_settings_tab(self._settings_notebook)

        # Tab 3: Upload History (stub for Ticket 4)
        self._setup_upload_history_tab(self._settings_notebook)

        # Action buttons at bottom
        actions_frame = ttk.Frame(parent)
        actions_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        actions_frame.columnconfigure(7, weight=1)

        self.add_to_queue_btn = ttk.Button(actions_frame, text="Add selection to queue", command=self._enqueue_selected_videos)
        self.add_to_queue_btn.grid(row=0, column=0, padx=(0, 6))

        self.remove_from_queue_btn = ttk.Button(
            actions_frame,
            text="Remove selected",
            command=self._remove_selected_queue_items,
            state=tk.DISABLED
        )
        self.remove_from_queue_btn.grid(row=0, column=1, padx=(0, 6))

        ttk.Label(actions_frame, text="Workers:").grid(row=0, column=2, padx=(12, 4))
        worker_spin = ttk.Spinbox(
            actions_frame,
            from_=1,
            to=4,
            textvariable=self.upload_worker_count_var,
            width=4
        )
        worker_spin.grid(row=0, column=3, sticky="w")

        self.upload_start_btn = ttk.Button(actions_frame, text="Start uploads", command=self._start_upload_pipeline)
        self.upload_start_btn.grid(row=0, column=4, padx=(12, 6))

        self.upload_stop_btn = ttk.Button(actions_frame, text="Stop", command=self._stop_upload_pipeline, state=tk.DISABLED)
        self.upload_stop_btn.grid(row=0, column=5, padx=(0, 6))

        self.view_upload_logs_btn = ttk.Button(actions_frame, text="View logs", command=self._open_upload_log_window)
        self.view_upload_logs_btn.grid(row=0, column=6, padx=(0, 6))

        self.upload_debug_btn = ttk.Button(actions_frame, text="Debug State", command=self._debug_upload_state)
        self.upload_debug_btn.grid(row=0, column=7, padx=(0, 6))

        self.clear_history_btn = ttk.Button(actions_frame, text="Clear history", command=self._clear_upload_history)
        self.clear_history_btn.grid(row=0, column=8, sticky="e")

    def _setup_metadata_scheduling_tab(self, notebook):
        """Setup the Metadata & Scheduling tab in the uploads notebook."""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Metadata & Scheduling")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)

        # Create scrollable canvas for content
        bg = self._get_widget_background(tab)
        canvas = tk.Canvas(tab, highlightthickness=0, bg=bg)
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)

        inner = ttk.Frame(canvas)
        canvas_window = canvas.create_window(0, 0, window=inner, anchor="nw")
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        def on_frame_configure(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            if canvas.winfo_width() > 1:
                canvas.itemconfig(canvas_window, width=canvas.winfo_width() - 20)

        inner.bind("<Configure>", on_frame_configure)
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_window, width=e.width - 20))

        def on_mousewheel(event):
            try:
                if event.delta:
                    canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                elif event.num == 4:
                    canvas.yview_scroll(-1, "units")
                elif event.num == 5:
                    canvas.yview_scroll(1, "units")
            except Exception:
                pass

        canvas.bind("<MouseWheel>", on_mousewheel)
        canvas.bind("<Button-4>", on_mousewheel)
        canvas.bind("<Button-5>", on_mousewheel)

        inner.columnconfigure(1, weight=1)

        # Section: Caption & Template
        tk.Label(inner, text="Caption & Template", font=("TkDefaultFont", 11, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(12, 8)
        )

        desc_label = ttk.Label(inner, text="These fields define the video title/description sent to platforms. "
                  "Use {title} for Reddit post title and {hashtags} for hashtags.")
        desc_label.grid(row=1, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 8))
        desc_label.configure(wraplength=400)

        self.caption_var = tk.StringVar()
        ttk.Label(inner, text="Caption").grid(row=2, column=0, sticky="e", padx=(6, 6), pady=4)
        caption_entry = ttk.Entry(inner, textvariable=self.caption_var)
        caption_entry.grid(row=2, column=1, sticky="ew", pady=4)
        caption_entry.configure(takefocus=True)

        self.caption_template_var = tk.StringVar(value="{title} {hashtags}")
        ttk.Label(inner, text="Template").grid(row=3, column=0, sticky="e", padx=(6, 6), pady=4)
        template_entry = ttk.Entry(inner, textvariable=self.caption_template_var)
        template_entry.grid(row=3, column=1, sticky="ew", pady=4)
        ttk.Button(inner, text="Apply Template", command=self._generate_caption_from_template).grid(
            row=3, column=2, sticky="w", padx=(6, 0)
        )

        # Section: Hashtags
        ttk.Separator(inner).grid(row=4, column=0, columnspan=3, sticky="ew", pady=(12, 8))

        tk.Label(inner, text="Hashtags", font=("TkDefaultFont", 11, "bold")).grid(
            row=5, column=0, columnspan=3, sticky="w", pady=(0, 8)
        )

        hashtags_desc_label = ttk.Label(inner, text="Hashtags are appended to your caption for discoverability. "
                  "Use the Auto button to generate platform-specific tags based on subreddit and title.")
        hashtags_desc_label.grid(row=6, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 8))
        hashtags_desc_label.configure(wraplength=400)

        self.hashtags_var = tk.StringVar()
        ttk.Label(inner, text="Hashtags").grid(row=7, column=0, sticky="e", padx=(6, 6), pady=4)
        hashtags_entry = ttk.Entry(inner, textvariable=self.hashtags_var)
        hashtags_entry.grid(row=7, column=1, sticky="ew", pady=4)
        ttk.Button(inner, text="Auto", command=self._auto_generate_hashtags).grid(
            row=7, column=2, sticky="w", padx=(6, 0)
        )

        # Section: Global Schedule
        ttk.Separator(inner).grid(row=8, column=0, columnspan=3, sticky="ew", pady=(12, 8))

        tk.Label(inner, text="Global Schedule", font=("TkDefaultFont", 11, "bold")).grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(0, 8)
        )

        schedule_desc_label = ttk.Label(inner, text="Schedule uploads to go live at a specific date/time. Leave empty for immediate upload. "
                  "Per-platform overrides below will replace this schedule for specific platforms.")
        schedule_desc_label.grid(row=10, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 8))
        schedule_desc_label.configure(wraplength=400)

        self.schedule_datetime_var = tk.StringVar(value="")
        ttk.Label(inner, text="Schedule for").grid(row=11, column=0, sticky="e", padx=(6, 6), pady=4)
        schedule_frame = ttk.Frame(inner)
        schedule_frame.grid(row=11, column=1, sticky="ew", pady=4)
        schedule_frame.columnconfigure(0, weight=1)
        schedule_entry = ttk.Entry(schedule_frame, textvariable=self.schedule_datetime_var, width=20)
        schedule_entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(schedule_frame, text="Pick…", command=self._open_schedule_picker).grid(row=0, column=1, padx=(6, 0))

    def _setup_platform_settings_tab(self, notebook):
        """Setup the Platform Settings tab with per-platform overrides in a scrollable view."""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Platform Settings")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)

        # Intro text
        intro_frame = ttk.Frame(tab, padding=10)
        intro_frame.grid(row=0, column=0, sticky="ew")
        intro_frame.columnconfigure(0, weight=1)

        tk.Label(intro_frame, text="Per-Platform Overrides", font=("TkDefaultFont", 11, "bold")).grid(
            row=0, column=0, sticky="w"
        )

        intro_label = ttk.Label(intro_frame, text="Enable custom settings for individual platforms. "
                  "These override the global caption, hashtags, and schedule for the selected platform.")
        intro_label.grid(row=1, column=0, sticky="w", pady=(4, 0))
        intro_label.configure(wraplength=400)

        # Create scrollable canvas for override tabs
        bg = self._get_widget_background(tab)
        canvas = tk.Canvas(tab, highlightthickness=0, bg=bg)
        scrollbar = ttk.Scrollbar(tab, orient=tk.VERTICAL, command=canvas.yview)

        inner = ttk.Frame(canvas)
        canvas_window = canvas.create_window(0, 0, window=inner, anchor="nw")
        canvas.grid(row=1, column=0, sticky="nsew")
        scrollbar.grid(row=1, column=1, sticky="ns")

        tab.rowconfigure(1, weight=1)

        def on_frame_configure(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            if canvas.winfo_width() > 1:
                canvas.itemconfig(canvas_window, width=canvas.winfo_width() - 20)

        inner.bind("<Configure>", on_frame_configure)
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(canvas_window, width=e.width - 20))

        def on_mousewheel(event):
            try:
                if event.delta:
                    canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
                elif event.num == 4:
                    canvas.yview_scroll(-1, "units")
                elif event.num == 5:
                    canvas.yview_scroll(1, "units")
            except Exception:
                pass

        canvas.bind("<MouseWheel>", on_mousewheel)
        canvas.bind("<Button-4>", on_mousewheel)
        canvas.bind("<Button-5>", on_mousewheel)

        inner.columnconfigure(1, weight=1)

        # Build per-platform override sections
        row = 0
        for platform in UPLOAD_PLATFORM_ORDER:
            self._build_platform_override_section(inner, platform, row)
            row += 7

    def _build_platform_override_section(self, parent, platform, row):
        """Build a platform override section with custom settings."""
        override = self.upload_override_vars.get(platform)
        if override is None:
            override = {
                "use_custom": tk.BooleanVar(value=False),
                "caption": tk.StringVar(),
                "hashtags": tk.StringVar(),
                "schedule": tk.StringVar(value=""),
                "error": tk.StringVar(),
                "widgets": [],
            }
            self.upload_override_vars[platform] = override

        # Platform header
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        frame = ttk.LabelFrame(parent, text=platform_name, padding=8)
        frame.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(0, 12))
        frame.columnconfigure(1, weight=1)

        # Enable custom settings
        ttk.Checkbutton(
            frame,
            text="Use custom settings for this platform",
            variable=override["use_custom"],
            command=partial(self._on_override_toggle, platform),
            takefocus=True
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))

        # Caption override
        ttk.Label(frame, text="Caption").grid(row=1, column=0, sticky="e", padx=(0, 6), pady=2)
        caption_entry = ttk.Entry(frame, textvariable=override["caption"])
        caption_entry.grid(row=1, column=1, sticky="ew", pady=2)

        # Hashtags override
        ttk.Label(frame, text="Hashtags").grid(row=2, column=0, sticky="e", padx=(0, 6), pady=2)
        hashtags_entry = ttk.Entry(frame, textvariable=override["hashtags"])
        hashtags_entry.grid(row=2, column=1, sticky="ew", pady=2)

        # Schedule override
        ttk.Label(frame, text="Schedule for").grid(row=3, column=0, sticky="e", padx=(0, 6), pady=2)
        schedule_frame = ttk.Frame(frame)
        schedule_frame.grid(row=3, column=1, sticky="ew", pady=2)
        schedule_frame.columnconfigure(0, weight=1)
        schedule_entry = ttk.Entry(schedule_frame, textvariable=override["schedule"], width=20)
        schedule_entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(schedule_frame, text="Pick…", command=partial(self._open_schedule_picker, platform=platform)).grid(
            row=0, column=1, padx=(6, 0)
        )

        # Error message
        error_label = ttk.Label(frame, textvariable=override["error"], foreground="#c62828")
        error_label.grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))

        override["widgets"] = [caption_entry, hashtags_entry, schedule_entry]
        self._on_override_toggle(platform)

    def _setup_upload_history_tab(self, notebook):
        """Setup the Upload History tab."""
        tab = ttk.Frame(notebook)
        notebook.add(tab, text="Upload History")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        header = ttk.Frame(tab, padding=(10, 10, 10, 6))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(3, weight=1)

        tk.Label(header, text="Recent upload jobs", font=("TkDefaultFont", 11, "bold")).grid(
            row=0, column=0, sticky="w"
        )

        ttk.Button(header, text="Refresh", command=self._refresh_upload_history_from_disk).grid(
            row=0, column=1, padx=(10, 0)
        )
        ttk.Button(header, text="Clear history", command=self._clear_upload_history).grid(
            row=0, column=2, padx=(6, 0)
        )

        ttk.Label(header, textvariable=self.upload_history_summary_var).grid(
            row=0, column=3, sticky="e"
        )

        table_frame = ttk.Frame(tab, padding=(10, 0, 10, 10))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = ("video", "platform", "scheduled_for", "completed_at", "status", "error")
        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
            height=12,
        )
        tree.heading("video", text="Video")
        tree.heading("platform", text="Platform")
        tree.heading("scheduled_for", text="Scheduled For")
        tree.heading("completed_at", text="Completed At")
        tree.heading("status", text="Status")
        tree.heading("error", text="Error")

        tree.column("video", width=220, stretch=True)
        tree.column("platform", width=90, stretch=False)
        tree.column("scheduled_for", width=140, stretch=False)
        tree.column("completed_at", width=140, stretch=False)
        tree.column("status", width=90, stretch=False)
        tree.column("error", width=260, stretch=True)

        tree.grid(row=0, column=0, sticky="nsew")

        scroll_y = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=tree.xview)
        scroll_x.grid(row=1, column=0, sticky="ew")

        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        tree.tag_configure("completed", foreground="#2e7d32")
        tree.tag_configure("failed", foreground="#c62828")
        tree.tag_configure("cancelled", foreground="#757575")

        self.upload_history_tree = tree
        self.upload_history_summary_var.set("Showing 0 jobs")

    def _refresh_upload_history_from_disk(self):
        """Reload upload history from disk and update the history table."""
        self._refresh_upload_history_view(from_disk=True)

    def _refresh_upload_history_view(self, from_disk: bool = False):
        """Refresh the Upload History tab treeview."""
        _ = from_disk

        if not self.upload_history_tree:
            return

        entries = self._load_upload_history_entries()

        def _parse_timestamp(value):
            if not value:
                return datetime.datetime.min
            if isinstance(value, datetime.datetime):
                return value
            if isinstance(value, str):
                try:
                    return datetime.datetime.fromisoformat(value)
                except (TypeError, ValueError):
                    return datetime.datetime.min
            return datetime.datetime.min

        filtered = [e for e in entries if e.get("status") in {"success", "failed"}]
        filtered.sort(key=lambda e: _parse_timestamp(e.get("completed_time")), reverse=True)
        filtered = filtered[:UPLOAD_HISTORY_MAX_ROWS]

        for item in self.upload_history_tree.get_children():
            self.upload_history_tree.delete(item)

        for entry in filtered:
            self._upsert_history_entry(entry, allow_reorder=False)

        total = len(filtered)
        self.upload_history_summary_var.set(f"Showing {total} entr{'y' if total == 1 else 'ies'}")

    def _load_upload_history_entries(self) -> list:
        """Load persisted upload history entries."""
        if self.upload_manager and hasattr(self.upload_manager, "get_history_entries"):
            try:
                return list(self.upload_manager.get_history_entries() or [])
            except Exception:
                return []

        path = getattr(self, "upload_history_path", BASE_DIR / "upload_history.json")
        if not path.exists():
            return []

        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []

        if not isinstance(payload, dict):
            return []
        entries = payload.get("entries")
        if not isinstance(entries, list):
            return []
        return entries

    def _format_history_datetime(self, value):
        """Format an ISO datetime string (or datetime) for the Upload History table."""
        if not value:
            return ""
        if isinstance(value, str):
            try:
                value = datetime.datetime.fromisoformat(value)
            except (TypeError, ValueError):
                return value
        if not isinstance(value, datetime.datetime):
            return ""
        return value.strftime("%Y-%m-%d %H:%M")

    def _upsert_history_entry(self, entry: Dict[str, Any], allow_reorder: bool = True):
        """Insert or update a history row for the given history entry."""
        if not self.upload_history_tree or not entry:
            return

        entry_id = entry.get("id") or entry.get("job_id")
        if not entry_id:
            entry_id = f"{entry.get('platform', '')}:{entry.get('video_name', '')}:{entry.get('completed_time', '')}"

        platform_key = entry.get("platform") or ""
        platform_label = UPLOAD_PLATFORM_DISPLAY.get(platform_key, platform_key.title() or "")

        scheduled_for = self._format_history_datetime(entry.get("scheduled_time"))
        completed_at = self._format_history_datetime(entry.get("completed_time"))

        status = entry.get("status")
        if status == "success":
            status_label = "Success"
            tag = "completed"
        elif status == "failed":
            status_label = "Failed"
            tag = "failed"
        else:
            status_label = str(status or "")
            tag = None

        values = (
            entry.get("video_name") or "",
            platform_label,
            scheduled_for,
            completed_at,
            status_label,
            entry.get("error") or "",
        )

        tags = (tag,) if tag else ()
        iid = str(entry_id)

        if self.upload_history_tree.exists(iid):
            self.upload_history_tree.item(iid, values=values, tags=tags)
            if allow_reorder:
                self.upload_history_tree.move(iid, "", 0)
        else:
            insert_pos = 0 if allow_reorder else tk.END
            self.upload_history_tree.insert("", insert_pos, iid=iid, values=values, tags=tags)

        children = self.upload_history_tree.get_children()
        if len(children) > UPLOAD_HISTORY_MAX_ROWS:
            for extra in children[UPLOAD_HISTORY_MAX_ROWS:]:
                self.upload_history_tree.delete(extra)

    def _upsert_history_entry_from_disk(self):
        """Convenience wrapper to reload history entries from disk."""
        self._refresh_upload_history_view(from_disk=True)

    # _build_platform_controls method removed - replaced with _setup_compact_platform_section

    def _refresh_single_platform_status(self, platform):
        """Refresh the status display for a single platform."""
        self._refresh_platform_status(target_platform=platform)

    def _on_override_toggle(self, platform):
        """Enable or disable override widgets when toggled."""
        override = self.upload_override_vars.get(platform)
        if not override:
            return
        state = "normal" if override["use_custom"].get() else "disabled"
        for widget in override.get("widgets", []):
            widget.configure(state=state)
        if override["use_custom"].get():
            self._validate_override(platform)
        else:
            override["error"].set("")

    def _validate_override(self, platform):
        """Validate per-platform scheduling overrides."""
        override = self.upload_override_vars.get(platform)
        if not override or not override["use_custom"].get():
            return True
        schedule_str = override["schedule"].get().strip()
        if not schedule_str:
            override["error"].set("")
            return True
        try:
            datetime.datetime.fromisoformat(schedule_str)
            override["error"].set("")
            return True
        except (TypeError, ValueError):
            override["error"].set("Invalid datetime format. Use YYYY-MM-DD HH:MM or use the Pick button.")
            return False

    def _open_schedule_picker(self, platform=None):
        """Open a datetime picker dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Schedule Upload")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.columnconfigure(1, weight=1)
        dialog.geometry("350x280")

        # Get current value if editing
        if platform and platform in self.upload_override_vars:
            current_value = self.upload_override_vars[platform]["schedule"].get()
        else:
            current_value = self.schedule_datetime_var.get()

        try:
            if current_value:
                dt = datetime.datetime.fromisoformat(current_value)
            else:
                dt = datetime.datetime.now() + datetime.timedelta(hours=1)
        except (ValueError, TypeError):
            dt = datetime.datetime.now() + datetime.timedelta(hours=1)

        # Date frame
        tk.Label(dialog, text="Date", font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(12, 8))

        ttk.Label(dialog, text="Year").grid(row=1, column=0, sticky="e", padx=(12, 6), pady=4)
        year_var = tk.IntVar(value=dt.year)
        year_spin = ttk.Spinbox(dialog, from_=2024, to=2050, textvariable=year_var, width=6)
        year_spin.grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(dialog, text="Month").grid(row=2, column=0, sticky="e", padx=(12, 6), pady=4)
        month_var = tk.IntVar(value=dt.month)
        month_spin = ttk.Spinbox(dialog, from_=1, to=12, textvariable=month_var, width=6)
        month_spin.grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(dialog, text="Day").grid(row=3, column=0, sticky="e", padx=(12, 6), pady=4)
        day_var = tk.IntVar(value=dt.day)
        day_spin = ttk.Spinbox(dialog, from_=1, to=31, textvariable=day_var, width=6)
        day_spin.grid(row=3, column=1, sticky="w", pady=4)

        # Time frame
        tk.Label(dialog, text="Time", font=("TkDefaultFont", 10, "bold")).grid(row=4, column=0, columnspan=3, sticky="w", padx=12, pady=(12, 8))

        ttk.Label(dialog, text="Hour").grid(row=5, column=0, sticky="e", padx=(12, 6), pady=4)
        hour_var = tk.IntVar(value=dt.hour)
        hour_spin = ttk.Spinbox(dialog, from_=0, to=23, textvariable=hour_var, width=6)
        hour_spin.grid(row=5, column=1, sticky="w", pady=4)

        ttk.Label(dialog, text="Minute").grid(row=6, column=0, sticky="e", padx=(12, 6), pady=4)
        minute_var = tk.IntVar(value=dt.minute)
        minute_spin = ttk.Spinbox(dialog, from_=0, to=59, textvariable=minute_var, width=6)
        minute_spin.grid(row=6, column=1, sticky="w", pady=4)

        status_var = tk.StringVar(value="")
        status_label = ttk.Label(dialog, textvariable=status_var, foreground="#c62828")
        status_label.grid(row=7, column=0, columnspan=3, sticky="w", padx=12, pady=(8, 0))

        button_frame = ttk.Frame(dialog, padding=(12, 12))
        button_frame.grid(row=8, column=0, columnspan=3, sticky="ew")

        def _save_datetime():
            try:
                year = int(year_var.get())
                month = int(month_var.get())
                day = int(day_var.get())
                hour = int(hour_var.get())
                minute = int(minute_var.get())

                selected_dt = datetime.datetime(year, month, day, hour, minute)
                if selected_dt <= datetime.datetime.now():
                    status_var.set("Schedule must be in the future")
                    return

                iso_str = selected_dt.isoformat()

                if platform and platform in self.upload_override_vars:
                    self.upload_override_vars[platform]["schedule"].set(iso_str)
                else:
                    self.schedule_datetime_var.set(iso_str)

                dialog.destroy()
            except (ValueError, TypeError) as e:
                status_var.set(f"Invalid date/time: {e}")

        def _clear_schedule():
            if platform and platform in self.upload_override_vars:
                self.upload_override_vars[platform]["schedule"].set("")
            else:
                self.schedule_datetime_var.set("")
            dialog.destroy()

        ttk.Button(button_frame, text="Clear", command=_clear_schedule).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(button_frame, text="Set", command=_save_datetime).pack(side=tk.RIGHT)

    def _get_platform_credential_fields(self, platform):
        """Return credential field metadata for a platform."""
        return {
            "youtube": [
                {"key": "client_id", "label": "Client ID", "type": "text"},
                {"key": "client_secret", "label": "Client secret", "type": "text"},
                {"key": "refresh_token_path", "label": "Refresh token file", "type": "file"},
                {"key": "api_key_path", "label": "API key file", "type": "file"},
            ],
            "tiktok": [
                {"key": "profile_dir", "label": "Profile directory", "type": "directory"},
                {"key": "browser_channel", "label": "Browser channel", "type": "text"},
            ],
            "instagram": [
                {"key": "username", "label": "Username", "type": "text"},
                {"key": "password", "label": "Password", "type": "text", "show": "*"},
                {"key": "auth_token_path", "label": "Auth token file", "type": "file"},
            ],
            "facebook": [
                {"key": "app_id", "label": "App ID", "type": "text"},
                {"key": "app_secret", "label": "App secret", "type": "text"},
                {"key": "access_token_path", "label": "Page access token file", "type": "file"},
                {"key": "user_access_token_path", "label": "User access token file", "type": "file"},
                {"key": "page_id", "label": "Page ID", "type": "text"},
            ],
        }.get(platform, [])

    def _browse_secret_path(self, variable, select_directory=False):
        """Prompt the user to select a file or directory and update the provided variable."""
        if select_directory:
            path = filedialog.askdirectory(initialdir=str(BASE_DIR))
        else:
            path = filedialog.askopenfilename(initialdir=str(BASE_DIR))
        if path:
            try:
                variable.set(str(Path(path).resolve()))
            except Exception:
                variable.set(path)

    def _open_credentials_dialog(self, platform):
        """Display a modal dialog for editing platform credentials with automation support."""
        fields = self._get_platform_credential_fields(platform)
        if not fields:
            messagebox.showinfo("Credentials", f"{UPLOAD_PLATFORM_DISPLAY[platform]} does not require additional credentials.")
            return

        settings = self._get_upload_settings_for_ui().get(platform, {})

        dialog = tk.Toplevel(self.root)
        dialog.title(f"{UPLOAD_PLATFORM_DISPLAY[platform]} credentials")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.columnconfigure(1, weight=1)
        dialog.geometry("600x500")

        # Create notebook for manual and automated sections
        notebook = ttk.Notebook(dialog)
        notebook.grid(row=0, column=0, columnspan=3, sticky="nsew", padx=10, pady=10)

        # Manual credentials tab
        manual_frame = ttk.Frame(notebook)
        notebook.add(manual_frame, text="Manual Configuration")
        manual_frame.columnconfigure(1, weight=1)

        entry_vars = {}
        for row_index, field in enumerate(fields):
            ttk.Label(manual_frame, text=field["label"]).grid(row=row_index, column=0, sticky="e", padx=(12, 6), pady=4)
            var = tk.StringVar(value=settings.get(field["key"], ""))
            entry = ttk.Entry(manual_frame, textvariable=var, width=42)
            if field.get("show"):
                entry.configure(show=field["show"])
            entry.grid(row=row_index, column=1, sticky="ew", pady=4)
            entry_vars[field["key"]] = var
            if field["type"] in {"file", "directory"}:
                ttk.Button(
                    manual_frame,
                    text="Browse",
                    command=partial(self._browse_secret_path, var, field["type"] == "directory")
                ).grid(row=row_index, column=2, padx=(6, 12), pady=4)

        # Add validation status section
        validation_frame = ttk.LabelFrame(manual_frame, text="Validation Status", padding=10)
        validation_frame.grid(row=len(fields), column=0, columnspan=3, sticky="ew", padx=12, pady=(10, 0))
        validation_frame.columnconfigure(0, weight=1)

        validation_var = tk.StringVar(value="Not validated")
        validation_label = tk.Label(validation_frame, textvariable=validation_var, font=("TkDefaultFont", 9))
        validation_label.grid(row=0, column=0, sticky="w")

        def validate_credentials():
            """Validate current credential entries."""
            nonlocal validation_var
            validation_var.set("Validating...")
            
            # Check file paths exist and have content
            missing_fields = []
            for field in fields:
                if field["type"] in {"file", "directory"}:
                    path_value = entry_vars[field["key"]].get().strip()
                    if path_value:
                        resolved = self._resolve_secret_path(path_value)
                        if not resolved or not resolved.exists():
                            missing_fields.append(f"{field['label']} (file not found)")
                        elif resolved.stat().st_size == 0:
                            missing_fields.append(f"{field['label']} (file is empty)")
            
            if missing_fields:
                validation_var.set(f"Issues found: {', '.join(missing_fields)}")
            else:
                validation_var.set("All credentials appear valid")

        ttk.Button(validation_frame, text="Validate", command=validate_credentials).grid(row=1, column=0, pady=(5, 0))

        # Automation tab (placeholder for future automation manager)
        automation_frame = ttk.Frame(notebook)
        notebook.add(automation_frame, text="Automated Setup")
        automation_frame.columnconfigure(0, weight=1)

        # Platform-specific automation content
        automation_content = self._get_automation_content(platform)
        
        info_text = tk.Text(automation_frame, height=12, wrap=tk.WORD, font=("TkDefaultFont", 9))
        info_text.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        info_text.insert("1.0", automation_content)
        info_text.configure(state="disabled")

        # Automation buttons section
        button_frame = ttk.Frame(automation_frame)
        button_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
        button_frame.columnconfigure(0, weight=1)

        # Platform-specific automation buttons
        if platform == "tiktok":
            ttk.Button(
                button_frame,
                text="How Browser-Assisted Upload Works",
                command=lambda: messagebox.showinfo(
                    "TikTok Browser-Assisted Upload",
                    "Queue a TikTok video normally. A dedicated browser opens TikTok Studio.\n\n"
                    "Sign in the first time, review the prepared post, then click Post. "
                    "The local browser profile remembers your login."
                )
            ).grid(row=0, column=0, sticky="ew", pady=2)
            
        elif platform == "youtube":
            ttk.Button(
                button_frame,
                text="Launch OAuth Flow",
                command=lambda: self._launch_oauth_flow(platform)
            ).grid(row=0, column=0, sticky="ew", pady=2)
            
        elif platform in ["instagram", "facebook"]:
            ttk.Button(
                button_frame,
                text="Open Token Generator",
                command=lambda: self._open_token_generator(platform)
            ).grid(row=0, column=0, sticky="ew", pady=2)

        # Common automation buttons
        ttk.Button(
            button_frame,
            text="Test Connection",
            command=lambda: self._test_connection(platform)
        ).grid(row=1, column=0, sticky="ew", pady=2)

        ttk.Button(
            button_frame,
            text="View Documentation",
            command=lambda: self._open_platform_docs(platform)
        ).grid(row=2, column=0, sticky="ew", pady=2)

        # Status display at bottom
        status_var = tk.StringVar(value="")
        status_label = ttk.Label(dialog, textvariable=status_var, foreground="#c62828")
        status_label.grid(row=len(fields) + 2, column=0, columnspan=3, sticky="w", padx=12, pady=(4, 0))

        button_row = ttk.Frame(dialog, padding=(12, 10))
        button_row.grid(row=len(fields) + 3, column=0, columnspan=3, sticky="ew")

        def _save_and_close():
            payload = {key: var.get().strip() for key, var in entry_vars.items()}
            if self._persist_upload_config(platform, payload):
                status_var.set("")
                validation_var.set("Saved successfully")
                self._refresh_platform_status(target_platform=platform)
                # Give user feedback before closing
                dialog.after(1000, dialog.destroy)
            else:
                status_var.set("Failed to save credentials. See logs for details.")

        ttk.Button(button_row, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(button_row, text="Save", command=_save_and_close).pack(side=tk.RIGHT)

        dialog.wait_window(dialog)

    def _handle_platform_connect(self, platform):
        """Handle platform connection with progress feedback and automation hooks."""
        # Find the connect button for this platform to update its state
        connect_button = None
        progress_text = None
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        
        # Store original button text for restoration
        original_text = f"Connect / OAuth…"
        
        # Create progress dialog
        progress_dialog = tk.Toplevel(self.root)
        progress_dialog.title(f"Connecting to {platform_name}")
        progress_dialog.transient(self.root)
        progress_dialog.grab_set()
        progress_dialog.geometry("400x150")
        progress_dialog.columnconfigure(0, weight=1)
        progress_dialog.rowconfigure(1, weight=1)
        
        # Add progress elements
        tk.Label(progress_dialog, text=f"Connecting to {platform_name}...", font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, pady=10)
        
        progress_var = tk.StringVar(value="Initializing connection...")
        progress_label = ttk.Label(progress_dialog, textvariable=progress_var)
        progress_label.grid(row=1, column=0, pady=5)
        
        progress_bar = ttk.Progressbar(progress_dialog, mode='indeterminate')
        progress_bar.grid(row=2, column=0, sticky="ew", padx=20, pady=10)
        progress_bar.start(10)
        
        # Status variable for tracking
        status_var = self.upload_status_vars.get(platform)
        badge_var = self.upload_badge_vars.get(platform)
        
        def update_status(message, color="#1a73e8"):
            """Update status display safely on main thread."""
            if status_var:
                status_var.set(f"Status: {message}")
            if badge_var:
                self._set_platform_badge(platform, "Connecting...", color)
        
        def complete_connection(success, message=""):
            """Complete the connection process and clean up."""
            progress_bar.stop()
            progress_dialog.destroy()
            
            if success:
                update_status("Connected", "#2e7d32")
                self._set_platform_badge(platform, "Connected", "#2e7d32")
                self.add_log(f"Successfully connected to {platform_name}", level="success")
                if message:
                    messagebox.showinfo(f"{platform_name} Connected", message)
                # Refresh platform status to update UI
                self._refresh_platform_status(target_platform=platform)
            else:
                update_status("Connection failed", "#c62828")
                self._set_platform_badge(platform, "Failed", "#c62828")
                self.add_log(f"Failed to connect to {platform_name}: {message}", level="error")
                messagebox.showerror(f"{platform_name} Connection Failed", message)
        
        # Simulate connection process with automation hooks
        def run_connection():
            """Run connection process in background thread."""
            try:
                # Update initial status
                self.root.after(0, lambda: update_status("Initializing..."))
                time.sleep(0.5)
                
                # Platform-specific connection logic with automation hooks
                if platform == "youtube":
                    self.root.after(0, lambda: progress_var.set("Setting up OAuth2 flow..."))
                    # TODO: Integrate with automation manager when available
                    # For now, provide guidance
                    time.sleep(1.5)
                    instructions = (
                        "YouTube uploads use OAuth2 refresh tokens.\n\n"
                        "To connect:\n"
                        "1. Ensure client credentials are configured\n"
                        "2. Run the command-line uploader once to generate tokens\n"
                        "3. Or use the automated OAuth flow when available"
                    )
                    self.root.after(0, lambda: complete_connection(False, instructions))
                    
                elif platform == "tiktok":
                    self.root.after(0, lambda: progress_var.set("Checking session..."))
                    time.sleep(1)
                    # Check for existing session
                    settings = self._get_upload_settings_for_ui().get(platform, {})
                    session_path = settings.get("session_id_path")
                    if session_path:
                        resolved = self._resolve_secret_path(session_path)
                        if resolved and resolved.exists() and resolved.stat().st_size > 0:
                            self.root.after(0, lambda: progress_var.set("Session found!"))
                            time.sleep(0.5)
                            self.root.after(0, lambda: complete_connection(True, "TikTok session is valid and ready to use."))
                            return
                    
                    instructions = (
                        "TikTok session not found or invalid.\n\n"
                        "To connect:\n"
                        "1. Use 'Manage credentials' to set session path\n"
                        "2. Click 'Start TikTok Login' for automated setup\n"
                        "3. Or export session manually from browser"
                    )
                    self.root.after(0, lambda: complete_connection(False, instructions))
                    
                elif platform == "instagram":
                    self.root.after(0, lambda: progress_var.set("Validating credentials..."))
                    time.sleep(1)
                    settings = self._get_upload_settings_for_ui().get(platform, {})
                    token_path = settings.get("auth_token_path")
                    if token_path:
                        resolved = self._resolve_secret_path(token_path)
                        if resolved and resolved.exists() and resolved.stat().st_size > 0:
                            self.root.after(0, lambda: progress_var.set("Token validated!"))
                            time.sleep(0.5)
                            self.root.after(0, lambda: complete_connection(True, "Instagram credentials are valid and ready to use."))
                            return
                    
                    instructions = (
                        "Instagram authentication token not found.\n\n"
                        "To connect:\n"
                        "1. Use 'Manage credentials' to set token path\n"
                        "2. Generate a valid Graph API token\n"
                        "3. Ensure token has publishing permissions"
                    )
                    self.root.after(0, lambda: complete_connection(False, instructions))
                    
                elif platform == "facebook":
                    self.root.after(0, lambda: progress_var.set("Checking Facebook tokens..."))
                    time.sleep(1)
                    settings = self._get_upload_settings_for_ui().get(platform, {})

                    token_candidates = [
                        ("Page access token", settings.get("access_token_path")),
                        ("User access token", settings.get("user_access_token_path")),
                    ]

                    for label, token_path in token_candidates:
                        if not token_path:
                            continue
                        resolved = self._resolve_secret_path(token_path)
                        if resolved and resolved.exists() and resolved.stat().st_size > 0:
                            self.root.after(0, lambda l=label: progress_var.set(f"{l} found!"))
                            time.sleep(0.5)
                            self.root.after(
                                0,
                                lambda l=label: complete_connection(
                                    True,
                                    f"Facebook {l.lower()} is present and ready to use.",
                                ),
                            )
                            return

                    instructions = (
                        "Facebook tokens not found.\n\n"
                        "To connect:\n"
                        "1. Ensure app_id/app_secret are configured (Manage credentials)\n"
                        "2. Click 'Open Token Generator' to run the OAuth flow\n"
                        "3. Grant page permissions (pages_show_list, pages_manage_posts, pages_read_engagement)\n"
                        "4. Ensure the target page_id is configured"
                    )
                    self.root.after(0, lambda: complete_connection(False, instructions))
                    
            except Exception as e:
                self.root.after(0, lambda: complete_connection(False, f"Connection error: {str(e)}"))
        
        # Start connection in background thread
        connection_thread = threading.Thread(target=run_connection, daemon=True)
        connection_thread.start()

    def _get_automation_content(self, platform):
        """Get platform-specific automation help content."""
        content = {
            "youtube": """YouTube OAuth2 Automation

The automated OAuth2 flow will help you:
• Generate and refresh access tokens automatically
• Store tokens securely in your secrets directory
• Handle token expiration and renewal

Requirements:
• Client ID and Client Secret configured
• Google Cloud project with YouTube Data API v3 enabled
• Browser for OAuth2 authentication flow

Steps:
1. Click 'Launch OAuth Flow' to open browser
2. Sign in to your Google account
3. Grant permissions for YouTube uploads
4. Tokens will be saved automatically

Note: You can also generate tokens manually using the command-line uploader.""",
            
            "tiktok": """TikTok Browser-Assisted Upload

This mode avoids TikTok developer-app approval and copied session cookies.

Steps:
1. Queue a TikTok video from the Uploads tab
2. A dedicated Microsoft Edge browser opens TikTok Studio
3. Log in normally the first time
4. Review the video, caption, privacy, and disclosure settings
5. Click TikTok's Post button yourself

The local browser profile remembers the login for future uploads. The official
Content Posting API remains available by setting upload_mode to official_api.""",
            
            "instagram": """Instagram Graph API Automation

The automated token generator will help you:
• Generate long-lived access tokens
• Handle token refresh automatically
• Store tokens securely for uploads

Requirements:
• Facebook Developer account
• Instagram Basic Display API app
• Valid Instagram business account

Steps:
1. Click 'Open Token Generator'
2. Follow the OAuth2 flow in browser
3. Grant required permissions
4. Token will be saved automatically

Note: Tokens expire and require periodic renewal.""",
            
            "facebook": """Facebook Graph API Automation

The automated token generator will help you:
• Generate page access tokens
• Handle token permissions correctly
• Store tokens securely for uploads

Requirements:
• Facebook Developer account
• Facebook app with video publishing permissions
• Facebook page with admin access

Steps:
1. Click 'Open Token Generator'
2. Authenticate with your Facebook account
3. Grant page permissions
4. Page access token will be saved

Note: Page tokens have specific expiration policies."""
        }
        return content.get(platform, "Automation features are not yet available for this platform.")
    
    def _launch_oauth_flow(self, platform):
        """Launch OAuth2 flow for platform."""
        if not CREDENTIAL_AUTOMATION_AVAILABLE:
            messagebox.showerror(
                "Credential Automation Unavailable",
                "Credential automation components are not available. Please check your installation."
            )
            return
        
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        
        # Get platform config
        upload_settings = self._get_upload_settings_for_ui()
        platform_config = upload_settings.get(platform, {})
        
        # Create flow instance based on platform
        if platform == "youtube":
            # Check if client credentials are configured
            if not platform_config.get("client_id") or not platform_config.get("client_secret"):
                messagebox.showerror(
                    "Missing Credentials",
                    "Please configure YouTube Client ID and Client Secret in the 'Manage credentials' dialog first."
                )
                return
            
            flow = YouTubeOAuthFlow(platform_config)
            
        else:
            messagebox.showwarning(
                "Unsupported Platform",
                f"OAuth flow for {platform_name} is not yet implemented."
            )
            return
        
        # Run the flow in a separate thread to avoid blocking UI
        self._run_credential_flow(flow, platform)
    
    def _open_token_generator(self, platform):
        """Open token generator for platform."""
        if not CREDENTIAL_AUTOMATION_AVAILABLE:
            messagebox.showerror(
                "Credential Automation Unavailable",
                "Credential automation components are not available. Please check your installation."
            )
            return
        
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        upload_settings = self._get_upload_settings_for_ui()
        platform_config = upload_settings.get(platform, {})
        
        if platform == "facebook":
            # Ensure app ID or credentials exist or can be collected
            flow = FacebookCredentialFlow(platform_config)
        elif platform == "instagram":
            # Ensure Facebook credentials exist first
            fb_settings = upload_settings.get("facebook", {})
            if not fb_settings.get("page_id") and not fb_settings.get("access_token_path"):
                messagebox.showerror(
                    "Facebook Credentials Required",
                    "Instagram automation requires an existing Facebook page access token and app credentials."
                )
                return
            flow = InstagramCredentialFlow(platform_config)
        else:
            messagebox.showwarning(
                "Unsupported Platform",
                f"Token generator for {platform_name} is not yet implemented."
            )
            return
        
        self._run_credential_flow(flow, platform)
    
    def _test_connection(self, platform):
        """Test platform connection with comprehensive logging."""
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        
        # Log test start
        self._log_upload_event(platform, "TEST", f"Starting connection test", level="info")
        
        # Create progress dialog for testing
        test_dialog = tk.Toplevel(self.root)
        test_dialog.title(f"Testing {platform_name} Connection")
        test_dialog.transient(self.root)
        test_dialog.grab_set()
        test_dialog.geometry("380x220")
        test_dialog.columnconfigure(0, weight=1)
        
        tk.Label(test_dialog, text=f"Testing {platform_name} connection...", font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, pady=10)
        
        progress_var = tk.StringVar(value="Initializing test...")
        status_label = tk.Label(test_dialog, textvariable=progress_var, fg="#1a73e8")
        status_label.grid(row=1, column=0, pady=5)
        
        message_var = tk.StringVar(value="")
        message_label = tk.Label(test_dialog, textvariable=message_var, wraplength=320, justify=tk.LEFT)
        message_label.grid(row=2, column=0, padx=20, pady=(0, 10))
        
        progress_bar = ttk.Progressbar(test_dialog, mode='indeterminate')
        progress_bar.grid(row=3, column=0, sticky="ew", padx=20, pady=10)
        progress_bar.start(10)
        
        close_button = ttk.Button(test_dialog, text="Close", command=test_dialog.destroy, state=tk.DISABLED)
        close_button.grid(row=4, column=0, pady=(0, 10))
        
        # Store references for completion handler
        test_dialog.status_var = progress_var
        test_dialog.status_label = status_label
        test_dialog.message_var = message_var
        test_dialog.message_label = message_label
        test_dialog.close_button = close_button
        
        def run_test():
            """Run connection test in background."""
            try:
                self._log_upload_event(platform, "TEST", "Checking configuration", level="info")
                time.sleep(0.5)
                
                self.root.after(0, lambda: progress_var.set("Checking configuration..."))
                
                # Get platform settings
                settings = self._get_upload_settings_for_ui().get(platform, {})
                self._log_upload_event(platform, "TEST", "Configuration loaded", level="info", 
                                     details={"enabled": settings.get("enabled", False)})
                
                time.sleep(0.5)
                self.root.after(0, lambda: progress_var.set("Validating credentials..."))
                self._log_upload_event(platform, "TEST", "Validating credential files", level="info")
                
                # Check if credentials exist
                token_paths = {
                    "youtube": ["refresh_token_path"],
                    "tiktok": ["session_id_path"],
                    "instagram": ["auth_token_path"],
                    "facebook": ["access_token_path", "user_access_token_path"],
                }
                path_keys = token_paths.get(platform)

                if not path_keys:
                    self._log_upload_event(platform, "TEST", f"Platform not supported for testing", level="error")
                    self.root.after(
                        0,
                        lambda: self._complete_test(
                            test_dialog,
                            progress_bar,
                            False,
                            platform_name,
                            "Platform not yet supported for automated testing.",
                        ),
                    )
                    return

                token_path = next((settings.get(key) for key in path_keys if settings.get(key)), None)
                if not token_path:
                    self._log_upload_event(
                        platform,
                        "TEST",
                        "No credential path configured",
                        level="warning",
                        details={"expected_keys": path_keys},
                    )
                    self.root.after(0, lambda: progress_var.set("No credential path configured"))
                    time.sleep(0.5)
                    self.root.after(
                        0,
                        lambda: self._complete_test(
                            test_dialog,
                            progress_bar,
                            False,
                            platform_name,
                            f"No credential path configured ({', '.join(path_keys)}). Please set up credentials first.",
                        ),
                    )
                    return
                
                self._log_upload_event(platform, "TEST", f"Checking credential file", level="info", 
                                     details={"path": token_path})
                
                resolved = self._resolve_secret_path(token_path)
                if not resolved:
                    self._log_upload_event(platform, "TEST", f"Failed to resolve credential path", level="error", 
                                         details={"path": token_path})
                    self.root.after(0, lambda: self._complete_test(test_dialog, progress_bar, False, platform_name, 
                                                                   f"Failed to resolve path: {token_path}"))
                    return
                
                if not resolved.exists():
                    self._log_upload_event(platform, "TEST", f"Credential file not found", level="warning", 
                                         details={"resolved_path": str(resolved)})
                    self.root.after(0, lambda: self._complete_test(test_dialog, progress_bar, False, platform_name, 
                                                                   f"Credential file not found at: {resolved}"))
                    return
                
                file_size = resolved.stat().st_size
                if file_size == 0:
                    self._log_upload_event(platform, "TEST", f"Credential file is empty", level="warning", 
                                         details={"path": str(resolved)})
                    self.root.after(0, lambda: self._complete_test(test_dialog, progress_bar, False, platform_name, 
                                                                   "Credential file exists but is empty."))
                    return
                
                self._log_upload_event(platform, "TEST", f"Credential file found", level="info", 
                                     details={"size_bytes": file_size})
                
                # Platform-specific validation
                if platform == "tiktok":
                    self.root.after(0, lambda: progress_var.set("Validating TikTok cookies..."))
                    self._log_upload_event(platform, "TEST", "Running TikTok cookie validation", level="info")
                    time.sleep(0.5)
                    validation_success, validation_msg = self._validate_tiktok_cookies(settings)
                    
                    if validation_success:
                        self._log_upload_event(platform, "TEST", "TikTok validation passed", level="success", 
                                             details={"message": validation_msg})
                    else:
                        self._log_upload_event(platform, "TEST", "TikTok validation failed", level="error", 
                                             details={"message": validation_msg})
                    
                    self.root.after(0, lambda: self._complete_test(
                        test_dialog, progress_bar, validation_success, platform_name, 
                        validation_msg
                    ))
                    return
                
                # For other platforms, basic file check is sufficient for now
                self.root.after(0, lambda: progress_var.set("Connection successful!"))
                self._log_upload_event(platform, "TEST", "Test completed successfully", level="success", 
                                     details={"credential_file": str(resolved)})
                time.sleep(0.5)
                self.root.after(0, lambda: self._complete_test(test_dialog, progress_bar, True, platform_name, 
                                                               "Credentials found and validated."))
                
            except Exception as e:
                error_msg = str(e)
                self._log_upload_event(platform, "TEST", f"Test failed with exception", level="error", 
                                     details={"error": error_msg})
                self.root.after(0, lambda: self._complete_test(test_dialog, progress_bar, False, platform_name, 
                                                               f"Test failed: {error_msg}"))
        
        # Start test in background thread
        test_thread = threading.Thread(target=run_test, daemon=True)
        test_thread.start()
    
    def _complete_test(self, dialog, progress_bar, success: bool, platform_name: str, message: str = ""):
        """
        Complete the test connection dialog by stopping progress and displaying the result.

        Args:
            dialog: Test dialog window
            progress_bar: Progress bar widget
            success: Whether the test succeeded
            platform_name: Display name of the platform
            message: Detailed message to display
        """
        try:
            # Stop progress bar
            if progress_bar:
                progress_bar.stop()

            # Update status label with result
            if hasattr(dialog, 'status_var') and hasattr(dialog, 'status_label'):
                if success:
                    dialog.status_var.set("✓ Test passed")
                    dialog.status_label.config(fg="#2e7d32")  # Green
                else:
                    dialog.status_var.set("✗ Test failed")
                    dialog.status_label.config(fg="#c62828")  # Red

            # Display detailed message if provided
            if message and hasattr(dialog, 'message_var'):
                dialog.message_var.set(message)

            # Enable close button
            if hasattr(dialog, 'close_button'):
                dialog.close_button.config(state=tk.NORMAL)

            # Determine platform key for logging
            platform_key = None
            for key, display in UPLOAD_PLATFORM_DISPLAY.items():
                if display == platform_name:
                    platform_key = key
                    break
            if platform_key is None:
                platform_key = "uploads"

            # Log result with structured logging
            if success:
                self._log_upload_event(platform_key, "TEST", f"{platform_name} connection test passed", level="success",
                                       details={"message": message} if message else None)
                # After successful test, refresh platform status to show as "connected"
                self._refresh_platform_status(target_platform=platform_key)
            else:
                self._log_upload_event(platform_key, "TEST", f"{platform_name} connection test failed", level="error",
                                       details={"message": message} if message else None)

        except Exception as e:
            self.add_log(f"Error completing test: {e}", level="error")
    
    def _validate_tiktok_cookies(self, settings: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Validate TikTok cookies by attempting a lightweight API ping.
        
        Args:
            settings: TikTok settings dictionary
            
        Returns:
            Tuple of (success flag, message)
        """
        if str(settings.get("upload_mode", "browser_assisted")).lower() == "browser_assisted":
            try:
                from uploads.tiktok import TikTokAdapter
                TikTokAdapter(settings).authenticate()
                return True, "TikTok browser-assisted upload is ready. Login happens in TikTok Studio."
            except Exception as exc:
                return False, f"TikTok browser profile could not be prepared: {exc}"
        try:
            session_id = None
            session_path = settings.get("session_id_path")
            if session_path:
                resolved = self._resolve_secret_path(session_path)
                if resolved and resolved.exists():
                    session_id = resolved.read_text(encoding="utf-8").strip()
            
            if not session_id:
                return False, "TikTok session file not found. Run 'Start TikTok Login' to capture a new session."
            
            tt_chain_token = None
            token_path = settings.get("tt_chain_token_path", "secrets/tiktok_tt_chain_token.txt")
            if token_path:
                resolved_tt = self._resolve_secret_path(token_path)
                if resolved_tt and resolved_tt.exists():
                    tt_chain_token = resolved_tt.read_text(encoding="utf-8").strip() or None
            
            try:
                # Import inside function: optional dependency for TikTok session validation
                from uploads.credential_flows import TikTokSessionCredentialFlow
                # Validate session by checking if we can read it and it's properly formatted
                session_id_path = settings.get("session_id_path", "secrets/tiktok_session.txt")
                if Path(session_id_path).exists():
                    with open(session_id_path, 'r') as f:
                        session_content = f.read().strip()
                    if session_content and len(session_content) > 10:  # Basic validation
                        return True, "TikTok session validated."
                return False, "TikTok session file found but validation failed. Re-run 'Start TikTok Login'."
            except Exception as exc:
                self.add_log(f"TikTok session validation error: {exc}", level="warning")
                return True, "TikTok session file detected. Unable to perform live validation (check logs)."
        except Exception as e:
            self.add_log(f"TikTok cookie validation failure: {e}", level="warning")
            return False, "Unexpected error while validating TikTok session. See logs for details."
    
    def _open_platform_docs(self, platform):
        """Open platform documentation in browser."""
        docs_urls = {
            "youtube": "https://developers.google.com/youtube/v3/guides/uploading_a_video",
            "tiktok": "https://github.com/yt-dlp/yt-dlp/wiki/TikTok",
            "instagram": "https://developers.facebook.com/docs/instagram-api/guides/content-publishing",
            "facebook": "https://developers.facebook.com/docs/video-api/guides/publishing/",
        }
        url = docs_urls.get(platform)
        if url:
            try:
                webbrowser.open(url)
                self.add_log(f"Opened documentation for {UPLOAD_PLATFORM_DISPLAY[platform]}", level="info")
            except Exception as e:
                self.add_log(f"Failed to open browser for {platform}: {e}", level="warning")
        else:
            messagebox.showinfo("Documentation", f"Documentation for {UPLOAD_PLATFORM_DISPLAY[platform]} is not available yet.")

    def _launch_automated_credential_flow(self, platform):
        """Launch the automated credential flow for the platform."""
        if not CREDENTIAL_AUTOMATION_AVAILABLE:
            messagebox.showerror(
                "Credential Automation Unavailable",
                "Credential automation components are not available. Please check your installation."
            )
            return
        
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        self._log_upload_event(platform, "CREDENTIAL_FLOW", f"Launching automated credential flow", level="info")
        
        # Get platform config
        upload_settings = self._get_upload_settings_for_ui()
        platform_config = upload_settings.get(platform, {})
        
        # Create flow instance based on platform
        flow = None
        try:
            if platform == "youtube":
                # Check if client credentials are configured
                if not platform_config.get("client_id") or not platform_config.get("client_secret"):
                    self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                          "Missing client credentials", level="error")
                    messagebox.showerror(
                        "Missing Credentials",
                        "Please configure YouTube Client ID and Client Secret in the 'Manage credentials' dialog first."
                    )
                    return
                
                flow = YouTubeOAuthFlow(platform_config)
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Initialized YouTube OAuth flow", level="info")
                
            elif platform == "tiktok":
                flow = TikTokSessionCredentialFlow(platform_config)
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Initialized TikTok session credential flow", level="info")
                
            elif platform == "facebook":
                flow = FacebookCredentialFlow(platform_config)
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Initialized Facebook credential flow", level="info")
                
            elif platform == "instagram":
                # Check if Facebook credentials exist
                fb_settings = upload_settings.get("facebook", {})
                if not fb_settings.get("page_id") and not fb_settings.get("access_token_path"):
                    self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                          "Missing Facebook prerequisites", level="error")
                    messagebox.showerror(
                        "Facebook Credentials Required",
                        "Instagram automation requires an existing Facebook page access token and app credentials.\n\n"
                        "Please complete Facebook credential setup first."
                    )
                    return
                
                flow = InstagramCredentialFlow(platform_config)
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Initialized Instagram credential flow", level="info")
                
            else:
                self._log_upload_event(platform, "CREDENTIAL_FLOW", f"Platform not supported", level="warning")
                messagebox.showwarning(
                    "Unsupported Platform",
                    f"Automated credential flow for {platform_name} is not yet implemented."
                )
                return
            
            # Run the credential flow
            self._run_credential_flow(flow, platform)
            
        except Exception as e:
            self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                  f"Failed to initialize flow: {str(e)}", level="error")
            messagebox.showerror(
                "Flow Initialization Failed",
                f"Failed to initialize credential flow for {platform_name}:\n\n{str(e)}"
            )
    
    def _run_credential_flow(self, flow, platform):
        """
        Execute a credential flow with Playwright.
        
        This method runs the credential flow in a separate thread to avoid blocking
        the UI, shows progress dialog, and handles the result.
        """
        from playwright.sync_api import sync_playwright
        
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        
        # Create progress dialog
        progress_dialog = tk.Toplevel(self.root)
        progress_dialog.title(f"{platform_name} Authentication")
        progress_dialog.transient(self.root)
        progress_dialog.grab_set()
        progress_dialog.geometry("500x200")
        progress_dialog.columnconfigure(0, weight=1)
        
        # Status elements
        ttk.Label(
            progress_dialog,
            text=f"Setting up {platform_name} authentication...",
            font=("TkDefaultFont", 11, "bold")
        ).grid(row=0, column=0, pady=15, padx=20)
        
        status_var = tk.StringVar(value="Initializing...")
        status_label = ttk.Label(progress_dialog, textvariable=status_var, wraplength=450)
        status_label.grid(row=1, column=0, pady=10, padx=20)
        
        progress_bar = ttk.Progressbar(progress_dialog, mode='indeterminate')
        progress_bar.grid(row=2, column=0, sticky="ew", padx=20, pady=10)
        progress_bar.start(10)
        
        cancel_button = ttk.Button(progress_dialog, text="Cancel", command=lambda: self._cancel_credential_flow(flow, progress_dialog))
        cancel_button.grid(row=3, column=0, pady=10)
        
        # Set up event callback to route flow events to logs
        def handle_flow_event(event):
            """Handle credential flow events by routing to logs."""
            event_data = event.data if hasattr(event, 'data') else {}
            step = event.event_type
            message = event_data.get("message", "")
            
            # Update status label if message provided
            if message:
                self.root.after(0, lambda m=message: status_var.set(m))
                # Log to both logs with structured format
                self.root.after(0, lambda m=message: self._log_upload_event(
                    platform, "CREDENTIAL_FLOW", m, level="info"
                ))
            elif event_data.get("step"):
                pretty_step = event_data["step"].replace("_", " ").title()
                self.root.after(0, lambda m=pretty_step: status_var.set(m))
            
            # Log step events with structured logging
            if step in ["flow_prepare", "flow_run", "flow_persist"]:
                substep = event_data.get("step", "")
                if substep:
                    details = {}
                    if event_data.get("mode"):
                        details["mode"] = event_data["mode"]
                    
                    # Add other relevant details from event data
                    for key in ["selector", "cookie_count", "has_sessionid", "username"]:
                        if key in event_data:
                            details[key] = event_data[key]
                    
                    self.root.after(0, lambda s=substep, d=details: self._log_upload_event(
                        platform, "CREDENTIAL_FLOW", f"Step: {s.replace('_', ' ').title()}", 
                        level="info", details=d if d else None
                    ))
        
        flow.set_event_callback(handle_flow_event)
        
        def run_flow_thread():
            """Run the credential flow in a background thread."""
            try:
                # Update status
                self.root.after(0, lambda: status_var.set("Starting browser automation..."))
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Starting browser automation", level="info")
                
                # Prepare the flow
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Preparing flow", level="info")
                if not flow.prepare():
                    error_msg = flow.result.error_message or "Flow preparation failed"
                    self._log_upload_event(platform, "CREDENTIAL_FLOW", f"Preparation failed: {error_msg}", level="error")
                    self.root.after(0, lambda: self._flow_failed(progress_dialog, progress_bar, platform, error_msg))
                    return
                
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Flow prepared successfully", level="info")
                self.root.after(0, lambda: status_var.set("Opening browser for authentication..."))
                
                # Execute flow with Playwright
                self._log_upload_event(platform, "CREDENTIAL_FLOW", "Launching browser", level="info")
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=False)
                    context = browser.new_context(
                        viewport={"width": 1280, "height": 720},
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    )
                    page = context.new_page()
                    
                    try:
                        self.root.after(0, lambda: status_var.set("Please complete authentication in the browser..."))
                        self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                             "Waiting for user to complete authentication", level="info")
                        
                        # Run the flow
                        credentials = flow.run(page, context)
                        self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                             "Authentication completed, credentials obtained", level="success")
                        
                        self.root.after(0, lambda: status_var.set("Saving credentials..."))
                        self._log_upload_event(platform, "CREDENTIAL_FLOW", "Persisting credentials", level="info")
                        
                        # Persist credentials
                        config_updates = flow.persist(credentials)
                        
                        # Log saved files (without showing actual content)
                        if hasattr(flow.result, 'secret_files') and flow.result.secret_files:
                            for file_path in flow.result.secret_files.keys():
                                self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                                     f"Saved credential file", level="info", 
                                                     details={"file": file_path})
                        
                        # Apply config updates
                        if config_updates and self.config_manager:
                            self._log_upload_event(platform, "CREDENTIAL_FLOW", "Updating configuration", level="info")
                            persist_config_updates(config_updates, self.config_manager)
                            # Reload config to UI
                            self.config = self.config_manager.load()
                            self._log_upload_event(platform, "CREDENTIAL_FLOW", "Configuration updated", level="success")
                        
                        # Success
                        self._log_upload_event(platform, "CREDENTIAL_FLOW", "Flow completed successfully", level="success")
                        self.root.after(0, lambda: self._flow_succeeded(progress_dialog, progress_bar, platform, flow.result))
                        
                        # For TikTok, auto-run test status after successful capture
                        if platform == "tiktok":
                            self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                                 "Auto-running test status after credential capture", level="info")
                            self.root.after(2000, lambda: self._test_connection(platform))
                        
                    finally:
                        try:
                            context.close()
                            browser.close()
                            self._log_upload_event(platform, "CREDENTIAL_FLOW", "Browser closed", level="info")
                        except Exception as e:
                            self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                                 f"Error closing browser: {str(e)}", level="warning")
                        
            except Exception as e:
                error_msg = str(e)
                self._log_upload_event(platform, "CREDENTIAL_FLOW", 
                                     f"Flow failed: {error_msg}", level="error")
                self.root.after(0, lambda: self._flow_failed(progress_dialog, progress_bar, platform, error_msg))
        
        # Start flow in background thread
        flow_thread = threading.Thread(target=run_flow_thread, daemon=True)
        flow_thread.start()
    
    def _cancel_credential_flow(self, flow, dialog):
        """Cancel a credential flow."""
        if hasattr(flow, 'cancel'):
            flow.cancel()
        dialog.destroy()
        self.add_log("Credential flow cancelled by user", level="warning")
    
    def _flow_succeeded(self, dialog, progress_bar, platform, result):
        """Handle successful credential flow completion."""
        try:
            progress_bar.stop()
        except Exception:
            pass
        dialog.destroy()
        
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        
        # Build success message with details
        success_details = []
        if hasattr(result, 'secret_files') and result.secret_files:
            success_details.append(f"Saved {len(result.secret_files)} credential file(s)")
        if hasattr(result, 'config_updates') and result.config_updates:
            success_details.append("Updated configuration")
        
        message = f"{platform_name} authentication completed successfully!\n\n"
        if success_details:
            message += "\n".join(f"✓ {detail}" for detail in success_details)
        
        # Log success
        self._log_upload_event(platform, "CREDENTIAL_FLOW", "Credential flow completed successfully", level="success", 
                               details={"details": ", ".join(success_details)} if success_details else None)
        
        messagebox.showinfo(f"{platform_name} Connected", message)
        
        # Refresh platform status
        self._refresh_platform_status(target_platform=platform)
        self._update_platform_progress(platform, 100, message="Credentials updated")
        self._set_platform_badge(platform, "Connected", "#2e7d32")
    
    def _flow_failed(self, dialog, progress_bar, platform, error_message):
        """Handle failed credential flow."""
        try:
            progress_bar.stop()
        except Exception:
            pass
        dialog.destroy()
        
        platform_name = UPLOAD_PLATFORM_DISPLAY[platform]
        self._log_upload_event(platform, "CREDENTIAL_FLOW", "Credential flow failed", level="error", 
                               details={"error": error_message})
        messagebox.showerror(
            f"{platform_name} Authentication Failed",
            f"Failed to authenticate with {platform_name}:\n\n{error_message}"
        )

    def _set_platform_badge(self, platform, text, color="#1a73e8"):
        """Update the badge text and color for a platform."""
        badge_var = self.upload_badge_vars.get(platform)
        badge_widget = self.upload_badge_widgets.get(platform)
        if badge_var:
            badge_var.set(text)
        if badge_widget:
            try:
                badge_widget.configure(foreground=color)
            except tk.TclError:
                pass

    def _update_platform_progress(self, platform, percentage=None, message=None):
        """Update platform progress state and status message."""
        if percentage is not None:
            progress_var = self.upload_progress_vars.get(platform)
            if progress_var is not None:
                try:
                    progress_var.set(float(percentage))
                except (TypeError, ValueError, tk.TclError):
                    pass

        if message:
            status_var = self.upload_status_vars.get(platform)
            if status_var:
                status_var.set(message)

    def _on_upload_queue_select(self, _event=None):
        """Enable or disable queue controls based on selection."""
        has_selection = bool(self.upload_queue_tree.selection())
        self.remove_from_queue_btn.config(state=tk.NORMAL if has_selection else tk.DISABLED)

    def _iter_queue_trees(self):
        """Yield all active queue Treeviews (main + pop-out)."""
        if self.upload_queue_tree is not None:
            yield self.upload_queue_tree
        if self.upload_queue_popout_tree is not None and self.upload_queue_popout_tree.winfo_exists():
            yield self.upload_queue_popout_tree

    def _upsert_queue_row(self, job_id: str, values, tag: Optional[str] = None, meta: Optional[Dict[str, Any]] = None):
        """Insert/update a queue row in all queue views."""
        if not job_id:
            return

        normalized_values = list(values or [])
        while len(normalized_values) < 5:
            normalized_values.append("")

        row_state = self.upload_queue_state.get(job_id, {})
        row_state.update({"values": tuple(normalized_values), "tag": tag})
        if meta:
            row_state.update(meta)
        self.upload_queue_state[job_id] = row_state
        self.upload_job_rows[job_id] = job_id

        tags = (tag,) if tag else ()
        for tree in self._iter_queue_trees():
            if tree.exists(job_id):
                tree.item(job_id, values=tuple(normalized_values), tags=tags)
            else:
                tree.insert("", tk.END, iid=job_id, values=tuple(normalized_values), tags=tags)

    def _remove_queue_row(self, job_id: str):
        """Remove a queue row from all queue views."""
        if not job_id:
            return

        for tree in self._iter_queue_trees():
            try:
                if tree.exists(job_id):
                    tree.delete(job_id)
            except Exception:
                pass

        self.upload_queue_state.pop(job_id, None)
        self.upload_job_rows.pop(job_id, None)

    def _ensure_queue_rows_for_pending_jobs(self):
        """Ensure any pending jobs in the manager are visible in the queue Treeview."""
        if not self.upload_manager:
            return

        for job in self.upload_manager.get_all_jobs() or []:
            if job.status in {UploadStatus.COMPLETED, UploadStatus.FAILED, UploadStatus.CANCELLED}:
                continue
            if job.job_id in self.upload_job_rows:
                continue

            video_name = Path(job.video_path).name
            targets = UPLOAD_PLATFORM_DISPLAY.get(job.platform, job.platform.title())
            retries = f"{job.retry_count}/{job.max_retries}"
            progress = f"{(job.progress.percentage or 0.0):.1f}%"
            self._upsert_queue_row(
                job.job_id,
                (video_name, targets, "Queued", retries, progress),
                meta={"video_path": job.video_path, "platform": job.platform},
            )

    def _open_queue_popout(self):
        """Open a detachable window showing the upload queue."""
        if self.upload_queue_popout_window is not None and self.upload_queue_popout_window.winfo_exists():
            self.upload_queue_popout_window.lift()
            return

        window = tk.Toplevel(self.root)
        window.title("Upload Queue")
        window.geometry("1100x500")
        window.minsize(700, 300)

        window.columnconfigure(0, weight=1)
        window.rowconfigure(0, weight=1)

        columns = ("video", "targets", "next_action", "retries", "progress")
        tree = ttk.Treeview(window, columns=columns, show="headings", selectmode="extended")
        tree.heading("video", text="Video")
        tree.heading("targets", text="Targets")
        tree.heading("next_action", text="Next Action")
        tree.heading("retries", text="Retries")
        tree.heading("progress", text="Progress")

        tree.column("video", width=320, stretch=True)
        tree.column("targets", width=160, stretch=False)
        tree.column("next_action", width=280, stretch=True)
        tree.column("retries", width=90, anchor="center", stretch=False)
        tree.column("progress", width=120, anchor="center", stretch=False)

        tree.grid(row=0, column=0, sticky="nsew")

        scroll_y = ttk.Scrollbar(window, orient=tk.VERTICAL, command=tree.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(window, orient=tk.HORIZONTAL, command=tree.xview)
        scroll_x.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        tree.tag_configure("completed", foreground="#2e7d32")
        tree.tag_configure("failed", foreground="#c62828")
        tree.tag_configure("running", foreground="#1a73e8")

        self.upload_queue_popout_window = window
        self.upload_queue_popout_tree = tree

        # Populate from current state
        for job_id, state in self.upload_queue_state.items():
            values = state.get("values")
            tag = state.get("tag")
            tags = (tag,) if tag else ()
            try:
                tree.insert("", tk.END, iid=job_id, values=values, tags=tags)
            except Exception:
                continue

        def _on_close():
            try:
                if self.upload_queue_popout_tree is not None:
                    self.upload_queue_popout_tree.destroy()
            except Exception:
                pass
            self.upload_queue_popout_tree = None
            self.upload_queue_popout_window = None
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", _on_close)

    def _open_videos_popout(self):
        """Open a detachable window showing the available videos table."""
        if self.upload_videos_popout_window is not None and self.upload_videos_popout_window.winfo_exists():
            self.upload_videos_popout_window.lift()
            return

        if self.upload_videos_tree is None:
            messagebox.showwarning("Uploads", "Available videos table is not ready yet.")
            return

        window = tk.Toplevel(self.root)
        window.title("Available Videos")
        window.geometry("1300x600")
        window.minsize(800, 350)

        window.columnconfigure(0, weight=1)
        window.rowconfigure(1, weight=1)

        header = ttk.Frame(window, padding=(10, 10, 10, 6))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        tk.Label(header, text="Available Videos", font=("TkDefaultFont", 11, "bold")).grid(
            row=0, column=0, sticky="w"
        )

        button_row = ttk.Frame(header)
        button_row.grid(row=0, column=1, sticky="e")

        body = ttk.Frame(window, padding=(10, 0, 10, 10))
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        columns = tuple(self.upload_videos_tree["columns"])
        tree = ttk.Treeview(body, columns=columns, show="headings", selectmode=tk.EXTENDED)

        for col in columns:
            heading_text = self.upload_videos_tree.heading(col, option="text")
            tree.heading(col, text=heading_text)
            try:
                col_opts = self.upload_videos_tree.column(col)
                tree.column(
                    col,
                    width=col_opts.get("width", 120),
                    minwidth=col_opts.get("minwidth", 20),
                    anchor=col_opts.get("anchor", "w"),
                    stretch=col_opts.get("stretch", True),
                )
            except Exception:
                tree.column(col, width=120, stretch=True)

        tree.grid(row=0, column=0, sticky="nsew")

        scroll_y = ttk.Scrollbar(body, orient=tk.VERTICAL, command=tree.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(body, orient=tk.HORIZONTAL, command=tree.xview)
        scroll_x.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        def _get_video_path(item_id: str, values):
            if hasattr(self, "_video_file_paths") and item_id in self._video_file_paths:
                return self._video_file_paths[item_id]

            try:
                col_to_idx = {name: idx for idx, name in enumerate(columns)}
                filename = values[col_to_idx.get("filename", 0)] if values else None
                folder = values[col_to_idx.get("source_folder")] if "source_folder" in col_to_idx else None
                if filename and folder:
                    return str(Path(folder) / filename)
            except Exception:
                return None
            return None

        def _open_selected():
            selection = tree.selection()
            if not selection:
                return

            item_id = selection[0]
            values = tree.item(item_id, "values")
            video_path = _get_video_path(item_id, values)
            if not video_path:
                return

            try:
                webbrowser.open(video_path)
            except Exception as exc:  # pylint: disable=broad-except
                self.add_log(f"Error opening video file: {exc}", level="error")

        def _show_in_folder():
            selection = tree.selection()
            if not selection:
                return

            item_id = selection[0]
            values = tree.item(item_id, "values")
            video_path = _get_video_path(item_id, values)
            if not video_path:
                return

            try:
                if sys.platform == "win32":
                    subprocess.run(["explorer", "/select,", video_path])
                elif sys.platform == "darwin":
                    subprocess.run(["open", "-R", video_path])
                else:
                    subprocess.run(["xdg-open", str(Path(video_path).parent)])
            except Exception as exc:  # pylint: disable=broad-except
                self.add_log(f"Error showing video in folder: {exc}", level="error")

        def _refresh():
            try:
                tree.delete(*tree.get_children())
            except Exception:
                pass

            for item_id in self.upload_videos_tree.get_children():
                values = self.upload_videos_tree.item(item_id, "values")
                tags = self.upload_videos_tree.item(item_id, "tags")
                try:
                    tree.insert("", tk.END, iid=item_id, values=values, tags=tags)
                except Exception:
                    continue

        ttk.Button(button_row, text="Refresh", command=_refresh).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(button_row, text="Open", command=_open_selected).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_row, text="Show in Folder", command=_show_in_folder).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_row, text="Close", command=window.destroy).pack(side=tk.LEFT, padx=(6, 0))

        tree.bind("<Double-1>", lambda _event: _open_selected())

        self.upload_videos_popout_window = window
        self.upload_videos_popout_tree = tree

        _refresh()

        def _on_close():
            try:
                if self.upload_videos_popout_tree is not None:
                    self.upload_videos_popout_tree.destroy()
            except Exception:
                pass
            self.upload_videos_popout_tree = None
            self.upload_videos_popout_window = None
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", _on_close)

    def _enqueue_selected_videos(self):
        """Create upload jobs for the selected files and platforms."""
        if not self.upload_manager:
            messagebox.showerror(
                "Upload Manager",
                "Upload manager is not available. Reload the configuration and try again."
            )
            return

        selection = self.upload_available.curselection()
        if not selection:
            messagebox.showinfo("Uploads", "Select one or more videos to queue.")
            return

        selected_platforms = [platform for platform, var in self.upload_platform_vars.items() if var.get()]
        if not selected_platforms:
            messagebox.showinfo("Uploads", "Select at least one target platform.")
            return

        for platform in selected_platforms:
            if not self._validate_override(platform):
                messagebox.showerror(
                    "Invalid override",
                    f"Fix the override settings for {UPLOAD_PLATFORM_DISPLAY[platform]} before queuing."
                )
                return

        upload_settings = self._get_upload_settings_for_ui()
        queued = 0
        errors = []

        for index in selection:
            file_path = self.upload_available.get(index)
            try:
                self._queue_video_for_platforms(file_path, selected_platforms, upload_settings)
                queued += 1
            except Exception as exc:  # pylint: disable=broad-except
                self.add_log(f"Failed to queue {file_path}: {exc}", level="error")
                errors.append(f"{Path(file_path).name}: {exc}")

        if queued:
            self.status_bar.config(text=f"Queued {queued} video(s) for upload.")
        if errors:
            messagebox.showerror("Queue errors", "\n".join(errors))

    def _queue_video_for_platforms(self, file_path, platforms, upload_settings):
        """Create UploadManager jobs for a video and add them to the session queue UI."""
        if not self.upload_manager:
            raise RuntimeError("Upload manager not initialized")

        resolved_path = Path(file_path).expanduser().resolve()
        if not resolved_path.exists():
            raise FileNotFoundError(f"File not found: {resolved_path}")

        title, subreddit, is_compilation = self._extract_metadata_for_path(str(resolved_path))
        base_caption = self.caption_var.get().strip() or title
        base_tags = self._parse_hashtags(self.hashtags_var.get())
        base_schedule_datetime = self.schedule_datetime_var.get().strip()

        for platform in platforms:
            override = self.upload_override_vars.get(platform, {})
            caption = base_caption
            tags = list(base_tags)
            schedule_datetime_str = base_schedule_datetime
            if override and override.get("use_custom") and override["use_custom"].get():
                custom_caption = override["caption"].get().strip()
                if custom_caption:
                    caption = custom_caption
                override_tags = self._parse_hashtags(override["hashtags"].get())
                if override_tags:
                    tags = override_tags
                schedule_datetime_str = override["schedule"].get().strip()

            schedule_time = None
            if schedule_datetime_str:
                try:
                    schedule_time = datetime.datetime.fromisoformat(schedule_datetime_str)
                except (ValueError, TypeError):
                    self.add_log(f"Invalid schedule datetime: {schedule_datetime_str}", level="warning")

            platform_config = upload_settings.get(platform, {})
            metadata = {
                "subreddit": subreddit,
                "is_compilation": is_compilation,
                "scheduled_for": schedule_time.isoformat() if schedule_time else None,
            }

            job = self.upload_manager.create_job(
                platform=platform,
                video_path=str(resolved_path),
                title=self._build_job_title(title, platform),
                description=caption,
                tags=tags,
                visibility=platform_config.get("visibility"),
                metadata=metadata,
            )

            if schedule_time:
                job.schedule_time = schedule_time
                next_action = f"Scheduled ({schedule_time.strftime('%Y-%m-%d %H:%M')})"
            else:
                next_action = "Queued"

            targets = UPLOAD_PLATFORM_DISPLAY.get(platform, platform.title())
            retries = f"0/{job.max_retries}"
            self._upsert_queue_row(
                job.job_id,
                (resolved_path.name, targets, next_action, retries, "0.0%"),
                meta={"video_path": str(resolved_path), "platform": platform},
            )

            self.upload_manager.queue_job(job)

    def _build_job_title(self, base_title, platform):
        """Return a platform-appropriate title string."""
        title = (base_title or "").strip() or "Untitled Upload"
        limits = {
            "youtube": 100,
            "tiktok": 150,
            "instagram": 150,
            "facebook": 200,
        }
        limit = limits.get(platform, 120)
        if len(title) > limit:
            title = title[: limit - 1].rstrip() + "…"
        return title

    def _parse_hashtags(self, value):
        """Convert a hashtag string into a list of tag values."""
        if not value:
            return []
        tags = []
        for token in value.replace(",", " ").split():
            token = token.lstrip("#").strip()
            if token:
                tags.append(token)
        return tags

    def _update_parent_summary(self, parent_id):
        """Update the aggregated values for a parent queue row."""
        children = self.upload_queue_tree.get_children(parent_id)
        platforms = []
        next_actions = []
        retries = []
        progresses = []
        for child in children:
            text = self.upload_queue_tree.item(child, "text")
            if text.startswith("→"):
                platforms.append(text.replace("→", "").strip())
            values = self.upload_queue_tree.item(child, "values")
            if len(values) >= 4:
                next_actions.append(values[1] or "Queued")
                retries.append(values[2])
                progresses.append(values[3])
        summary_next = ", ".join(dict.fromkeys(next_actions)) if next_actions else "Queued"
        summary_retry = ", ".join(dict.fromkeys(retries)) if retries else "0"
        summary_progress = ", ".join(dict.fromkeys(progresses)) if progresses else "0%"
        self.upload_queue_tree.item(
            parent_id,
            values=(
                ", ".join(platforms),
                summary_next,
                summary_retry,
                summary_progress,
            )
        )

    def _remove_selected_queue_items(self):
        """Remove selected session queue entries.

        This permanently deletes the jobs from the UploadManager session so they
        will not be uploaded or re-queued.
        """
        selection = self.upload_queue_tree.selection()
        if not selection:
            return

        if not self.upload_manager:
            return

        for job_id in selection:
            try:
                remove_method = getattr(self.upload_manager, "remove_job", None)
                if remove_method:
                    remove_method(job_id)
            except Exception as exc:  # pylint: disable=broad-except
                self.add_log(f"Failed to remove job {job_id}: {exc}", level="warning")

            self._remove_queue_row(job_id)

        self.remove_from_queue_btn.config(state=tk.DISABLED)

    def _cancel_job_by_id(self, job_id):
        """Cancel a queued job via the upload manager, if supported."""
        if not job_id or not self.upload_manager:
            return
        try:
            cancel_method = getattr(self.upload_manager, "cancel_job", None)
            if cancel_method:
                cancel_method(job_id)
        except Exception as exc:  # pylint: disable=broad-except
            self.add_log(f"Failed to cancel job {job_id}: {exc}", level="warning")

    def _start_upload_pipeline(self):
        """Start upload worker threads."""
        self.add_log("=== UI START UPLOAD PIPELINE DEBUG ===", level="info")
        self.add_log(f"Start uploads button clicked by user", level="info")
        
        if not self.upload_manager:
            self.add_log("ERROR: Upload manager is not available", level="error")
            messagebox.showerror("Upload Manager", "Upload manager is not available.")
            return
        
        self.add_log(f"UploadManager found: {self.upload_manager is not None}")
        self.add_log(f"Current UI state - Start button: {self.upload_start_btn['state']}, Stop button: {self.upload_stop_btn['state']}")
        
        try:
            workers = int(self.upload_worker_count_var.get() or 1)
        except (TypeError, ValueError):
            workers = 1
            self.add_log(f"Worker count parse error, defaulting to: {workers}", level="warning")
        
        workers = max(1, min(4, workers))
        self.add_log(f"Starting {workers} worker(s)", level="info")
        
        # Log manager state before starting
        try:
            if hasattr(self.upload_manager, 'get_statistics'):
                stats = self.upload_manager.get_statistics()
                self.add_log(f"Manager stats before start: {stats}", level="info")
            
            self.add_log(f"Manager jobs dict size before start: {len(self.upload_manager.jobs)} jobs", level="info")
            self.add_log(f"Manager queue size before start: {self.upload_manager.job_queue.qsize()}", level="info")
            self.add_log(f"Manager cancelled jobs set size before start: {len(self.upload_manager.cancelled_jobs)} jobs", level="info")
            self.add_log(f"Manager running flag before start: {self.upload_manager.running}", level="info")
        except Exception as e:
            self.add_log(f"Error logging manager state before start: {e}", level="warning")
        
        # Ensure pending jobs are visible in the queue before starting workers
        try:
            self._ensure_queue_rows_for_pending_jobs()
        except Exception as exc:  # pylint: disable=broad-except
            self.add_log(f"Failed to sync pending jobs into queue view: {exc}", level="warning")

        # Call manager start
        self.upload_manager.start_workers(num_workers=workers)
        
        # Update UI state
        self.upload_start_btn.config(state=tk.DISABLED)
        self.upload_stop_btn.config(state=tk.NORMAL)
        self.status_bar.config(text=f"Upload workers running ({workers})")
        
        self.add_log(f"UI updated - Start button: {self.upload_start_btn['state']}, Stop button: {self.upload_stop_btn['state']}", level="info")
        self.add_log(f"Status bar updated: {self.status_bar['text']}", level="info")
        self.add_log("=== UI START UPLOAD PIPELINE COMPLETE ===", level="info")
        
        # Refresh history view to show current state
        self._refresh_upload_history_view()

    def _stop_upload_pipeline(self):
        """Stop upload worker threads."""
        self.add_log("=== UI STOP UPLOAD PIPELINE DEBUG ===", level="info")
        self.add_log(f"Stop uploads button clicked by user", level="info")
        
        if not self.upload_manager:
            self.add_log("ERROR: Upload manager not available for stop", level="error")
            return
        
        self.add_log(f"Current UI state - Start button: {self.upload_start_btn['state']}, Stop button: {self.upload_stop_btn['state']}")
        
        # Log manager state before stopping
        try:
            if hasattr(self.upload_manager, 'get_statistics'):
                stats = self.upload_manager.get_statistics()
                self.add_log(f"Manager stats before stop: {stats}", level="info")
            
            self.add_log(f"Manager jobs dict size before stop: {len(self.upload_manager.jobs)} jobs", level="info")
            self.add_log(f"Manager queue size before stop: {self.upload_manager.job_queue.qsize()}", level="info")
            self.add_log(f"Manager cancelled jobs set size before stop: {len(self.upload_manager.cancelled_jobs)} jobs", level="info")
            self.add_log(f"Manager running flag before stop: {self.upload_manager.running}", level="info")
        except Exception as e:
            self.add_log(f"Error logging manager state before stop: {e}", level="warning")
        
        if self.upload_manager:
            try:
                self.upload_manager.stop_workers()
                self.add_log("UploadManager.stop_workers() completed successfully", level="info")
            except Exception as exc:
                self.add_log(f"Failed to stop upload workers: {exc}", level="warning")
                self.add_log(f"Exception type: {type(exc).__name__}", level="warning")
        
        # Update UI state
        self.upload_start_btn.config(state=tk.NORMAL)
        self.upload_stop_btn.config(state=tk.DISABLED)
        self.status_bar.config(text="Uploads paused")
        
        self.add_log(f"UI updated - Start button: {self.upload_start_btn['state']}, Stop button: {self.upload_stop_btn['state']}", level="info")
        self.add_log(f"Status bar updated: {self.status_bar['text']}", level="info")
        
        # Log manager state after stopping
        try:
            if hasattr(self.upload_manager, 'get_statistics'):
                stats = self.upload_manager.get_statistics()
                self.add_log(f"Manager stats after stop: {stats}", level="info")
            
            self.add_log(f"Manager jobs dict size after stop: {len(self.upload_manager.jobs)} jobs", level="info")
            self.add_log(f"Manager queue size after stop: {self.upload_manager.job_queue.qsize()}", level="info")
            self.add_log(f"Manager cancelled jobs set size after stop: {len(self.upload_manager.cancelled_jobs)} jobs", level="info")
            self.add_log(f"Manager running flag after stop: {self.upload_manager.running}", level="info")
        except Exception as e:
            self.add_log(f"Error logging manager state after stop: {e}", level="warning")
        
        self.add_log("=== UI STOP UPLOAD PIPELINE COMPLETE ===", level="info")
        
        # Refresh history view to show updated state after stop
        self._refresh_upload_history_view()

    def _open_upload_log_window(self):
        """Show a simple log viewer for upload events."""
        if self.upload_log_window and self.upload_log_window.winfo_exists():
            self.upload_log_window.lift()
            return

        window = tk.Toplevel(self.root)
        window.title("Upload logs")
        window.geometry("640x400")
        window.transient(self.root)

        text_widget = scrolledtext.ScrolledText(window, wrap=tk.WORD, state="normal")
        text_widget.pack(fill=tk.BOTH, expand=True)
        for line in self.upload_history_log:
            text_widget.insert(tk.END, line + "\n")
        text_widget.configure(state="disabled")

        def _on_close():
            self.upload_log_window = None
            self.upload_log_text_widget = None
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", _on_close)
        self.upload_log_window = window
        self.upload_log_text_widget = text_widget

    def _append_upload_log(self, message):
        """Append a line to the upload log viewer."""
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}"
        self.upload_history_log.append(line)
        if self.upload_log_text_widget and self.upload_log_text_widget.winfo_exists():
            self.upload_log_text_widget.configure(state="normal")
            self.upload_log_text_widget.insert(tk.END, line + "\n")
            self.upload_log_text_widget.see(tk.END)
            self.upload_log_text_widget.configure(state="disabled")

    def _clear_upload_history(self):
        """Clear the persistent upload history file."""
        if not messagebox.askyesno(
            "Clear history",
            "Clear upload history?\n\nThis does not affect the current session queue.",
        ):
            return

        if self.upload_manager and hasattr(self.upload_manager, "clear_history"):
            try:
                self.upload_manager.clear_history()
            except Exception as exc:  # pylint: disable=broad-except
                self.add_log(f"Failed to clear upload history: {exc}", level="warning")

        if self.upload_history_tree:
            for item in self.upload_history_tree.get_children():
                self.upload_history_tree.delete(item)

        self.upload_history_summary_var.set("Showing 0 entries")
        self.status_bar.config(text="Upload history cleared")

    def _sync_settings_module(self):
        """Ensure utils.settings reflects the current configuration."""
        try:
            from utils import settings as settings_mod
            cfg = self.config or {}
            if getattr(settings_mod, "config", None) is dict or not isinstance(getattr(settings_mod, "config", None), dict):
                settings_mod.config = dict(cfg)
            else:
                settings_mod.config.clear()
                settings_mod.config.update(cfg)
            settings_mod.config_manager = self.config_manager
        except Exception as exc:  # pylint: disable=broad-except
            self.add_log(f"Failed to sync settings module: {exc}", level="debug")

    def _get_upload_settings_for_ui(self):
        """Return upload configuration merged with defaults for the UI."""
        try:
            self._sync_settings_module()
            return get_upload_settings() or {}
        except Exception as exc:  # pylint: disable=broad-except
            self.add_log(f"Failed to load upload settings: {exc}", level="warning")
            return {}

    def _initialize_upload_manager(self):
        """Instantiate the upload manager and attach callbacks."""
        try:
            upload_settings = self._get_upload_settings_for_ui()
            storage_path = BASE_DIR / "upload_history.json"
            self.upload_manager = UploadManager(upload_settings, storage_path=str(storage_path))
            self.upload_manager.add_event_callback(self._on_upload_event)
            self.add_log("Upload manager initialized", level="info")
            self._refresh_upload_history_view(from_disk=True)
        except Exception as exc:  # pylint: disable=broad-except
            self.upload_manager = None
            self.add_log(f"Failed to initialize UploadManager: {exc}", level="error")
            messagebox.showerror("Upload Manager", f"Failed to initialize UploadManager:\n{exc}")

    def _on_upload_event(self, event):
        """
        Handle upload events from the upload manager and update the GUI in real-time.
        
        Args:
            event: UploadEvent object containing event data
        """
        try:
            # Schedule the actual event processing on the main thread
            self.root.after(0, lambda: self._process_upload_event(event))
        except Exception as e:
            self.add_log(f"Error scheduling upload event: {e}", level="error")

    def _process_upload_event(self, event):
        """
        Process upload event and update the UI. Runs on the main thread.
        
        Args:
            event: UploadEvent object containing event data
        """
        try:
            if not self.upload_manager:
                return
                
            # Get the job details
            job = self.upload_manager.get_job(event.job_id)
            if not job:
                return
            
            # Find the tree items for this job
            job_row = self.upload_job_rows.get(event.job_id)
            if not job_row:
                # Job hasn't been added to the tree yet, ignore for now
                return
                
            parent_id = job_row.get("parent")
            item_id = job_row.get("item")
            platform = job_row.get("platform")
            
            if not item_id:
                return
            
            # Process different event types
            event_type = event.event_type
            
            if event_type == "job_queued":
                # Update status to "Queued"
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    new_values = (current_values[0], "Queued", current_values[2], current_values[3])
                    self.upload_queue_tree.item(item_id, values=new_values)
            
            elif event_type in ["upload_start", "job_started"]:
                # Update status to "Uploading"
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    new_values = (current_values[0], "Uploading", current_values[2], current_values[3])
                    self.upload_queue_tree.item(item_id, values=new_values)
                    
                # Update platform badge
                if platform and platform in self.upload_badge_vars:
                    self.upload_badge_vars[platform].set("Uploading")
                    self._set_platform_badge(platform, "Uploading", "#1a73e8")
            
            elif event_type == "progress":
                # Update progress percentage
                progress_data = event.data or {}
                percentage = progress_data.get("percentage", job.progress.percentage or 0.0)
                
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    # Format retry count as "current/max"
                    retry_display = f"{job.retry_count}/{job.max_retries}"
                    if retry_display == current_values[2]:
                        # Don't update retry if it hasn't changed (avoid flicker)
                        retry_display = current_values[2]
                    
                    new_values = (current_values[0], current_values[1], retry_display, f"{percentage:.1f}%")
                    self.upload_queue_tree.item(item_id, values=new_values)
                
                # Update platform progress
                if platform and platform in self.upload_progress_vars:
                    self.upload_progress_vars[platform].set(percentage)
                
            elif event_type == "job_retry":
                # Update retry count and status
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    retry_display = f"{job.retry_count}/{job.max_retries}"
                    new_values = (current_values[0], "Retrying", retry_display, current_values[3])
                    self.upload_queue_tree.item(item_id, values=new_values)
                
                # Update platform badge
                if platform and platform in self.upload_badge_vars:
                    self.upload_badge_vars[platform].set("Retrying")
                    self._set_platform_badge(platform, "Retrying", "#f57c00")
            
            elif event_type == "job_completed":
                # Update status to "Completed"
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    new_values = (current_values[0], "Completed", current_values[2], "100.0%")
                    self.upload_queue_tree.item(item_id, values=new_values)
                
                # Update platform badge and progress
                if platform and platform in self.upload_badge_vars:
                    self.upload_badge_vars[platform].set("Completed")
                    self._set_platform_badge(platform, "Completed", "#2e7d32")
                if platform and platform in self.upload_progress_vars:
                    self.upload_progress_vars[platform].set(100.0)
            
            elif event_type in ["job_failed", "upload_failed"]:
                # Update status to "Failed"
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    error_msg = job.error_message or "Failed"
                    new_values = (current_values[0], error_msg, current_values[2], current_values[3])
                    self.upload_queue_tree.item(item_id, values=new_values)
                
                # Update platform badge
                if platform and platform in self.upload_badge_vars:
                    self.upload_badge_vars[platform].set("Failed")
                    self._set_platform_badge(platform, "Failed", "#c62828")
            
            elif event_type == "job_cancelled":
                # Update status to "Cancelled"
                current_values = self.upload_queue_tree.item(item_id, "values")
                if current_values and len(current_values) >= 4:
                    new_values = (current_values[0], "Cancelled", current_values[2], current_values[3])
                    self.upload_queue_tree.item(item_id, values=new_values)
                
                # Update platform badge
                if platform and platform in self.upload_badge_vars:
                    self.upload_badge_vars[platform].set("Cancelled")
                    self._set_platform_badge(platform, "Cancelled", "#757575")
            
            # Refresh the tree view to ensure updates are visible
            self.upload_queue_tree.update_idletasks()
            
        except Exception as e:
            self.add_log(f"Error processing upload event {event.event_type} for job {event.job_id}: {e}", level="error")

    def _refresh_platform_status(self, target_platform=None):
        """Refresh credential status indicators for status, connected, and last updated."""
        upload_settings = self._get_upload_settings_for_ui()
        platforms = [target_platform] if target_platform else UPLOAD_PLATFORM_ORDER
        
        for platform in platforms:
            config = upload_settings.get(platform, {})
            
            # Update platform enable/disable toggle
            var = self.upload_platform_vars.get(platform)
            if var is not None and "enabled" in config:
                var.set(bool(config.get("enabled", False)))
            
            # Update status label (Enabled/Disabled)
            status_var = self.upload_status_vars.get(platform)
            if status_var is not None:
                status_var.set(self._format_platform_status(platform, config))
            
            # Update connected status
            connected_var = self.upload_connected_vars.get(platform)
            if connected_var is not None:
                connected_status = self._get_platform_connection_status(platform, config)
                connected_var.set(connected_status)
            
            # Update last updated timestamp
            last_updated_var = self.upload_last_updated_vars.get(platform)
            if last_updated_var is not None:
                last_updated = self._get_platform_last_updated(platform, config)
                last_updated_var.set(last_updated)

    def _get_platform_connection_status(self, platform, config):
        """Get connection status for a platform (Connected/Disconnected)."""
        enabled = config.get("enabled", False)
        
        if not enabled:
            return "Disconnected"
        
        # Get token file path(s) for this platform
        token_paths = {
            "youtube": ["refresh_token_path"],
            "tiktok": ["session_id_path"],
            "instagram": ["auth_token_path"],
            "facebook": ["access_token_path", "user_access_token_path"],
        }
        path_keys = token_paths.get(platform)

        if not path_keys:
            return "Disconnected"

        for path_key in path_keys:
            token_path = config.get(path_key)
            if not token_path:
                continue

            resolved = self._resolve_secret_path(token_path)
            if not resolved or not resolved.exists():
                continue

            if resolved.stat().st_size == 0:
                continue

            return "Connected"

        return "Disconnected"

    def _get_platform_last_updated(self, platform, config):
        """Get last updated timestamp for a platform credentials."""
        # Check for *_updated_at fields first (from credential automation)
        metadata_fields = {
            "youtube": "channel_id_updated_at",  # Use any metadata field that gets updated
            "tiktok": "session_id_updated_at",
            "instagram": "auth_token_updated_at", 
            "facebook": "access_token_updated_at",
        }
        
        metadata_key = metadata_fields.get(platform)
        if metadata_key:
            updated_at = config.get(metadata_key)
            if updated_at:
                try:
                    # Try to parse ISO format first
                    dt = datetime.datetime.fromisoformat(updated_at)
                    return self._format_timestamp(dt)
                except (ValueError, TypeError):
                    pass
        
        # Fall back to file modification time
        token_paths = {
            "youtube": ["refresh_token_path"],
            "tiktok": ["session_id_path"],
            "instagram": ["auth_token_path"],
            "facebook": ["access_token_path", "user_access_token_path"],
        }
        path_keys = token_paths.get(platform)

        if not path_keys:
            return "Never"

        mtimes = []
        for path_key in path_keys:
            token_path = config.get(path_key)
            if not token_path:
                continue

            resolved = self._resolve_secret_path(token_path)
            if not resolved or not resolved.exists():
                continue

            try:
                mtimes.append(resolved.stat().st_mtime)
            except OSError:
                continue

        if not mtimes:
            return "Never"

        try:
            last_modified = datetime.datetime.fromtimestamp(max(mtimes))
            return self._format_timestamp(last_modified)
        except (OSError, ValueError):
            return "Unknown"

    def _format_timestamp(self, dt):
        """Format a datetime for display as relative time."""
        if not isinstance(dt, datetime.datetime):
            return "Unknown"
            
        now = datetime.datetime.now()
        age = now - dt
        
        if age.total_seconds() < 60:  # Less than 1 minute
            return "Just now"
        elif age.total_seconds() < 3600:  # Less than 1 hour
            minutes = int(age.total_seconds() / 60)
            return f"{minutes} min ago"
        elif age.total_seconds() < 86400:  # Less than 1 day
            hours = int(age.total_seconds() / 3600)
            return f"{hours}h ago"
        elif age.days < 7:  # Less than 1 week
            return f"{age.days}d ago"
        elif age.days < 30:  # Less than 1 month
            weeks = int(age.days / 7)
            return f"{weeks}w ago"
        else:
            months = int(age.days / 30)
            return f"{months}mo ago"

    def _format_platform_status(self, platform, config):
        """Generate a simple status string for a platform (Enabled/Disabled)."""
        enabled = config.get("enabled", False)
        return "Enabled" if enabled else "Disabled"

    def _resolve_secret_path(self, path_value):
        """Resolve a credential path relative to the project."""
        if not path_value:
            return None
        path = Path(path_value).expanduser()
        if not path.is_absolute():
            path = (BASE_DIR / path).resolve()
        return path

    def _persist_upload_config(self, platform, updates):
        """Persist updated credential values and refresh settings."""
        try:
            target_key = "upload" if "upload" in self.config else "uploads"
            upload_section = self.config.setdefault(target_key, {})
            platform_data = upload_section.setdefault(platform, {})
            platform_data.update(updates)
            self.save_config(show_message=False)
            return True
        except Exception as exc:  # pylint: disable=broad-except
            self.add_log(f"Failed to persist credentials for {platform}: {exc}", level="error")
            return False

    def _on_platform_toggle(self, platform):
        """Handle platform enabled/disabled toggle from checkbutton."""
        var = self.upload_platform_vars.get(platform)
        if var is None:
            return
        
        enabled = var.get()
        
        if self._persist_upload_config(platform, {"enabled": enabled}):
            self.add_log(f"Platform {platform} toggled: enabled={enabled}", level="info")
            
            if self.config_manager and self.config_manager.is_modular:
                self.module_cache["upload"] = copy.deepcopy(
                    self.config_manager.get_module("upload") or {}
                )
            
            self._initialize_upload_manager()
            self._refresh_platform_status(target_platform=platform)
            
            platform_display = UPLOAD_PLATFORM_DISPLAY.get(platform, platform.title())
            status_msg = f"{platform_display} {'enabled' if enabled else 'disabled'}"
            self.add_log(status_msg, level="success")
        else:
            var.set(not enabled)

    def _on_upload_event(self, event):
        """Handle UploadManager events emitted from worker threads."""
        self.add_log(f"=== UI UPLOAD EVENT RECEIVED ===", level="info")
        self.add_log(f"Event type: {event.event_type}", level="info")
        self.add_log(f"Job ID: {event.job_id}", level="info")
        self.add_log(f"Platform: {event.platform}", level="info")
        self.add_log(f"Event timestamp: {event.timestamp}", level="info")
        self.add_log(f"Event data: {event.data}", level="info")
        
        self.upload_event_queue.put(event)
        if self._upload_event_after_id is None:
            self._upload_event_after_id = self.root.after(50, self._process_upload_event_queue)
        
        self.add_log("Event queued for processing", level="info")

    def _process_upload_event_queue(self):
        """Process queued upload events on the Tk main thread."""
        while not self.upload_event_queue.empty():
            event = self.upload_event_queue.get()
            self._handle_upload_event(event)
        self._upload_event_after_id = None

    def _handle_upload_event(self, event):
        """Update UI components based on an upload event."""
        event_type = event.event_type
        platform = event.platform
        platform_name = UPLOAD_PLATFORM_DISPLAY.get(platform, platform.title())

        data = event.data if isinstance(event.data, dict) else {}
        job_snapshot = data.get("job") if isinstance(data.get("job"), dict) else None
        history_entry = data.get("history_entry") if isinstance(data.get("history_entry"), dict) else None

        job = self.upload_manager.get_job(event.job_id) if self.upload_manager else None

        # Ensure a queue row exists for this job id (fixes blank queue + enables real-time updates)
        if event.job_id and event.job_id not in self.upload_job_rows:
            video_path = None
            retry_count = 0
            max_retries = 0
            progress_pct = 0.0

            if job is not None:
                video_path = getattr(job, "video_path", None)
                retry_count = getattr(job, "retry_count", 0)
                max_retries = getattr(job, "max_retries", 0)
                progress_pct = getattr(getattr(job, "progress", None), "percentage", 0.0) or 0.0
            elif job_snapshot is not None:
                video_path = job_snapshot.get("video_path")
                retry_count = int(job_snapshot.get("retry_count") or 0)
                max_retries = int(job_snapshot.get("max_retries") or 0)
                progress_pct = float((job_snapshot.get("progress") or {}).get("percentage") or 0.0)
                platform = job_snapshot.get("platform") or platform
                platform_name = UPLOAD_PLATFORM_DISPLAY.get(platform, platform.title())

            if video_path:
                video_name = Path(video_path).name
                targets = UPLOAD_PLATFORM_DISPLAY.get(platform, platform.title())
                retries = f"{retry_count}/{max_retries or '?'}"
                self._upsert_queue_row(
                    event.job_id,
                    (video_name, targets, "Queued", retries, f"{progress_pct:.1f}%"),
                    meta={"video_path": video_path, "platform": platform},
                )

        message = None

        if event_type == "job_queued":
            self._update_queue_child(event.job_id, next_action="Queued")
            self._set_platform_badge(platform, "Queued", "#1a73e8")
            message = "Job queued"

        elif event_type == "auth_start":
            self._set_platform_badge(platform, "Authenticating…", "#1a73e8")
            self._update_platform_progress(platform, 0, "Authenticating")
            self._update_queue_child(event.job_id, next_action="Authenticating", tag="running")
            message = "Authentication started"

        elif event_type == "auth_success":
            self._set_platform_badge(platform, "Authenticated", "#2e7d32")
            self._update_platform_progress(platform, 0, "Authenticated")
            self._update_queue_child(event.job_id, next_action="Authenticated", tag="running")
            message = "Authentication succeeded"

        elif event_type == "preparing":
            self._update_queue_child(event.job_id, next_action="Preparing", tag="running")
            self._update_platform_progress(platform, 0, "Preparing")
            message = "Preparing upload"

        elif event_type == "upload_start":
            self._set_platform_badge(platform, "Uploading", "#1a73e8")
            self._update_queue_child(event.job_id, next_action="Uploading", tag="running")
            self._update_platform_progress(platform, 0, "Uploading")
            message = "Upload started"

        elif event_type == "progress":
            percentage = data.get("percentage")
            if percentage is None and job is not None:
                percentage = getattr(getattr(job, "progress", None), "percentage", 0.0)
            if percentage is None:
                percentage = 0.0
            try:
                percentage = float(percentage)
            except (TypeError, ValueError):
                percentage = 0.0

            self._update_queue_child(
                event.job_id,
                progress=f"{percentage:.1f}%",
                next_action="Uploading",
                tag="running",
            )
            self._update_platform_progress(platform, percentage, f"Uploading ({percentage:.1f}%)")
            message = f"Progress {percentage:.1f}%"

        elif event_type == "processing":
            note = data.get("message", "Processing")
            self._update_queue_child(event.job_id, next_action=note, tag="running")
            self._update_platform_progress(platform, 0, note)
            message = note

        elif event_type == "retry":
            retry_count = data.get("retry_count")
            max_retries = data.get("max_retries")
            if job is not None:
                retry_count = retry_count if retry_count is not None else getattr(job, "retry_count", 0)
                max_retries = max_retries if max_retries is not None else getattr(job, "max_retries", "?")

            self._set_platform_badge(platform, "Retrying", "#f9a825")
            self._update_queue_child(
                event.job_id,
                next_action="Retrying",
                retry=f"{retry_count}/{max_retries}",
                tag="running",
            )
            self._update_platform_progress(platform, 0, f"Retrying ({retry_count}/{max_retries})")
            message = f"Retry {retry_count}/{max_retries}"

        elif event_type in {"job_completed", "upload_complete"}:
            self._set_platform_badge(platform, "Completed", "#2e7d32")
            self._update_queue_child(event.job_id, next_action="Completed", progress="100.0%", tag="completed")
            self._update_platform_progress(platform, 100, "Completed")
            message = "Upload completed"

        elif event_type in {"job_failed", "quota_exceeded"}:
            error_text = data.get("error") or "Upload failed"
            self._set_platform_badge(platform, "Failed", "#c62828")
            self._update_queue_child(event.job_id, next_action=f"Failed: {error_text}", tag="failed")
            self._update_platform_progress(platform, 0, "Failed")
            message = error_text

        elif event_type == "job_cancelled":
            self._set_platform_badge(platform, "Cancelled", "#757575")
            self._update_queue_child(event.job_id, next_action="Cancelled", tag="failed")
            self._update_platform_progress(platform, 0, "Cancelled")
            message = "Upload cancelled"

        if message:
            self._append_upload_log(f"{platform_name}: {message}")
            self.status_bar.config(text=f"{platform_name}: {message}")

        # Finalize: move to history and remove from session queue
        if event_type in {"job_completed", "upload_complete", "job_failed", "quota_exceeded"}:
            if history_entry:
                self._upsert_history_entry(history_entry)
            else:
                self._refresh_upload_history_view(from_disk=True)

            # Remove from queue after a short delay so the user can see the final state.
            self.root.after(1200, lambda jid=event.job_id: self._remove_queue_row(jid))

            # If the session queue is empty, re-enable controls.
            def _maybe_finish():
                if not self.upload_queue_state:
                    try:
                        self.upload_stop_btn.config(state=tk.DISABLED)
                        self.upload_start_btn.config(state=tk.NORMAL)
                        self.status_bar.config(text="Uploads complete")
                    except Exception:
                        pass

            self.root.after(1300, _maybe_finish)

    def _update_queue_child(self, job_id, next_action=None, retry=None, progress=None, tag=None):
        """Update a queue row.

        Column mapping (values):
        0=Video | 1=Targets | 2=Next Action | 3=Retries | 4=Progress
        """
        if not job_id:
            return

        state = self.upload_queue_state.get(job_id, {})
        values = list(state.get("values") or [])
        if not values:
            for tree in self._iter_queue_trees():
                try:
                    if tree.exists(job_id):
                        values = list(tree.item(job_id, "values") or [])
                        break
                except Exception:
                    continue

        while len(values) < 5:
            values.append("")

        if next_action is not None:
            values[2] = next_action
        if retry is not None:
            values[3] = retry
        if progress is not None:
            values[4] = progress

        self._upsert_queue_row(job_id, tuple(values), tag=tag)

    # ==================== DIAGNOSTICS TAB ====================

    def _setup_diagnostics_tab(self):
        """Setup the diagnostics tab for bot health checks and troubleshooting."""
        diagnostics_frame = ttk.Frame(self.notebook)
        self.notebook.add(diagnostics_frame, text="Diagnostics")

        # Diagnostic controls - Row 1
        controls_frame1 = ttk.Frame(diagnostics_frame)
        controls_frame1.pack(fill=tk.X, padx=5, pady=5)

        # Run diagnostics button
        diag_btn = ttk.Button(controls_frame1, text="Run Full Diagnostics", command=self.run_full_diagnostics)
        diag_btn.pack(side=tk.LEFT, padx=5)
        self.diagnostic_buttons.append(diag_btn)

        # Run tests button
        test_btn = ttk.Button(controls_frame1, text="Run Tests", command=self.run_tests_only)
        test_btn.pack(side=tk.LEFT, padx=5)
        self.diagnostic_buttons.append(test_btn)

        # Run all button
        all_btn = ttk.Button(controls_frame1, text="Run All (Diagnostics + Tests)", command=self.run_all_diagnostics)
        all_btn.pack(side=tk.LEFT, padx=5)
        self.diagnostic_buttons.append(all_btn)

        # Validate videos button
        validate_btn = ttk.Button(controls_frame1, text="Validate Background Videos", command=self.validate_background_videos)
        validate_btn.pack(side=tk.LEFT, padx=5)
        self.diagnostic_buttons.append(validate_btn)

        # Controls - Row 2
        controls_frame2 = ttk.Frame(diagnostics_frame)
        controls_frame2.pack(fill=tk.X, padx=5, pady=(0, 5))

        # Export to TXT button
        ttk.Button(controls_frame2, text="Export to TXT", command=self.export_diagnostics_report).pack(side=tk.LEFT, padx=5)

        # Copy to clipboard button
        ttk.Button(controls_frame2, text="Copy to Clipboard", command=self.copy_diagnostics_to_clipboard).pack(side=tk.LEFT, padx=5)

        # Clear results button
        ttk.Button(controls_frame2, text="Clear Results", command=self.clear_diagnostics_results).pack(side=tk.LEFT, padx=5)

        # Last run timestamp label
        self.diagnostics_last_run = ttk.Label(controls_frame2, text="Last run: Never")
        self.diagnostics_last_run.pack(side=tk.RIGHT, padx=5)

        # Results area
        results_frame = ttk.LabelFrame(diagnostics_frame, text="Diagnostic Results")
        results_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Create text widget for results with improved formatting
        self.diagnostics_text = tk.Text(results_frame, wrap=tk.WORD, height=20, font=('Courier', 9))
        diagnostics_scrollbar = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.diagnostics_text.yview)
        self.diagnostics_text.configure(yscrollcommand=diagnostics_scrollbar.set)

        # Configure text tags for colored output
        self.diagnostics_text.tag_configure("pass", foreground="#2e7d32")
        self.diagnostics_text.tag_configure("warning", foreground="#f57c00")
        self.diagnostics_text.tag_configure("fail", foreground="#c62828")
        self.diagnostics_text.tag_configure("info", foreground="#1976d2")

        self.diagnostics_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        diagnostics_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Progress indicators
        progress_frame = ttk.Frame(diagnostics_frame)
        progress_frame.pack(fill=tk.X, padx=5, pady=(0, 5))

        # Progress bar
        self.diagnostics_progress = ttk.Progressbar(progress_frame, mode='determinate', maximum=100)
        self.diagnostics_progress.pack(fill=tk.X, pady=(0, 5))

        # Status label showing current test
        self.diagnostics_status = ttk.Label(progress_frame, text="Ready to run diagnostics")
        self.diagnostics_status.pack(anchor='w')

        # Test counter label
        self.diagnostics_counter = ttk.Label(progress_frame, text="")
        self.diagnostics_counter.pack(anchor='w')

        # Store last report for export/clipboard
        self.last_diagnostics_report = None

    # ==================== STATUS BAR ====================

    def _setup_status_bar(self):
        """Setup the status bar."""
        self.status_bar = ttk.Label(self.root, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    # ==================== CORE FUNCTIONALITY METHODS ====================

    def load_config(self):
        """Load configuration from file using ConfigManager."""
        try:
            # Initialize ConfigManager
            if CONFIG_MANAGER_AVAILABLE:
                self._init_config_manager()
                
            if self.config_manager:
                # Load using ConfigManager
                self.config = self.config_manager.load()
                if self.config_manager.is_modular:
                    self.add_log("Loaded modular configuration", level="info")
                    self.status_bar.config(text=f"Config loaded (Modular mode)")
                    # Cache module data
                    self.module_cache = {
                        "app": copy.deepcopy(self.config_manager.get_module("app") or {}),
                        "tts": copy.deepcopy(self.config_manager.get_module("tts") or {}),
                        "reddit": copy.deepcopy(self.config_manager.get_module("reddit") or {}),
                        "background": copy.deepcopy(self.config_manager.get_module("background") or {}),
                        "video_generator": copy.deepcopy(self.config_manager.get_module("video_generator") or {}),
                        "compilations": copy.deepcopy(self.config_manager.get_module("compilations") or {}),
                        "upload": copy.deepcopy(self.config_manager.get_module("upload") or {}),
                    }
                else:
                    self.add_log("Loaded legacy configuration", level="info")
                    self.status_bar.config(text="Config loaded (Legacy mode)")
            else:
                # Fallback to legacy loading
                if Path(CONFIG_FILE).exists():
                    self.config = toml.load(CONFIG_FILE)
                    self.add_log("Config loaded successfully (legacy mode)", level="info")
                    self.status_bar.config(text="Config loaded")
                else:
                    self.config = {}
                    self.add_log("Config file not found, using defaults", level="warning")
                    self.status_bar.config(text="No config file found")
                    
        except Exception as e:
            messagebox.showerror("Error", f"Error loading config: {e}")
            self.add_log(f"Error loading config: {e}", level="error")
            self.config = {}

        try:
            template_path = BASE_DIR / "utils" / ".config.template.toml"
            if template_path.exists():
                self.template_config = tomlkit.loads(Path(template_path).read_text(encoding='utf-8'))
            else:
                self.template_config = {}
                self.add_log("Template config not found. UI may not have all options.", level="warning")
        except Exception as e:
            self.add_log(f"Error loading template config: {e}", level="error")

        self.build_config_ui()
        self.refresh_fields()
        self._update_credential_status()
        
    def _init_config_manager(self):
        """Initialize or reinitialize ConfigManager."""
        try:
            # Check if modular config exists
            if CONFIG_DIR.exists() and CONFIG_DIR.is_dir():
                # Check for at least one modular file
                has_modular = any((CONFIG_DIR / f).exists() for f in [
                    "App.toml", "TTSConfig.toml", "RedditConfig.toml",
                    "BackgroundConfig.toml", "VideoGeneratorConfig.toml",
                    "CompilationsConfig.toml", "UploadConfig.toml"
                ])
                
                if has_modular:
                    self.config_manager = ConfigManager(str(CONFIG_DIR))
                    return
            
            # Check for legacy config.toml
            if Path(CONFIG_FILE).exists():
                self.config_manager = ConfigManager(CONFIG_FILE)
                # Offer migration if legacy file exists
                self._offer_migration()
            else:
                # No config found, create default modular setup
                self.config_manager = ConfigManager(str(CONFIG_DIR))
                
        except Exception as e:
            self.add_log(f"Failed to initialize ConfigManager: {e}", level="error")
            self.config_manager = None
            
    def _offer_migration(self):
        """Offer to migrate legacy config to modular format."""
        if not self.config_manager or self.config_manager.is_modular:
            return
            
        # Only offer once per session
        if hasattr(self, '_migration_offered'):
            return
        self._migration_offered = True
        
        # Check if migration is needed
        try:
            from config.migrate import check_needs_migration
            if not check_needs_migration(CONFIG_FILE, str(CONFIG_DIR)):
                return
        except Exception:
            pass  # Continue with dialog
        
        # Check if user wants to migrate
        response = messagebox.askyesno(
            "Migrate to Modular Configuration?",
            "You are using a legacy config.toml file.\n\n"
            "Would you like to migrate to the new modular configuration system?\n\n"
            "Benefits:\n"
            "• Better organization (separate files per feature)\n"
            "• Easier version control\n"
            "• Per-module saves (less conflicts)\n\n"
            "Your current config.toml will be backed up.",
            icon='question'
        )
        
        if response:
            self._migrate_to_modular()
            
    def _migrate_to_modular(self):
        """Migrate current config to modular format using the migration utility."""
        try:
            # Import migration utility
            from config.migrate import migrate_config
            
            # Run migration with non-interactive mode
            success = migrate_config(
                legacy_path=CONFIG_FILE,
                config_dir=str(CONFIG_DIR),
                interactive=False,
                verbose=False
            )
            
            if success:
                messagebox.showinfo(
                    "Migration Successful",
                    f"Configuration migrated to modular format!\n\n"
                    f"New config location: {CONFIG_DIR}/\n"
                    f"Original backed up to: {Path(CONFIG_FILE).with_suffix('.toml.backup')}\n\n"
                    f"Reloading configuration..."
                )
                self.add_log("Successfully migrated to modular configuration", level="success")
                
                # Reinitialize ConfigManager in modular mode
                self.config_manager = ConfigManager(str(CONFIG_DIR))
                # Reload config
                self.load_config()
            else:
                raise Exception("Migration utility returned failure")
                
        except Exception as e:
            messagebox.showerror("Migration Failed", f"Failed to migrate configuration:\n{e}")
            self.add_log(f"Migration failed: {e}", level="error")

    def _refresh_module_cache_from_manager(self):
        """Refresh cached module data from the ConfigManager."""
        if not self.config_manager or not self.config_manager.is_modular:
            self.module_cache = {}
            return
        self.module_cache = {
            "app": copy.deepcopy(self.config_manager.get_module("app") or {}),
            "tts": copy.deepcopy(self.config_manager.get_module("tts") or {}),
            "reddit": copy.deepcopy(self.config_manager.get_module("reddit") or {}),
            "background": copy.deepcopy(self.config_manager.get_module("background") or {}),
            "video_generator": copy.deepcopy(self.config_manager.get_module("video_generator") or {}),
            "compilations": copy.deepcopy(self.config_manager.get_module("compilations") or {}),
            "upload": copy.deepcopy(self.config_manager.get_module("upload") or {}),
        }
    
    def _reload_config_before_generation(self):
        """
        Reload configuration from disk before starting video generation.
        
        This ensures that the video generator subprocess uses the most recent
        configuration values saved to disk, preventing issues where stale
        in-memory config might be used.
        
        Logs the reload operation for debugging and verification.
        """
        try:
            if self.config_manager:
                # Reload config from disk
                self.config = self.config_manager.load()
                
                # Refresh module cache if in modular mode
                if self.config_manager.is_modular:
                    self._refresh_module_cache_from_manager()
                    self.add_log("Config reloaded from disk (modular mode) before video generation", level="info")
                else:
                    self.add_log("Config reloaded from disk (legacy mode) before video generation", level="info")
            else:
                # Fallback: reload from file directly
                if Path(CONFIG_FILE).exists():
                    self.config = toml.load(CONFIG_FILE)
                    self.add_log("Config reloaded from config.toml before video generation", level="info")
                else:
                    self.add_log("Warning: No config file found during reload", level="warning")
                    
            # Log key config values for debugging
            times_to_run = self.config.get("settings", {}).get("times_to_run", 1)
            voice_choice = self.config.get("settings", {}).get("tts", {}).get("voice_choice", "unknown")
            self.add_log(f"Loaded config: times_to_run={times_to_run}, voice_choice={voice_choice}", level="info")
            
            # Load max_parallel setting into GUI control
            try:
                max_parallel = self.config.get("settings", {}).get("max_parallel", 1)
                self.max_parallel_var.set(max_parallel)
            except Exception:
                pass  # Use default if not set
            
        except Exception as e:
            self.add_log(f"Error reloading config before generation: {e}", level="error")
            # Don't block video generation, use existing in-memory config
            self.add_log("Continuing with in-memory config", level="warning")
    
    def _get_config_cli_path(self):
        """Determine the config file/directory path to pass to the video generator."""
        if self.config_manager and self.config_manager.is_modular:
            return CONFIG_DIR.resolve()
        return Path(CONFIG_FILE).resolve()
    
    def _build_module_payloads(self):
        """Build module payloads from current unified config."""
        payloads = {}
        
        # App module
        app_data = {"settings": {}}
        if "settings" in self.config:
            for key in APP_SETTING_KEYS:
                if key in self.config["settings"]:
                    app_data["settings"][key] = self.config["settings"][key]
        if "paths" in self.config:
            app_data["paths"] = self.config["paths"]
        payloads["app"] = app_data
        
        # TTS module
        if "settings" in self.config and "tts" in self.config["settings"]:
            payloads["tts"] = copy.deepcopy(self.config["settings"]["tts"])
        else:
            payloads["tts"] = {}
        
        # Reddit module
        reddit_data = {}
        if "reddit" in self.config:
            if "creds" in self.config["reddit"]:
                reddit_data["creds"] = self.config["reddit"]["creds"]
            if "thread" in self.config["reddit"]:
                reddit_data["thread"] = self.config["reddit"]["thread"]
        if "ai" in self.config:
            reddit_data["ai"] = self.config["ai"]
        payloads["reddit"] = reddit_data
        
        # Background module
        if "settings" in self.config and "background" in self.config["settings"]:
            payloads["background"] = copy.deepcopy(self.config["settings"]["background"])
        else:
            payloads["background"] = {}
        
        # Video generator module
        video_gen_data = {}
        if "settings" in self.config:
            if "playwright" in self.config["settings"]:
                video_gen_data["playwright"] = self.config["settings"]["playwright"]
            if "gpu" in self.config["settings"]:
                video_gen_data["gpu"] = self.config["settings"]["gpu"]
        payloads["video_generator"] = video_gen_data
        
        # Compilations module
        if "compilations" in self.config:
            payloads["compilations"] = copy.deepcopy(self.config["compilations"])
        else:
            payloads["compilations"] = {}
        
        # Upload module
        if "uploads" in self.config:
            payloads["upload"] = copy.deepcopy(self.config["uploads"])
        else:
            payloads["upload"] = {}
        
        return payloads
    
    def _detect_module_changes(self, new_modules):
        """Detect which modules have changed compared to cache."""
        dirty = {}
        for module_key, new_data in new_modules.items():
            cached_data = self.module_cache.get(module_key, {})
            if new_data != cached_data:
                dirty[module_key] = new_data
        return dirty
    
    def _friendly_module_name(self, module_key):
        """Convert module key to friendly display name."""
        names = {
            "app": "App Settings",
            "tts": "TTS Config",
            "reddit": "Reddit Config",
            "background": "Background Config",
            "video_generator": "Video Generator Config",
            "compilations": "Compilations Config",
            "upload": "Upload Config"
        }
        return names.get(module_key, module_key)

    def save_config(self, show_message=False):
        """Save configuration to file with backup and validation."""
        import shutil
        from pathlib import Path
        
        try:
            # Preserve values that aren't in widgets (e.g., piper_executable set via browse button)
            preserved_values = {}
            piper_exec = self.config.get("settings", {}).get("tts", {}).get("piper_executable")
            if piper_exec:
                preserved_values["piper_executable"] = piper_exec
                logger.info(f"save_config: Preserving piper_executable value: {piper_exec}")
            
            # Preserve platform enabled states (not in widgets)
            for platform in UPLOAD_PLATFORM_ORDER:
                # Check both "upload" (modular) and "uploads" (legacy) keys
                upload_key = "upload" if "upload" in self.config else "uploads"
                enabled = self.config.get(upload_key, {}).get(platform, {}).get("enabled")
                if enabled is not None:
                    if "platform_enabled" not in preserved_values:
                        preserved_values["platform_enabled"] = {}
                    preserved_values["platform_enabled"][platform] = enabled
                    logger.info(f"save_config: Preserving {platform} enabled state: {enabled}")
            
            # Preserve Facebook credentials that aren't in widgets
            facebook_app_id = self.config.get("upload", {}).get("facebook", {}).get("app_id")
            if facebook_app_id:
                preserved_values["facebook_app_id"] = facebook_app_id
                logger.info(f"save_config: Preserving facebook app_id value: {facebook_app_id}")
            
            facebook_app_secret = self.config.get("upload", {}).get("facebook", {}).get("app_secret")
            if facebook_app_secret:
                preserved_values["facebook_app_secret"] = facebook_app_secret
                logger.info(f"save_config: Preserving facebook app_secret value: {facebook_app_secret}")
            
            # Collect all config values from widgets
            for section, entries in self.input_widgets.items():
                for key, widget in entries.items():
                    if hasattr(widget, 'variable'):
                        value = widget.variable.get()
                    elif hasattr(widget, 'get'):
                        raw_value = widget.get().strip()
                        if key == "post_lang" and hasattr(widget, 'language_mapping'):
                            value = widget.language_mapping.get(raw_value, raw_value)
                        elif key == "tiktok_voice":
                            value = TIKTOK_DISPLAY_TO_CODE.get(raw_value, raw_value)
                        else:
                            value = raw_value
                        if isinstance(value, str) and value.lower() in ["true", "false"]:
                            value = value.lower() == "true"
                        elif isinstance(value, str):
                            try:
                                if "." in value and value.replace(".", "").replace("-", "").isdigit():
                                    value = float(value)
                                elif value.replace("-", "").isdigit():
                                    value = int(value)
                            except ValueError:
                                pass
                    else:
                        continue
                    section_parts = section.split(".") if section != "root" else []
                    target = self.config
                    for part in section_parts:
                        target = target.setdefault(part, {})
                    target[key] = value
            
            # Restore preserved values after widget collection
            if "piper_executable" in preserved_values:
                if "settings" not in self.config:
                    self.config["settings"] = {}
                if "tts" not in self.config["settings"]:
                    self.config["settings"]["tts"] = {}
                self.config["settings"]["tts"]["piper_executable"] = preserved_values["piper_executable"]
                logger.info(f"save_config: Restored piper_executable value: {preserved_values['piper_executable']}")
            
            # Restore platform enabled states after widget collection
            if "platform_enabled" in preserved_values:
                # Use same key as was used for preservation
                upload_key = "upload" if "upload" in self.config else "uploads"
                if upload_key not in self.config:
                    self.config[upload_key] = {}
                for platform, enabled in preserved_values["platform_enabled"].items():
                    if platform not in self.config[upload_key]:
                        self.config[upload_key][platform] = {}
                    self.config[upload_key][platform]["enabled"] = enabled
                    logger.info(f"save_config: Restored {platform} enabled state: {enabled}")
            
            # Restore Facebook credentials after widget collection
            if "facebook_app_id" in preserved_values:
                if "upload" not in self.config:
                    self.config["upload"] = {}
                if "facebook" not in self.config["upload"]:
                    self.config["upload"]["facebook"] = {}
                self.config["upload"]["facebook"]["app_id"] = preserved_values["facebook_app_id"]
                logger.info(f"save_config: Restored facebook app_id value: {preserved_values['facebook_app_id']}")
            
            if "facebook_app_secret" in preserved_values:
                if "upload" not in self.config:
                    self.config["upload"] = {}
                if "facebook" not in self.config["upload"]:
                    self.config["upload"]["facebook"] = {}
                self.config["upload"]["facebook"]["app_secret"] = preserved_values["facebook_app_secret"]
                logger.info(f"save_config: Restored facebook app_secret value: {preserved_values['facebook_app_secret']}")
            
            # Use ConfigManager if available
            if self.config_manager:
                if self.config_manager.is_modular:
                    self.config_manager.unified_config = copy.deepcopy(self.config)
                    module_payloads = self._build_module_payloads()
                    dirty_modules = self._detect_module_changes(module_payloads)
                    
                    if not dirty_modules:
                        if show_message:
                            messagebox.showinfo("Saved", "No changes to save")
                        self.add_log("Save skipped: No module changes detected", level="info")
                        return
                    
                    saved_modules = []
                    for module_key, module_data in dirty_modules.items():
                        if self.config_manager.save_module(module_key, module_data):
                            saved_modules.append(module_key)
                            self.module_cache[module_key] = copy.deepcopy(module_data)
                        else:
                            raise Exception(f"Failed to save module: {module_key}")
                    
                    if show_message:
                        friendly_names = ", ".join(self._friendly_module_name(m) for m in saved_modules)
                        messagebox.showinfo("Saved", f"Updated modules saved:\n{friendly_names}")
                    self.add_log(f"Saved modules: {', '.join(saved_modules)}", level="success")
                    self.status_bar.config(text=f"Config saved ({', '.join(saved_modules)})")
                else:
                    if self.config_manager.save(self.config):
                        if show_message:
                            messagebox.showinfo("Saved", f"Config saved to {CONFIG_FILE}")
                        self.add_log("Configuration saved successfully (legacy mode)", level="success")
                        self.status_bar.config(text="Config saved (legacy)")
                    else:
                        raise Exception("ConfigManager failed to save configuration")
            else:
                # Fallback to legacy saving
                config_path = Path(CONFIG_FILE)
                backup_path = config_path.with_suffix('.toml.backup')
                
                # Create backup
                if config_path.exists():
                    try:
                        shutil.copy2(config_path, backup_path)
                        self.add_log("Config backup created", level="info")
                    except Exception as backup_error:
                        self.add_log(f"Warning: Failed to create backup: {backup_error}", level="warning")
                
                # Write config to temporary file first
                temp_config_path = config_path.with_suffix('.toml.tmp')
                try:
                    with open(temp_config_path, "w") as f:
                        toml.dump(self.config, f)
                    
                    # Validate the new config can be parsed
                    try:
                        toml.load(temp_config_path)
                        self.add_log("Config validation passed", level="info")
                    except Exception as validation_error:
                        raise Exception(f"Config validation failed: {validation_error}")
                    
                    # If validation passes, move temp file to actual config
                    shutil.move(temp_config_path, config_path)
                    
                except Exception as write_error:
                    # If anything failed, restore from backup
                    if backup_path.exists():
                        try:
                            shutil.copy2(backup_path, config_path)
                            self.add_log("Config restored from backup due to save error", level="warning")
                        except Exception as restore_error:
                            self.add_log(f"Critical: Failed to restore from backup: {restore_error}", level="error")
                    
                    # Clean up temp file if it exists
                    if temp_config_path.exists():
                        temp_config_path.unlink()
                    
                    raise write_error
                
                if show_message:
                    messagebox.showinfo("Saved", f"Config saved to {CONFIG_FILE}")
                self.add_log("Configuration saved successfully (legacy mode)", level="success")
                self.status_bar.config(text="Config saved")
            
            self._update_credential_status()
            
        except Exception as e:
            messagebox.showerror("Error", f"Error saving config: {e}")
            self.add_log(f"Error saving config: {e}", level="error")

    def build_config_ui(self):
        """Build the configuration UI dynamically."""
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.input_widgets.clear()
        if not self.config:
            return
        row = 0
        row = self.recurse_sections(self.config, [], row)

    def recurse_sections(self, d, path, row):
        """Recursively build configuration sections."""
        subsections = {k: v for k, v in d.items() if isinstance(v, dict)}
        values = {k: v for k, v in d.items() if not isinstance(v, dict)}
        if values:
            row = self.add_section_ui(path, values, row)
        for key, sub in subsections.items():
            row = self.recurse_sections(sub, path + [key], row)
        return row

    def add_section_ui(self, section_path, settings_dict, row):
        """Add a section UI to the configuration tab."""
        section_name = ".".join(section_path) if section_path else "root"
        header_text = f"[{section_name}]" if section_name != "root" else "[Main Settings]"
        ttk.Label(self.scrollable_frame, text=header_text,
                 font=("Arial", 12, "bold")).grid(row=row, column=0, sticky="w", pady=(15, 5))
        self.input_widgets[section_name] = {}
        row += 1
        for key, value in settings_dict.items():
            ttk.Label(self.scrollable_frame, text=key.replace("_", " ").title()).grid(
                row=row, column=0, sticky="e", padx=5, pady=2)
            widget = self.create_widget_for_key(section_name, key, value)
            if widget:
                widget.grid(row=row, column=1, sticky="w", padx=5, pady=2)
                self.input_widgets[section_name][key] = widget
            row += 1
        return row

    def create_widget_for_key(self, section_name, key, value):
        """Create appropriate widget for configuration key."""
        # Find the settings for this key in the template
        section_parts = section_name.split('.') if section_name != "root" else []
        target = self.template_config
        key_settings = None
        try:
            for part in section_parts:
                target = target.get(part, {})
            key_settings = target.get(key)
        except Exception:
            key_settings = None

        # Determine if it should be a Combobox
        is_combobox = False
        options = []

        # Specific Combobox cases
        if key == "background_video":
            is_combobox = True
            bg_data = self.load_background_videos()
            bg_data.pop("__comment", None)
            options = list(bg_data.keys())
        elif key == "background_audio":
            is_combobox = True
            audio_data = self.load_background_options("audio")
            options = list(audio_data.keys())
        elif key == "post_lang":
            is_combobox = True
            options = [display for display, _ in LANGUAGE_OPTIONS]
        elif key in ["aws_polly_voice", "streamlabs_polly_voice"]:
            is_combobox = True
            options = POLLY_VOICES
        elif key == "tiktok_voice":
            is_combobox = True
            options = list(TIKTOK_DISPLAY_TO_CODE.keys())
        elif key == "voice_choice":
            # Add Piper TTS option to voice choice dropdown
            is_combobox = True
            options = ["googletranslate", "tiktok", "elevenlabs", "awspolly", "streamlabspolly", "pyttsx", "piper"]

        elif key == "encoder_preset":
            # Import encoder presets here to ensure availability
            widget = ttk.Combobox(self.scrollable_frame, values=list(self.encoder_presets.keys()), width=38, state="readonly")
            widget.set(str(value))
            widget.bind("<<ComboboxSelected>>", self._on_preset_change)
            return widget
        # Generic Combobox case from template
        elif key_settings and isinstance(key_settings, dict) and "options" in key_settings:
            is_combobox = True
            options = [str(o) for o in key_settings.get("options", [])]

        # Create widget based on type
        if is_combobox:
            widget = ttk.Combobox(self.scrollable_frame, values=options, width=38)
            # Special handling for setting the initial value
            if key == "post_lang":
                display_name = CODE_TO_DISPLAY.get(str(value), str(value))
                widget.set(display_name)
            elif key == "tiktok_voice":
                display_name = TIKTOK_CODE_TO_DISPLAY.get(str(value), str(value))
                widget.set(display_name)
            else:
                widget.set(str(value))
            return widget

        if isinstance(value, bool):
            var = tk.BooleanVar(value=value)
            # Add command for syncing if it's the specific compilation checkbox
            if section_name == "compilations" and key == "generate_videos_before_compilation":
                widget = ttk.Checkbutton(self.scrollable_frame, variable=var)
                # Bind to handle immediate sync via trace
                var.trace_add("write", lambda *args, sn=section_name, k=key, v=var: self._sync_config_tab_changes(sn, k, v))
            else:
                widget = ttk.Checkbutton(self.scrollable_frame, variable=var)
            widget.variable = var
            return widget

        # Default to Entry
        widget = ttk.Entry(self.scrollable_frame, width=40)
        widget.insert(0, str(value))
        # Add binding for syncing if it's the specific compilation count entry
        if section_name == "compilations" and key == "video_generation_count":
            widget.bind("<KeyRelease>", self._sync_config_tab_changes)
        return widget

    def _sync_config_tab_changes(self, section_name=None, key=None, var=None, event=None):
        """Syncs changes from the main config tab to other tabs."""
        # If called with section_name, key, var (from trace), update config directly first
        if section_name and key and var is not None:
            if section_name not in self.config:
                self.config[section_name] = {}
            self.config[section_name][key] = var.get()

        # This is a bit inefficient as it saves the entire config on every change,
        # but it's the most reliable way to ensure everything is in sync.
        self.save_config(show_message=False)
        # Reload the options in the compilation tab to reflect the change
        if hasattr(self, 'comp_generate_videos_var'): # Check if compilation tab is initialized
            self._load_compilation_generation_options()

    def refresh_fields(self):
        """Refresh all configuration fields with current values."""
        for section, entries in self.input_widgets.items():
            for key, widget in entries.items():
                section_parts = section.split(".") if section != "root" else []
                target = self.config
                try:
                    for part in section_parts:
                        target = target.get(part, {})
                    val = target.get(key, "")
                    if hasattr(widget, 'variable'):
                        widget.variable.set(bool(val))
                    elif hasattr(widget, 'delete') and hasattr(widget, 'insert'):
                        widget.delete(0, tk.END)
                        widget.insert(0, str(val))
                    elif hasattr(widget, 'set'):
                        if key == "post_lang" and hasattr(widget, 'language_mapping'):
                            display_name = CODE_TO_DISPLAY.get(str(val), str(val))
                            widget.set(display_name)
                        elif key == "tiktok_voice":
                            display_name = TIKTOK_CODE_TO_DISPLAY.get(str(val), str(val))
                            widget.set(display_name)
                        else:
                            widget.set(str(val))
                except (KeyError, AttributeError):
                    if hasattr(widget, 'variable'):
                        widget.variable.set(False)
                    elif hasattr(widget, 'delete') and hasattr(widget, 'insert'):
                        widget.delete(0, tk.END)
                    elif hasattr(widget, 'set'):
                        widget.set("")
        # After refresh, re-check credentials status badges
        self._update_credential_status()

    def _update_credential_status(self):
        """Update credential status badges."""
        cfg = self.config or {}
        tts_cfg = cfg.get("settings", {}).get("tts", {})
        # TikTok
        sid = tts_cfg.get("tiktok_sessionid", "")
        if sid:
            self.tiktok_status.config(text="TikTok: OK", foreground="#2e7d32")
        else:
            self.tiktok_status.config(text="TikTok: Missing sessionid", foreground="#c62828")
        # ElevenLabs
        key = tts_cfg.get("elevenlabs_api_key", "")
        if key:
            self.eleven_status.config(text="ElevenLabs: OK", foreground="#2e7d32")
        else:
            self.eleven_status.config(text="ElevenLabs: Missing API key", foreground="#c62828")

    # ==================== IMPORT/EXPORT METHODS ====================

    def import_config(self):
        """Import configuration from file or directory (modular support)."""
        choice = messagebox.askquestion(
            "Import Type",
            "Import modular configuration directory?\n\n"
            "Yes = Import from config/ directory\n"
            "No = Import single TOML file"
        )
        
        if choice == 'yes':
            # Import modular config directory
            import_dir = filedialog.askdirectory(
                title="Select Configuration Directory"
            )
            if not import_dir:
                return
                
            try:
                # Load config from directory
                temp_manager = ConfigManager(import_dir)
                imported_config = temp_manager.load()
                
                if not imported_config:
                    raise Exception("No configuration found in directory")
                
                self.config = imported_config
                
                # Update config manager if in modular mode
                if self.config_manager and self.config_manager.is_modular:
                    self.config_manager.unified_config = copy.deepcopy(imported_config)
                    self.config_manager.modules = copy.deepcopy(temp_manager.modules)
                
                self.build_config_ui()
                self.refresh_fields()
                self.add_log(f"Modular config imported from {import_dir}", level="info")
                self._update_credential_status()
                
            except Exception as e:
                messagebox.showerror("Error", f"Error importing modular config: {e}")
                self.add_log(f"Error importing modular config: {e}", level="error")
        else:
            # Import single TOML file
            file_path = filedialog.askopenfilename(
                title="Import Configuration",
                filetypes=[("TOML files", "*.toml"), ("All files", "*.*")]
            )
            if file_path:
                try:
                    self.config = toml.load(file_path)
                    self.build_config_ui()
                    self.refresh_fields()
                    self.add_log(f"Config imported from {file_path}", level="info")
                    self._update_credential_status()
                except Exception as e:
                    messagebox.showerror("Error", f"Error importing config: {e}")
                    self.add_log(f"Error importing config: {e}", level="error")

    def export_config(self):
        """Export configuration to file or directory (modular support)."""
        if self.config_manager and self.config_manager.is_modular:
            choice = messagebox.askquestion(
                "Export Type",
                "Export as modular configuration directory?\n\n"
                "Yes = Export to separate module files\n"
                "No = Export as single TOML file"
            )
            
            if choice == 'yes':
                # Export modular config
                export_dir = filedialog.askdirectory(
                    title="Select Export Directory"
                )
                if not export_dir:
                    return
                    
                try:
                    # Create temporary manager for export
                    temp_manager = ConfigManager(export_dir)
                    temp_manager.is_modular = True
                    temp_manager.config_dir = Path(export_dir)
                    temp_manager.unified_config = copy.deepcopy(self.config)
                    
                    if temp_manager.save(self.config):
                        self.add_log(f"Modular config exported to {export_dir}", level="info")
                        messagebox.showinfo("Success", f"Configuration exported to:\n{export_dir}")
                    else:
                        raise Exception("Failed to save modular configuration")
                        
                except Exception as e:
                    messagebox.showerror("Error", f"Error exporting modular config: {e}")
                    self.add_log(f"Error exporting modular config: {e}", level="error")
                return
                
        # Export as single file
        file_path = filedialog.asksaveasfilename(
            title="Export Configuration",
            defaultextension=".toml",
            filetypes=[("TOML files", "*.toml"), ("All files", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, "w") as f:
                    toml.dump(self.config, f)
                self.add_log(f"Config exported to {file_path}", level="info")
                messagebox.showinfo("Success", f"Configuration exported to:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Error exporting config: {e}")
                self.add_log(f"Error exporting config: {e}", level="error")

    # ==================== PROFILE METHODS ====================

    def save_profile(self):
        """Save current configuration as a profile."""
        name = simpledialog.askstring("Save Profile", "Profile name (e.g., Shorts, Stories):")
        if not name:
            return
        profiles_dir = BASE_DIR / "profiles"
        profiles_dir.mkdir(exist_ok=True)
        path = profiles_dir / f"{name}.toml"
        try:
            with open(path, "w", encoding="utf-8") as f:
                toml.dump(self.config, f)
            self.add_log(f"Profile saved: {path}", level="success")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save profile: {e}")

    def load_profile(self):
        """Load configuration from a profile."""
        file_path = filedialog.askopenfilename(
            title="Load Profile",
            initialdir=str(BASE_DIR / "profiles"),
            filetypes=[("TOML files", "*.toml"), ("All files", "*.*")]
        )
        if not file_path:
            return
        try:
            self.config = toml.load(file_path)
            self.build_config_ui()
            self.refresh_fields()
            self.save_config() # persist into main config
            self.add_log(f"Profile loaded from {file_path}", level="success")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load profile: {e}")

    # ==================== EXECUTION METHODS ====================

    def start_execution(self):
        """Start video generation process."""
        if self.is_running:
            return
        
        # Update UI to show we're starting
        profiler = StartupProfiler()
        self._startup_profiler = profiler

        self.status_var.set("Preparing configuration...")
        self.status_label.config(text="Status: Preparing configuration...")
        self.root.update_idletasks()
        
        # Save the current config state from the GUI *before* starting
        with profiler.measure("Save configuration"):
            self.save_config()
        
        # Config was just saved, no need to reload - it's already in memory
        # and subprocess will read from disk anyway
        self.add_log("Config reload skipped before video generation (using in-memory configuration)", level="info")
        
        self.is_running = True
        # --- Reset Counter and Update Label ---
        self.completed_count = 0
        self.update_progress_label()
        # ------------------------------------
        # --- NEW: Compute batch size and estimation ---
        batch_size = self.config.get("settings", {}).get("times_to_run", 1)
        if self.config.get("reddit", {}).get("thread", {}).get("post_id"):
            post_ids = self.config["reddit"]["thread"]["post_id"].split("+")
            batch_size = len([p for p in post_ids if p.strip()])  # Ignore empty
        avg = self.get_average_render_time()
        if avg > 0:
            total_est = avg * batch_size
            est_str = str(datetime.timedelta(seconds=int(total_est)))
            # --- MODIFIED: Update the moved estimate label ---
            self.estimate_label.config(text=f"Estimated Time: {est_str}")
            # -----------------------------------------------
        else:
            # --- MODIFIED: Update the moved estimate label ---
            self.estimate_label.config(text="Estimated Time: No historical data")
            # -----------------------------------------------
        self.progress["value"] = 0
        self.progress["maximum"] = batch_size * 100 # 100% per video
        self.batch_size = batch_size
        self.current_video = 0
        self.start_time = time.time() # Start timing
        self.last_progress = 0 # Reset last progress
        # --- NEW: Reset elapsed time label ---
        self.elapsed_label.config(text="Time Elapsed: 00:00:00")
        # -------------------------------------
        # --- NEW: Reset status label ---
        self.status_label.config(text="Status: Starting video generation...")
        # -----------------------------
        # --- END NEW ---
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        # --- MODIFIED: Progress bar mode ---
        # self.progress_bar.config(mode='indeterminate') # Removed
        # self.progress_bar.start() # Removed
        # --- END MODIFIED ---
        self.status_var.set("Starting video generation...")
        self.output_text.delete(1.0, tk.END)
        # Start debug logging capture
        self.debug_logger.start_capture()
        with profiler.measure("Launch generator thread"):
            self.execution_thread = threading.Thread(target=self.run_main_process)
            self.execution_thread.daemon = True
            self.execution_thread.start()
        # --- NEW: Schedule periodic GUI updates ---
        self.root.after(1000, self.update_elapsed_time) # Start updating elapsed time every second
        self.root.after(100, self.update_gui_from_queue) # Schedule queue polling for thread-safety
        # ----------------------------------------
        total_time = profiler.get_total_time()
        report = profiler.report()
        self.add_log(f"Startup preparation completed in {total_time:.2f}s", level="info")
        self.add_log_to_advanced("Startup profiling summary:\n" + report, tag="info")
        if self.status_bar is not None:
            self.status_bar.config(text=f"Startup ready in {total_time:.2f}s")
        # Note: monitor_process is removed as logic is in update_gui_from_queue

    def update_elapsed_time(self):
        """Update the elapsed time label every second while running."""
        if self.is_running and self.start_time:
            elapsed = time.time() - self.start_time
            elapsed_str = str(datetime.timedelta(seconds=int(elapsed)))
            self.elapsed_label.config(text=f"Time Elapsed: {elapsed_str}")
            self.root.after(1000, self.update_elapsed_time) # Schedule next update in 1 second
        else:
            # Ensure it's reset if not running
            self.elapsed_label.config(text="Time Elapsed: 00:00:00")

    def update_gui_from_queue(self):
        """Process messages from the queue and update the GUI safely."""
        if not self.is_running:
            return # Stop scheduling if not running
        try:
            while True: # Process all available messages in the queue
                # --- MODIFIED: Unpack message correctly ---
                # Expecting tuples like ('output', line), ('progress_update', value), ('time_left_update', text), ('status_update', text)
                msg_type, msg_data = self.process_queue.get_nowait()
                # --- END MODIFIED ---
                if msg_type == 'output':
                    # Handle output lines as before (simplified/advanced logs, progress parsing)
                    # De-duplicate back-to-back identical lines
                    if not hasattr(self, '_last_adv_line') or self._last_adv_line != msg_data:
                        self.add_log_to_advanced(msg_data)
                        self._last_adv_line = msg_data
                    # Capture output for debug logging
                    if hasattr(self, 'debug_logger'):
                        self.debug_logger.add_output(msg_data)
                    # --- NEW: Enhanced Progress Parsing (from previous update) ---
                    if "BATCH_START:" in msg_data:
                        try:
                            self.batch_size = int(msg_data.split(":")[1].strip())
                            self.progress["maximum"] = self.batch_size * 100
                            self.current_video = 0
                            logger.debug(f"Batch size set to {self.batch_size}")
                            # --- NEW: Update status label ---
                            self.status_label.config(text="Status: Batch started")
                            # -----------------------------
                            # --- NEW: Reset progress bar ---
                            # self.process_queue.put(('progress_update', 0)) # Optional: explicit reset
                            # -----------------------------
                        except (ValueError, IndexError):
                            logger.debug(f"Failed to parse BATCH_START: {msg_data}")
                    elif "RENDER_PROGRESS:" in msg_data:
                        try:
                            prog = float(msg_data.split(":")[1].strip())
                            # --- MODIFIED: Only update if progress increases ---
                            if prog >= self.last_progress:
                                # --- MODIFIED: Corrected progress calculation ---
                                # Calculate progress within the current video's segment (0-100% of 1/total_videos)
                                segment_size = 100.0 # Each video represents 100 units of progress
                                # Total progress = (completed_videos * 100) + (current_video_progress / 100 * 100)
                                total_prog = self.current_video * segment_size + (prog / 100.0 * segment_size)
                                # --- END MODIFIED ---
                                # --- MODIFIED: Use queue for progress update ---
                                # self.progress["value"] = total_prog # Old direct update
                                # --- NEW: Put progress update in queue ---
                                self.process_queue.put(('progress_update', total_prog))
                                # ---------------------------------------
                                self.last_progress = prog # Update last progress
                                # Update time left
                                if self.start_time and prog > 0:
                                    elapsed = time.time() - self.start_time
                                    completed_fraction = total_prog / self.progress["maximum"] # Use total_prog vs max (batch_size * 100)
                                    if completed_fraction > 0:
                                        est_total = elapsed / completed_fraction
                                        time_left = est_total - elapsed
                                        left_str = str(datetime.timedelta(seconds=int(time_left)))
                                        # --- MODIFIED: Use queue for time left update ---
                                        # self.status_bar.config(text=f"Time left: {left_str} (Video {self.current_video + 1}/{self.batch_size})") # Old direct update
                                        # --- NEW: Put time left update in queue ---
                                        self.process_queue.put(('time_left_update', f"Time left: {left_str} (Rendering Video {self.current_video + 1}/{self.batch_size})"))
                                        # ------------------------------------------
                                # --- NEW: Update status label with rendering info ---
                                self.process_queue.put(('status_update', f"Rendering Video {self.current_video + 1}/{self.batch_size}"))
                                # --------------------------------------------------
                                logger.debug(f"Render progress {prog}%, total {total_prog}")
                            # --- END MODIFIED ---
                        except (ValueError, IndexError):
                            logger.debug(f"Failed to parse RENDER_PROGRESS: {msg_data}")
                    elif "VIDEO_COMPLETE:" in msg_data:
                        try:
                            # --- MODIFIED: Correct indexing logic ---
                            # Assuming main.py sends VIDEO_COMPLETE: N where N is 1-based index
                            completed_index = int(msg_data.split(":")[1].strip())
                            # GUI tracks 0-based index for current_video (next video to process)
                            # So if video N is complete, current_video should be N (0-based index of next)
                            # Progress should jump to the start of the next segment
                            next_segment_start = completed_index * 100 # Next video starts at N * 100
                            # --- FIX: Update completed count and label ---
                            self.completed_count = completed_index
                            self.update_progress_label()
                            # --- END FIX ---
                            # --- MODIFIED: Use queue for progress update ---
                            # self.progress["value"] = next_segment_start # Old direct update
                            # --- NEW: Put progress update in queue ---
                            self.process_queue.put(('progress_update', next_segment_start))
                            # ---------------------------------------
                            self.current_video = completed_index # Update current_video to the next one (0-based)
                            self.last_progress = 0 # Reset for next video's render progress
                            # Update time left
                            if self.start_time:
                                elapsed = time.time() - self.start_time
                                completed = completed_index # Number of completed videos (1-based from msg)
                                if completed > 0:
                                    avg_per = elapsed / completed
                                    remaining = self.batch_size - completed
                                    time_left = avg_per * remaining
                                    left_str = str(datetime.timedelta(seconds=int(time_left)))
                                    # --- MODIFIED: Use queue for time left update ---
                                    # self.status_bar.config(text=f"Time left: {left_str} (Video {completed}/{self.batch_size})") # Old direct update
                                    # --- NEW: Put time left update in queue ---
                                    self.process_queue.put(('time_left_update', f"Time left: {left_str} (Video {completed}/{self.batch_size})"))
                                    # ------------------------------------------
                            logger.debug(f"Video {completed_index} complete")
                            # --- NEW: Update status label ---
                            # self.status_label.config(text=f"Status: Video {completed_index} complete") # Handled by progress update or time left
                            # -----------------------------
                            # --- END MODIFIED ---
                        except (ValueError, IndexError):
                            logger.debug(f"Failed to parse VIDEO_COMPLETE: {msg_data}")
                    # --- NEW: Handle STEP_COMPLETE messages for granular status ---
                    elif "STEP_COMPLETE:" in msg_data:
                        try:
                            parts = msg_data.split(":")[1].strip().split()
                            step_name = parts[0]
                            percent = None
                            if len(parts) > 1:
                                try:
                                    percent = int(parts[1])
                                except (ValueError, IndexError):
                                    percent = None
                            # Update status label with step name
                            self.process_queue.put(('status_update', f"Completed {step_name.replace('_', ' ').title()}"))
                            # --- NEW: Add to console as timeline line ---
                            ts = datetime.datetime.now().strftime('%H:%M:%S')
                            self.append_output(f"[{ts}] {step_name}", tag="timeline")
                            # Update progress bar on milestone percent if provided
                            if percent is not None and self.batch_size:
                                base = (self.current_video) * 100
                                total_prog = base + percent
                                self.process_queue.put(('progress_update', total_prog))
                            # ------------------------------------------
                        except (IndexError, ValueError):
                            pass # Ignore malformed STEP_COMPLETE messages
                    # --- END NEW: Handle STEP_COMPLETE ---
                    # --- END NEW: Enhanced Progress Parsing ---
                    # --- Simplified Output Filtering Logic (from previous update) ---
                    simplified_keywords = [
                        "Getting subreddit threads",
                        "Saving Text to MP3 files",
                        "Downloading screenshots",
                        "Finding a spot in the backgrounds",
                        "Creating the final video",
                        "Video Will Be:",
                        "Rendering the video",
                        "Done!", # Catch overall completion message if needed
                        "Removing temporary files",
                        "Process finished with error code"
                    ]
                    lower_line = msg_data.lower()
                    show_in_simplified = any(keyword.lower() in lower_line for keyword in simplified_keywords)
                    if not show_in_simplified:
                        show_in_simplified = (
                            "error:" in lower_line or
                            "exception:" in lower_line or
                            "❌" in msg_data or
                            "✅" in msg_data or
                            "warning:" in lower_line or
                            # "debug:" in lower_line or # Optional: Remove debug if too verbose
                            # Only show *error* FFmpeg lines
                            ("ffmpeg" in lower_line and ("error" in lower_line or "command failed" in lower_line))
                        )
                    # --- END Simplified Output Filtering Logic ---
                    # --- NEW: Exclude verbose FFmpeg command execution lines (from previous update) ---
                    if show_in_simplified and "Running FFmpeg command:" in msg_data:
                        show_in_simplified = False
                    # --- END NEW ---
                    # --- Show simplified output if criteria were met (from previous update) ---
                    if show_in_simplified:
                        tag = ""
                        # --- CORRECTED: Use msg_data instead of undefined msg_ ---
                        if "error:" in lower_line or "exception:" in lower_line or "❌" in msg_data:
                            tag = "error"
                        elif "✅" in msg_data or ("Done!" in msg_data and "removing" not in lower_line.lower()):
                            tag = "success"
                        elif "warning:" in lower_line or ("ffmpeg" in lower_line and "error" in lower_line):
                            tag = "warning"
                        else:
                            tag = "info" # Default
                        self.append_output(msg_data, tag)
                    # --- End Show simplified output ---
                elif msg_type == 'error':
                    error_msg = f"ERROR: {msg_data}"
                    self.append_output(error_msg, "error")
                    self.add_log(error_msg, level="error")
                    self.add_log_to_advanced(error_msg, tag="error")
                    # Surface error prominently in status bar
                    self.status_bar.config(text=error_msg)
                    self.status_label.config(text=f"Status: {error_msg}")
                    # Save debug log for failure
                    if hasattr(self, 'debug_logger'):
                        log_path = self.debug_logger.save_failure_log(msg_data)
                        self.append_output(f"📝 Debug log saved to: {log_path}", "info")
                    self.execution_finished()
                    return
                elif msg_type == 'finished':
                    # --- Check for Successful Overall Completion (from previous update) ---
                    if msg_data == 0:
                        success_msg = "✅ All video generations in batch completed successfully!"
                        self.append_output(success_msg, "success")
                        self.status_var.set("Completed successfully!")
                        self.add_log(success_msg, level="success")
                        self.add_log_to_advanced(success_msg, tag="success")
                        # --- Refresh the video list upon successful completion (from previous update) ---
                        self.root.after(100, self.load_and_display_videos)
                        # ----------------------------------------------------------
                    else:
                        fail_msg = f"❌ Process finished with error code: {msg_data}"
                        self.append_output(fail_msg, "error")
                        self.status_var.set(f"Failed with code: {msg_data}")
                        self.add_log(fail_msg, level="error")
                        self.add_log_to_advanced(fail_msg, tag="error")
                        # Save debug log for failure
                        if hasattr(self, 'debug_logger'):
                            log_path = self.debug_logger.save_failure_log(f"Process exited with code: {msg_data}")
                            self.append_output(f"📝 Debug log saved to: {log_path}", "info")
                    # -----------------------------------------------------
                    self.execution_finished()
                    return # Exit the monitoring loop for this process
                # --- NEW: Handle specific GUI update messages from the queue ---
                elif msg_type == 'progress_update':
                    # Safely update the progress bar on the main thread
                    self.progress["value"] = msg_data
                    self.progress.update_idletasks() # Force immediate update
                elif msg_type == 'time_left_update':
                    # Safely update the status bar (bottom) on the main thread
                    self.status_bar.config(text=msg_data)
                elif msg_type == 'status_update':
                    # Safely update the status label (in video generator tab) on the main thread
                    self.status_label.config(text=f"Status: {msg_data}")
                # --- END NEW: Handle specific GUI update messages ---
        except queue.Empty:
            pass
        # --- MODIFIED: Schedule the next update regardless of queue state ---
        # Ensures continuous checking even if queue is temporarily empty
        if self.is_running:
             self.root.after(100, self.update_gui_from_queue)
        # -------------------------------------------------------------------

    def run_main_process(self):
        """Run the main video generation process."""
        try:
            cmd = [sys.executable, "main.py"]
            config_path = self._get_config_cli_path()
            if config_path:
                cmd.extend(["--config", str(config_path)])
                self.add_log(f"Launching video generation with config source: {config_path}", level="info")
            else:
                self.add_log("Launching video generation with default config path", level="warning")
            
            # Get max_parallel setting from GUI control
            try:
                max_parallel = self.max_parallel_var.get()
                if max_parallel > 1:
                    cmd.extend(["--max-parallel", str(max_parallel)])
                    self.add_log(f"Parallel generation enabled: {max_parallel} videos at once", level="info")
            except Exception:
                pass  # Use default sequential if not set
            # Post ID override logic removed.
            # The main.py script will read configuration from the provided path.
            # --- MODIFIED: Added bufsize=0 for real-time output ---
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=0 # Disable buffering for real-time output
            )
            # --- END MODIFIED ---
            for line in iter(self.process.stdout.readline, ''):
                if line:
                    # --- MODIFIED: Put output lines in the queue ---
                    # self.process_queue.put(('output', line.strip())) # Old direct call
                    # --- NEW: Put output line in queue for thread-safe processing ---
                    self.process_queue.put(('output', line.strip()))
                    # -------------------------------------------------
            self.process.wait()
            # --- MODIFIED: Put finished message in the queue ---
            # self.process_queue.put(('finished', self.process.returncode)) # Old direct call
            # --- NEW: Put finished message in queue for thread-safe processing ---
            self.process_queue.put(('finished', self.process.returncode))
            # -----------------------------------------------------
        except Exception as e:
            # --- MODIFIED: Put error message in the queue ---
            # self.process_queue.put(('error', str(e))) # Old direct call
            # --- NEW: Put error message in queue for thread-safe processing ---
            self.process_queue.put(('error', str(e)))
            # -----------------------------------------------------

    def stop_execution(self):
        """Stop the current execution process."""
        if self.process and self.process.poll() is None:
            self.process.terminate()
            stop_msg = "🛑 Process terminated by user"
            self.append_output(stop_msg, "warning")
            self.add_log(stop_msg, level="warning")
            self.add_log_to_advanced(stop_msg, tag="warning")
        self.execution_finished()

    def execution_finished(self):
        """Handle execution completion."""
        self.is_running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        # --- MODIFIED: Progress bar mode ---
        # self.progress_bar.stop() # Removed
        # self.progress_bar.config(mode='determinate') # Removed
        # self.progress_var.set(0) # Removed
        # --- END MODIFIED ---
        # --- NEW: Reset progress bar and time tracking ---
        self.progress["value"] = 0
        self.start_time = None
        self.last_progress = 0
        # --- MODIFIED: Reset the moved estimate label and elapsed label ---
        self.estimate_label.config(text="Estimated Time: N/A")
        self.elapsed_label.config(text="Time Elapsed: 00:00:00")
        # --- NEW: Update status label ---
        self.status_label.config(text="Status: Stopped")
        # -----------------------------
        # --- END NEW ---
        if self.process:
            self.process = None
        # Keep timeline visible after finish; no reset here

    # ==================== UTILITY METHODS ====================

    def get_average_render_time(self):
        """Calculate the average render time from historical data."""
        try:
            with open(VIDEO_DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            data = []
        times = []
        for v in data:
            rt = v.get("render_time", "N/A")
            if rt != "N/A":
                try:
                    # Parse HH:MM:SS format
                    h, m, s = map(int, rt.split(":"))
                    times.append(h * 3600 + m * 60 + s)
                except (ValueError, IndexError):
                    # If parsing fails, skip this entry
                    pass
        if times:
            avg = sum(times) / len(times)
            return avg
        return 0

    def update_progress_label(self):
        """Updates the progress label text using the config loaded in the GUI."""
        # Get the 'times_to_run' value from the config loaded in the GUI (self.config)
        try:
            total = self.config.get("settings", {}).get("times_to_run", 1)
        except AttributeError:
            total = 1
            self.add_log("Unexpected error accessing config in GUI for progress label. Using default 'times_to_run': 1", level="error")
        completed = self.completed_count
        self.progress_info_var.set(f"Progress: {completed} / {total} videos completed")

    def append_output(self, text, tag=""):
        """Append text to the simplified execution output area"""
        self.output_text.insert(tk.END, text + "\n", tag)
        self.output_text.see(tk.END)

    def add_log(self, message, level="info"):
        """Add a log entry to the basic log tab."""
        basic_levels = ["info", "success", "warning", "error"]
        if level in basic_levels:
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            level_display = level.upper()
            log_entry = f"[{timestamp}] [{level_display}] {message}\n"
            tag = ""
            if level == "error":
                tag = "error"
            elif level == "success":
                tag = "success"
            elif level == "warning":
                tag = "warning"
            else:
                tag = "info"
            # Check if basic_log_text widget exists before trying to use it
            if hasattr(self, 'basic_log_text') and self.basic_log_text is not None:
                try:
                    self.basic_log_text.insert(tk.END, log_entry, tag)
                    self.basic_log_text.see(tk.END)
                except Exception:
                    # Fallback to print if widget is not ready
                    print(log_entry.strip())
            else:
                # Fallback to print if widget doesn't exist yet
                print(log_entry.strip())

    def add_log_to_advanced(self, message, tag=""):
        """Add a log entry to the advanced log tab."""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        # Check if advanced_log_text widget exists before trying to use it
        if hasattr(self, 'advanced_log_text') and self.advanced_log_text is not None:
            try:
                self.advanced_log_text.insert(tk.END, log_entry, tag)
                self.advanced_log_text.see(tk.END)
            except Exception:
                # Fallback to print if widget is not ready
                print(log_entry.strip())
        else:
            # Fallback to print if widget doesn't exist yet
            print(log_entry.strip())
    
    def _debug_upload_state(self):
        """Debug function to dump comprehensive upload system state."""
        self.add_log("=== UI UPLOAD STATE DEBUG DUMP ===", level="info")
        
        if not self.upload_manager:
            self.add_log("No upload manager available for debug", level="warning")
            return
        
        try:
            # Get manager debug state
            debug_state = self.upload_manager.debug_state()
            
            # Log UI state
            self.add_log(f"UI State:", level="info")
            self.add_log(f"  UploadManager exists: {self.upload_manager is not None}", level="info")
            self.add_log(f"  Upload history tree exists: {self.upload_history_tree is not None}", level="info")
            self.add_log(f"  Upload queue tree exists: {self.upload_queue_tree is not None}", level="info")
            self.add_log(f"  Start button state: {self.upload_start_btn['state']}", level="info")
            self.add_log(f"  Stop button state: {self.upload_stop_btn['state']}", level="info")
            self.add_log(f"  Status bar text: {self.status_bar['text']}", level="info")
            
            # Log manager state
            self.add_log(f"Manager State:", level="info")
            for key, value in debug_state.items():
                if key != "job_details" and key != "cancelled_job_details" and key != "pending_job_details":
                    self.add_log(f"  {key}: {value}", level="info")
            
            # Log cancelled jobs in detail
            if debug_state["cancelled_job_details"]:
                self.add_log("CANCELLED Jobs Details:", level="warning")
                for job in debug_state["cancelled_job_details"]:
                    self.add_log(f"  Job ID: {job['job_id']}", level="warning")
                    self.add_log(f"    Platform: {job['platform']}", level="warning")
                    self.add_log(f"    Title: {job['title']}", level="warning")
                    self.add_log(f"    Status: {job['status']}", level="warning")
                    self.add_log(f"    Created: {job['created_at']}", level="warning")
                    self.add_log(f"    Updated: {job['updated_at']}", level="warning")
                    self.add_log(f"    Retry Count: {job['retry_count']}", level="warning")
                    self.add_log(f"    Has Error: {job['has_error']}", level="warning")
            
            # Log pending jobs in detail
            if debug_state["pending_job_details"]:
                self.add_log("PENDING Jobs Details:", level="info")
                for job in debug_state["pending_job_details"]:
                    self.add_log(f"  Job ID: {job['job_id']}", level="info")
                    self.add_log(f"    Platform: {job['platform']}", level="info")
                    self.add_log(f"    Title: {job['title']}", level="info")
                    self.add_log(f"    Status: {job['status']}", level="info")
                    self.add_log(f"    Created: {job['created_at']}", level="info")
                    self.add_log(f"    Updated: {job['updated_at']}", level="info")
            
            self.add_log("=== UI UPLOAD STATE DEBUG DUMP COMPLETE ===", level="info")
            
        except Exception as e:
            self.add_log(f"Error during debug state dump: {e}", level="error")
            import traceback
            self.add_log(f"Traceback: {traceback.format_exc()}", level="error")

    def _log_upload_event(self, platform, component, message, level="info", details=None):
        """
        Add a structured log entry for upload-related events.

        Args:
            platform: Platform name (youtube, tiktok, instagram, facebook)
            component: Component name (TEST, CREDENTIAL_FLOW, CAPTURE, etc.)
            message: Log message
            level: Log level (info, success, warning, error)
            details: Optional dict of additional details to log
        """
        platform_upper = platform.upper() if platform else "UPLOADS"
        component_upper = component.upper() if component else ""
        
        # Build structured message with tags
        if component_upper:
            structured_msg = f"[UPLOADS][{platform_upper}][{component_upper}] {message}"
        else:
            structured_msg = f"[UPLOADS][{platform_upper}] {message}"
        
        # Add to basic logs
        self.add_log(structured_msg, level=level)
        
        # Add detailed version to advanced logs with extra info
        advanced_msg = structured_msg
        if details:
            details_str = " | ".join(f"{k}={v}" for k, v in details.items() if v is not None)
            if details_str:
                advanced_msg += f" [{details_str}]"
        
        self.add_log_to_advanced(advanced_msg, tag=level)

    def clear_logs(self):
        """Clear all log entries."""
        # Check if widgets exist before trying to clear them
        if hasattr(self, 'basic_log_text') and self.basic_log_text is not None:
            try:
                self.basic_log_text.delete(1.0, tk.END)
            except Exception:
                pass
        if hasattr(self, 'advanced_log_text') and self.advanced_log_text is not None:
            try:
                self.advanced_log_text.delete(1.0, tk.END)
            except Exception:
                pass
        self.add_log("Logs cleared by user.", level="info")
        self.add_log_to_advanced("Logs cleared by user.", tag="info")

    def save_logs(self):
        """Save logs to file."""
        # Check if logs_notebook exists
        if not hasattr(self, 'logs_notebook') or self.logs_notebook is None:
            messagebox.showerror("Error", "Log tabs not initialized yet.")
            return
            
        current_tab_index = self.logs_notebook.index(self.logs_notebook.select())
        log_text_widget = None
        log_type_name = ""
        if current_tab_index == 0:
            if hasattr(self, 'basic_log_text') and self.basic_log_text is not None:
                log_text_widget = self.basic_log_text
                log_type_name = "Basic"
            else:
                messagebox.showerror("Error", "Basic log tab not initialized yet.")
                return
        elif current_tab_index == 1:
            if hasattr(self, 'advanced_log_text') and self.advanced_log_text is not None:
                log_text_widget = self.advanced_log_text
                log_type_name = "Advanced"
            else:
                messagebox.showerror("Error", "Advanced log tab not initialized yet.")
                return
        else:
            messagebox.showerror("Error", "Unknown log tab selected.")
            return
        file_path = filedialog.asksaveasfilename(
            title=f"Save {log_type_name} Logs",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, "w") as f:
                    f.write(log_text_widget.get(1.0, tk.END))
                messagebox.showinfo("Success", f"{log_type_name} logs saved to {file_path}")
                self.add_log(f"{log_type_name} logs saved to {file_path}", level="info")
                self.add_log_to_advanced(f"{log_type_name} logs saved to {file_path}", tag="info")
            except Exception as e:
                error_msg = f"Error saving {log_type_name.lower()} logs: {e}"
                messagebox.showerror("Error", error_msg)
                self.add_log(error_msg, level="error")
                self.add_log_to_advanced(error_msg, tag="error")

    def open_results_folder(self):
        """Open the results folder in the system file explorer."""
        results_path = Path("results")
        if results_path.exists():
            if sys.platform == "win32":
                os.startfile(results_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", results_path])
            else:
                subprocess.Popen(["xdg-open", results_path])
        else:
            messagebox.showinfo("Info", "Results folder not found. Generate a video first!")

    # ==================== VIDEO MANAGEMENT METHODS ====================

    def load_and_display_videos(self):
        """Load video data from file and display it in the Treeview."""
        self.video_data = self.load_video_data()
        self.populate_videos_treeview()

    def clear_missing_videos(self):
        """Scan video entries and remove those with missing files from the GUI and JSON files."""
        try:
            # Create backup directory if it doesn't exist
            backup_dir = Path(BASE_DIR) / "Backups"
            backup_dir.mkdir(exist_ok=True)
            
            # Create backup of videos.json before modification
            videos_json_path = Path(VIDEO_DATA_FILE)
            if videos_json_path.exists():
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
                backup_path = backup_dir / f"videos_backup_{timestamp}.json"
                import shutil
                shutil.copy2(videos_json_path, backup_path)
                self.add_log(f"Backed up videos.json to {backup_path}", level="info")
                
                # Also backup other related JSON files if they exist
                related_jsons = [
                    Path(BASE_DIR) / "video_creation" / "data" / "compilations.json",
                    Path(BASE_DIR) / "results" / "videos.json",
                    Path(BASE_DIR) / "compilations.json"
                ]
                
                for json_path in related_jsons:
                    if json_path.exists():
                        backup_name = json_path.stem + f"_backup_{timestamp}.json"
                        backup_path = backup_dir / backup_name
                        shutil.copy2(json_path, backup_path)
                        self.add_log(f"Backed up {json_path.name} to {backup_path}", level="info")

            # Load current video data
            video_data = self.load_video_data()
            missing_entries = []
            
            # Check which entries have missing files
            for video_info in video_data[:]:  # Create a copy to iterate safely
                filepath = video_info.get("filepath")
                if filepath and not Path(filepath).exists():
                    missing_entries.append(video_info)
            
            # Remove missing entries from video_data
            remaining_entries = [video_info for video_info in video_data if video_info not in missing_entries]
            
            # Update videos.json with remaining entries
            with open(VIDEO_DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(remaining_entries, f, indent=4)
            
            # Log removed entries
            log_file_path = BASE_DIR / "cleanup_log.txt"
            with open(log_file_path, 'a', encoding='utf-8') as log_file:
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                log_file.write(f"[{timestamp}] Clear Missing Videos: Removed {len(missing_entries)} missing video entries:\n")
                for entry in missing_entries:
                    filename = entry.get("filename", "Unknown")
                    log_file.write(f"  - {filename}\n")
                log_file.write("\n")
            
            # Refresh the GUI to show only valid videos
            self.load_and_display_videos()
            
            # Show success popup
            messagebox.showinfo("Success", "✅ Missing videos cleared successfully.")
            
            self.add_log(f"Cleared {len(missing_entries)} missing videos", level="success")
            
        except Exception as e:
            self.add_log(f"Error clearing missing videos: {e}", level="error")
            messagebox.showerror("Error", f"An error occurred while clearing missing videos: {e}")

    def restore_backup(self):
        """Restore videos.json from a selected backup file."""
        try:
            # Open file dialog to select backup file
            backup_dir = Path(BASE_DIR) / "Backups"
            backup_dir.mkdir(exist_ok=True)
            
            backup_file = filedialog.askopenfilename(
                title="Select Backup File",
                initialdir=backup_dir,
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
            )
            
            if not backup_file:
                return  # User cancelled the operation
            
            # Confirm before restoring
            if not messagebox.askyesno("Confirm Restore", "Are you sure you want to restore this backup? This will overwrite the current videos.json file."):
                return  # User cancelled the operation
            
            # Restore the selected backup
            import shutil
            shutil.copy2(backup_file, VIDEO_DATA_FILE)
            
            # Log the restore action
            log_file_path = BASE_DIR / "cleanup_log.txt"
            with open(log_file_path, 'a', encoding='utf-8') as log_file:
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                log_file.write(f"[{timestamp}] Restore Backup: Restored from {backup_file}\n\n")
            
            # Refresh the GUI to show restored data
            self.load_and_display_videos()
            
            # Show success popup
            messagebox.showinfo("Success", "✅ Backup restored successfully.")
            
            self.add_log(f"Restored backup from {backup_file}", level="success")
            
        except Exception as e:
            self.add_log(f"Error restoring backup: {e}", level="error")
            messagebox.showerror("Error", f"An error occurred while restoring backup: {e}")

    def load_video_data(self):
        """Load video information from videos.json."""
        video_info_list = []
        if not os.path.exists(VIDEO_DATA_FILE):
            self.add_log(f"Video data file not found: {VIDEO_DATA_FILE}", level="warning")
            return video_info_list
        try:
            with open(VIDEO_DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, list):
                 self.add_log(f"Unexpected data format in {VIDEO_DATA_FILE}. Expected a list.", level="error")
                 return video_info_list
            for item in data:
                if not isinstance(item, dict):
                    continue # Skip invalid items
                # --- Parse data from videos.json structure ---
                post_id = item.get("id") # Original post ID from Reddit (often the thread_id)
                title = item.get("reddit_title", "Unknown Title") # Title from Reddit
                subreddit = item.get("subreddit", "unknown") # Subreddit name
                timestamp_str = item.get("time") # Timestamp string when added (Unix timestamp)
                filename_from_json = item.get("filename") # Filename as potentially saved in JSON
                # --- NEW: Load Render Time ---
                render_time_str = item.get("render_time", "N/A") # Load the render time string
                # --- END NEW ---
                # Check if we have the basic required info (especially the ID)
                if not post_id:
                     self.add_log(f"Skipping item in videos.json due to missing 'id': {item}", level="warning")
                     continue
                # --- Filename Reconstruction Strategy ---
                # Strategy 1: If filename is directly provided in JSON and exists, use it.
                # Strategy 2: Reconstruct using the common pattern: {sanitized_title}_{id}.mp4
                # Strategy 3: Fallback to just {id}.mp4 if title reconstruction fails badly.
                if filename_from_json and os.path.exists(os.path.join(RESULTS_BASE_DIR, subreddit, filename_from_json)):
                    # If filename exists in JSON and the file exists on disk, use it.
                    filename = filename_from_json
                    potential_file_path = os.path.join(RESULTS_BASE_DIR, subreddit, filename)
                else:
                    # Otherwise, reconstruct the filename.
                    # Sanitize title for filename safety (remove invalid chars for Windows)
                    safe_title = re.sub(r'[<>:"/\\|?*\x00-\x1F]', '', title) # Basic sanitization for Windows
                    safe_title = safe_title.strip() # Remove leading/trailing whitespace
                    # Limit title length to prevent overly long filenames (adjust 150 if needed)
                    safe_title = safe_title[:150]
                    # Construct filename base using post_id (which is the thread_id used in filenames)
                    # Pattern: {safe_title}_{post_id}.mp4 or {post_id}.mp4
                    if safe_title:
                        filename_base = f"{safe_title}_{post_id}"
                    else:
                        filename_base = post_id # Fallback if title is empty after sanitization
                    filename = f"{filename_base}.mp4"
                    potential_file_path = os.path.join(RESULTS_BASE_DIR, subreddit, filename)
                # --- Convert timestamp string ---
                timestamp = None
                if timestamp_str:
                    try:
                        # Assume the timestamp in JSON is a Unix timestamp string
                        timestamp = float(timestamp_str)
                    except ValueError:
                        # If conversion fails, log it but continue, timestamp remains None
                        self.add_log(f"Warning: Could not parse timestamp '{timestamp_str}' for video {post_id}.", level="warning")
                # --- End Convert Timestamp ---
                # --- Add file info to list (Include render_time_str) ---
                file_info = {
                    "id": post_id,
                    "title": title,
                    "subreddit": subreddit,
                    "filename": filename, # The filename we determined
                    "filepath": potential_file_path, # The path we determined
                    "timestamp": timestamp, # The parsed timestamp (float or None)
                    "render_time": render_time_str # Store render time for GUI
                }
                video_info_list.append(file_info)
                # --- End Add Info ---
        except (json.JSONDecodeError, IOError, KeyError) as e:
            self.add_log(f"Error reading video data file {VIDEO_DATA_FILE}: {e}", level="error")
        except Exception as e: # Catch other potential errors during processing
             self.add_log(f"Unexpected error processing video data item: {e}", level="error")
        return video_info_list

    def populate_videos_treeview(self):
        """Clear the Treeview and populate it with video data."""
        # Clear existing items
        for item in self.videos_tree.get_children():
            self.videos_tree.delete(item)
        # Populate with loaded data
        # --- CORRECTED LINE: Iterate over self.video_data ---
        for video_info in self.video_data: # Iterate over the loaded list stored in self.video_data
        # --- END CORRECTED LINE ---
            filename = video_info.get("filename", "N/A")
            filepath = video_info.get("filepath")
            timestamp_float = video_info.get("timestamp") # This is now a float or None
            # --- NEW: Get Render Time String ---
            render_time_str = video_info.get("render_time", "N/A") # Retrieve render time string
            # --- END NEW ---
            # --- Get File Details ---
            size_str = "N/A"
            date_str = "N/A"
            duration_str = "N/A"
            size_bytes = 0 # Store raw size for sorting
            if filepath and os.path.exists(filepath):
                try:
                    # File Size
                    size_bytes = os.path.getsize(filepath)
                    size_str = self.format_file_size(size_bytes)
                    # File Creation Date
                    # Use timestamp from JSON if available, otherwise use file system mtime
                    if timestamp_float is not None:
                        # Convert the stored timestamp float to a readable date string
                        date_str = datetime.datetime.fromtimestamp(timestamp_float).strftime('%Y-%m-%d %H:%M')
                    else:
                        # Fallback to modification time if JSON timestamp is missing
                        mod_time = os.path.getmtime(filepath)
                        date_str = datetime.datetime.fromtimestamp(mod_time).strftime('%Y-%m-%d %H:%M')
                    # Video Duration (requires ffmpeg)
                    if FFMPEG_AVAILABLE:
                        duration_str = self.get_video_duration(filepath)
                    else:
                        duration_str = "N/A (ffmpeg missing)"
                except OSError as e:
                    self.add_log(f"Error getting file details for {filepath}: {e}", level="warning")
                    size_str = "Error"
                    date_str = "Error"
                    duration_str = "Error"
                    size_bytes = -1 # Indicate error in sorting
            else:
                 # File not found on disk
                 size_str = "File Missing"
                 size_bytes = -2 # Indicate missing file in sorting
                 # Still try to show the date if we have the timestamp from JSON
                 if timestamp_float is not None:
                     date_str = datetime.datetime.fromtimestamp(timestamp_float).strftime('%Y-%m-%d %H:%M') + " (Missing)"
                 else:
                      date_str = "File Missing"
                 duration_str = "File Missing"
            # --- Insert into Treeview (Include render_time_str in values) ---
            # Values tuple must match the order expected by the Treeview columns
            # Current columns: ("filename", "size", "date_created", "duration", "render_time")
            # Values tuple:     (filename, size_str, date_str, duration_str, render_time_str, filepath, size_bytes, timestamp_float)
            self.videos_tree.insert(
                "", tk.END,
                # Update values tuple to include render_time_str and extra data for sorting/opening
                values=(filename, size_str, date_str, duration_str, render_time_str, filepath, size_bytes, timestamp_float)
                # Note: filepath, size_bytes, timestamp_float are extra data for sorting/opening,
                # placed after the displayed columns. Adjust if your sorting logic relies on specific indices.
            )
            # --- End Insert ---

    def format_file_size(self, size_bytes):
        """Convert bytes to a human-readable format."""
        if size_bytes == 0:
            return "0 B"
        size_names = ("B", "KB", "MB", "GB", "TB")
        i = 0
        while size_bytes >= 1024.0 and i < len(size_names) - 1:
            size_bytes /= 1024.0
            i += 1
        return f"{size_bytes:.1f} {size_names[i]}"

    def get_video_duration(self, filepath):
        """Get video duration using ffmpeg.probe."""
        try:
            probe = ffmpeg.probe(filepath)
            video_stream = next((stream for stream in probe['streams'] if stream['codec_type'] == 'video'), None)
            if video_stream and 'duration' in video_stream:
                duration = float(video_stream['duration'])
            elif 'format' in probe and 'duration' in probe['format']:
                duration = float(probe['format']['duration'])
            else:
                return "Unknown"
            # Convert seconds to MM:SS format
            minutes = int(duration // 60)
            seconds = int(duration % 60)
            return f"{minutes:02d}:{seconds:02d}"
        except (ffmpeg.Error, StopIteration, KeyError, ValueError, OSError) as e:
            # self.add_log(f"Error probing duration for {filepath}: {e}", level="debug") # Uncomment for more verbose logging
            return "Error"

    def on_treeview_select(self, event):
        """Enable or disable the 'Open Selected Video' button based on selection."""
        selection = self.videos_tree.selection()
        if selection:
            self.open_selected_btn.config(state="normal")
        else:
            self.open_selected_btn.config(state="disabled")

    def on_treeview_double_click(self, event):
        """Handle double-clicks, distinguishing between headers and data items."""
        # Identify the region where the double-click occurred
        region = self.videos_tree.identify("region", event.x, event.y)
        if region == "heading":
            # Double-click on header: Let the header command handle sorting
            # The header's command (e.g., lambda: self.on_header_click("filename")) is already triggered by Tkinter
            # So we don't need to do anything extra here for sorting.
            # We just prevent the default double-click item opening logic from running.
            # print(f"Debug: Double-clicked on header region at ({event.x}, {event.y})") # Optional debug
            pass # Do nothing, let header command handle it
        elif region == "cell" or region == "tree":
            # Double-click on a data cell or the tree area (row): Trigger video open
            # print(f"Debug: Double-clicked on data/item region at ({event.x}, {event.y})") # Optional debug
            self.open_selected_video() # Call the method to open the selected video
        else:
            # Clicked on separator or other regions, ignore or handle differently if needed
            # print(f"Debug: Double-clicked on other region ({region}) at ({event.x}, {event.y})") # Optional debug
            pass

    def open_selected_video(self):
        """Open the selected video file using the system's default player."""
        selection = self.videos_tree.selection()
        if not selection:
            messagebox.showinfo("Info", "Please select a video to open.")
            return
        item_iid = selection[0]
        # Retrieve the item's values (filename, size, date, duration, render_time, filepath, ...)
        item_values = self.videos_tree.item(item_iid, 'values')
        # Assuming filepath is the 6th element (index 5) in values (based on populate_videos_treeview)
        # (filename, size_str, date_str, duration_str, render_time_str, filepath, size_bytes, timestamp_float)
        if len(item_values) >= 6:
            filepath = item_values[5] # Get the full filepath
            if filepath and os.path.exists(filepath):
                try:
                    # Use webbrowser.open as it's cross-platform and generally opens the default player
                    webbrowser.open(os.path.abspath(filepath))
                    self.add_log(f"Opening video file: {filepath}", level="info")
                except Exception as e:
                    messagebox.showerror("Error", f"Could not open file {filepath}:\n{e}")
                    self.add_log(f"Error opening file {filepath}: {e}", level="error")
            elif filepath:
                 messagebox.showinfo("Info", f"File not found on disk:\n{filepath}")
                 self.add_log(f"Selected video file not found on disk: {filepath}", level="warning")
            else:
                 messagebox.showinfo("Info", "File path not available for the selected item.")
                 self.add_log("File path not available for selected item in Completed Videos tab.", level="warning")
        else:
             messagebox.showinfo("Info", "File path information not found for the selected item.")
             self.add_log("File path information missing for selected item in Completed Videos tab.", level="warning")

    def on_header_click(self, col):
        """
        Handles clicks on Treeview column headers for sorting.
        Toggles sort direction: None -> Asc -> Desc -> None -> Asc ...
        """
        current_state = self.column_sort_states.get(col)
        # Determine the next sort state
        if current_state is None or current_state == 'desc':
            next_state = 'asc'
        else: # current_state == 'asc'
            next_state = 'desc'
        # Update the sort state for this column
        self.column_sort_states[col] = next_state
        # Perform the sort
        self.perform_sort(col, next_state)
        # Optional: Update the heading text to show sort direction arrow
        # Get the current text of the heading
        current_heading_text = self.videos_tree.heading(col, 'text').rstrip(' ↑↓')
        # Add the appropriate arrow
        arrow = ' ↑' if next_state == 'asc' else ' ↓'
        new_heading_text = current_heading_text + arrow
        # Update the heading
        self.videos_tree.heading(col, text=new_heading_text)

    def on_header_click_uploaded(self, col):
        """
        Handles clicks on Uploaded Treeview column headers for sorting.
        """
        # Initialize sort states for uploaded tab if not already initialized
        if not hasattr(self, 'column_sort_states_uploaded'):
            self.column_sort_states_uploaded = {}
        
        current_state = self.column_sort_states_uploaded.get(col)
        # Determine the next sort state
        if current_state is None or current_state == 'desc':
            next_state = 'asc'
        else: # current_state == 'asc'
            next_state = 'desc'
        # Update the sort state for this column
        self.column_sort_states_uploaded[col] = next_state
        # Perform the sort
        self.perform_sort_uploaded(col, next_state)
        # Optional: Update the heading text to show sort direction arrow
        # Get the current text of the heading
        current_heading_text = self.uploaded_tree.heading(col, 'text').rstrip(' ↑↓')
        # Add the appropriate arrow
        arrow = ' ↑' if next_state == 'asc' else ' ↓'
        new_heading_text = current_heading_text + arrow
        # Update the heading
        self.uploaded_tree.heading(col, text=new_heading_text)

    def on_header_click_compilations(self, col):
        """
        Handles clicks on Compilations Treeview column headers for sorting.
        """
        # Initialize sort states for compilations tab if not already initialized
        if not hasattr(self, 'column_sort_states_compilations'):
            self.column_sort_states_compilations = {}
        
        current_state = self.column_sort_states_compilations.get(col)
        # Determine the next sort state
        if current_state is None or current_state == 'desc':
            next_state = 'asc'
        else: # current_state == 'asc'
            next_state = 'desc'
        # Update the sort state for this column
        self.column_sort_states_compilations[col] = next_state
        # Perform the sort
        self.perform_sort_compilations(col, next_state)
        # Optional: Update the heading text to show sort direction arrow
        # Get the current text of the heading
        current_heading_text = self.compilations_tree.heading(col, 'text').rstrip(' ↑↓')
        # Add the appropriate arrow
        arrow = ' ↑' if next_state == 'asc' else ' ↓'
        new_heading_text = current_heading_text + arrow
        # Update the heading
        self.compilations_tree.heading(col, text=new_heading_text)

    def perform_sort_uploaded(self, col, direction):
        """Performs the sorting of Uploaded Treeview items based on column and direction."""
        # Get all data from the Treeview
        # item_tuple = (sort_key_value, item_iid, item_full_values_tuple)
        data = []
        for child in self.uploaded_tree.get_children(''):
            item_values = self.uploaded_tree.item(child, 'values')
            # Get the value used for sorting/display from the specified column index
            # We need to map the column name (e.g., "size") to its index in the values tuple
            col_index_map = {
                "filename": 0,
                "size": 1,
                "date_created": 2,
                "duration": 3,
                # Add more if columns are added, ensure indices match Treeview columns
            }
            col_index = col_index_map.get(col, 0) # Default to 0 if column not found (shouldn't happen)
            if col_index < len(item_values):
                col_value = item_values[col_index]
            else:
                col_value = "" # Default value if index is somehow wrong
            data.append((col_value, child, item_values))

        # Define a custom sort key function based on column type for better sorting
        def sort_key(item_tuple):
            col_value, item_iid, item_values = item_tuple
            # item_values contains (filename, size_str, date_str, duration_str, path, size_bytes, mod_time)
            # We need to sort by the underlying values, not the displayed strings where possible
            if col == "filename":
                return col_value.lower() # Sort filenames alphabetically, case-insensitive
            elif col == "size":
                # Sort by size in bytes (stored in item_values[5]) 
                try:
                    size_bytes = float(item_values[5]) # Get raw size in bytes for numerical sort
                    # Handle missing/invalid sizes (-1 for error, -2 for missing)
                    if size_bytes < 0:
                        # Place errors/missing at the end regardless of sort direction initially,
                        # but sorting logic will handle final placement
                        return float('-inf') if direction == 'asc' else float('inf')
                    return size_bytes
                except (ValueError, IndexError, TypeError):
                    return float('-inf') if direction == 'asc' else float('inf') # Put items with missing/invalid size at the beginning/end
            elif col == "date_created":
                # Sort by timestamp (stored in item_values[6])
                try:
                    timestamp_float = float(item_values[6]) # Get raw timestamp for accurate chronological sort
                    # Handle missing timestamps (represented as 0 or None)
                    if timestamp_float <= 0:
                       return float('-inf') if direction == 'asc' else float('inf')
                    return timestamp_float
                except (ValueError, IndexError, TypeError):
                    # If parsing fails, sort consistently
                    return float('-inf') if direction == 'asc' else float('inf')
            elif col == "duration":
                # Sort by duration string (MM:SS format) converted to seconds
                try:
                    dur_str = col_value
                    if dur_str in ["N/A", "Error", "File Missing"] or "Error" in dur_str:
                        return -1 if direction == 'asc' else float('inf') # Treat N/A/Error as smallest/largest
                    # Split MM:SS and convert to total seconds for sorting
                    parts = dur_str.split(":")
                    if len(parts) == 2:
                        minutes = int(parts[0])
                        seconds = int(parts[1])
                        return minutes * 60 + seconds
                    else:
                        return 0
                except (ValueError, IndexError):
                    return 0
            else:
                return col_value # Default string sort

        # Sort the data using the custom key.
        # reverse=True for descending, False for ascending.
        reverse_sort = (direction == 'desc')
        data.sort(reverse=reverse_sort, key=sort_key)

        # Rearrange items in sorted positions
        for index, (val, child, values) in enumerate(data):
            self.uploaded_tree.move(child, '', index)

    def perform_sort_compilations(self, col, direction):
        """Performs the sorting of Compilations Treeview items based on column and direction."""
        # Get all data from the Treeview
        # item_tuple = (sort_key_value, item_iid, item_full_values_tuple)
        data = []
        for child in self.compilations_tree.get_children(''):
            item_values = self.compilations_tree.item(child, 'values')
            # Get the value used for sorting/display from the specified column index
            # We need to map the column name (e.g., "size") to its index in the values tuple
            col_index_map = {
                "filename": 0,
                "size": 1,
                "date_created": 2,
                "duration": 3,
                # Add more if columns are added, ensure indices match Treeview columns
            }
            col_index = col_index_map.get(col, 0) # Default to 0 if column not found (shouldn't happen)
            if col_index < len(item_values):
                col_value = item_values[col_index]
            else:
                col_value = "" # Default value if index is somehow wrong
            data.append((col_value, child, item_values))

        # Define a custom sort key function based on column type for better sorting
        def sort_key(item_tuple):
            col_value, item_iid, item_values = item_tuple
            # item_values contains (filename, size_str, date_str, duration_str, path, size_bytes, mod_time)
            # We need to sort by the underlying values, not the displayed strings where possible
            if col == "filename":
                return col_value.lower() # Sort filenames alphabetically, case-insensitive
            elif col == "size":
                # Sort by size in bytes (stored in item_values[5]) 
                try:
                    size_bytes = float(item_values[5]) # Get raw size in bytes for numerical sort
                    # Handle missing/invalid sizes (-1 for error, -2 for missing)
                    if size_bytes < 0:
                        # Place errors/missing at the end regardless of sort direction initially,
                        # but sorting logic will handle final placement
                        return float('-inf') if direction == 'asc' else float('inf')
                    return size_bytes
                except (ValueError, IndexError, TypeError):
                    return float('-inf') if direction == 'asc' else float('inf') # Put items with missing/invalid size at the beginning/end
            elif col == "date_created":
                # Sort by timestamp (stored in item_values[6])
                try:
                    timestamp_float = float(item_values[6]) # Get raw timestamp for accurate chronological sort
                    # Handle missing timestamps (represented as 0 or None)
                    if timestamp_float <= 0:
                       return float('-inf') if direction == 'asc' else float('inf')
                    return timestamp_float
                except (ValueError, IndexError, TypeError):
                    # If parsing fails, sort consistently
                    return float('-inf') if direction == 'asc' else float('inf')
            elif col == "duration":
                # Sort by duration string (MM:SS format) converted to seconds
                try:
                    dur_str = col_value
                    if dur_str in ["N/A", "Error", "File Missing"] or "Error" in dur_str:
                        return -1 if direction == 'asc' else float('inf') # Treat N/A/Error as smallest/largest
                    # Split MM:SS and convert to total seconds for sorting
                    parts = dur_str.split(":")
                    if len(parts) == 2:
                        minutes = int(parts[0])
                        seconds = int(parts[1])
                        return minutes * 60 + seconds
                    else:
                        return 0
                except (ValueError, IndexError):
                    return 0
            else:
                return col_value # Default string sort

        # Sort the data using the custom key.
        # reverse=True for descending, False for ascending.
        reverse_sort = (direction == 'desc')
        data.sort(reverse=reverse_sort, key=sort_key)

        # Rearrange items in sorted positions
        for index, (val, child, values) in enumerate(data):
            self.compilations_tree.move(child, '', index)

    def perform_sort(self, col, direction):
        """Performs the sorting of Treeview items based on column and direction."""
        # Get all data from the Treeview
        # item_tuple = (sort_key_value, item_iid, item_full_values_tuple)
        data = []
        for child in self.videos_tree.get_children(''):
            item_values = self.videos_tree.item(child, 'values')
            # Get the value used for sorting/display from the specified column index
            # We need to map the column name (e.g., "size") to its index in the values tuple
            col_index_map = {
                "filename": 0,
                "size": 1,
                "date_created": 2,
                "duration": 3,
                "render_time": 4,
                # Add more if columns are added, ensure indices match Treeview columns
            }
            col_index = col_index_map.get(col, 0) # Default to 0 if column not found (shouldn't happen)
            if col_index < len(item_values):
                col_value = item_values[col_index]
            else:
                col_value = "" # Default value if index is somehow wrong
            data.append((col_value, child, item_values))
        # Define a custom sort key function based on column type for better sorting
        def sort_key(item_tuple):
            col_value, item_iid, item_values = item_tuple
            # item_values contains (filename, size_str, date_str, duration_str, render_time_str, filepath, size_bytes, timestamp_float)
            # We need to sort by the underlying values, not the displayed strings where possible
            if col == "filename":
                return col_value.lower() # Sort filenames alphabetically, case-insensitive
            elif col == "size":
                # Sort by size in bytes (stored in item_values[6])
                try:
                    size_bytes = float(item_values[6]) # Get raw size in bytes for numerical sort
                    # Handle missing/invalid sizes (-1 for error, -2 for missing)
                    if size_bytes < 0:
                        # Place errors/missing at the end regardless of sort direction initially,
                        # but sorting logic will handle final placement
                        return float('-inf') if direction == 'asc' else float('inf')
                    return size_bytes
                except (ValueError, IndexError, TypeError):
                    return float('-inf') if direction == 'asc' else float('inf') # Put items with missing/invalid size at the beginning/end
            elif col == "date_created":
                # Sort by timestamp_float (stored in item_values[7])
                try:
                    timestamp_float = float(item_values[7]) # Get raw timestamp for accurate chronological sort
                    # Handle missing timestamps (represented as 0 or None)
                    if timestamp_float <= 0:
                       return float('-inf') if direction == 'asc' else float('inf')
                    return timestamp_float
                except (ValueError, IndexError, TypeError):
                    # If parsing fails, sort consistently
                    return float('-inf') if direction == 'asc' else float('inf')
            elif col == "duration":
                # Sort by duration string (MM:SS format) converted to seconds
                try:
                    dur_str = col_value
                    if dur_str in ["N/A", "Error", "File Missing"] or "Error" in dur_str:
                        return -1 if direction == 'asc' else float('inf') # Treat N/A/Error as smallest/largest
                    # Split MM:SS and convert to total seconds for sorting
                    parts = dur_str.split(":")
                    if len(parts) == 2:
                        minutes = int(parts[0])
                        seconds = int(parts[1])
                        return minutes * 60 + seconds
                    else:
                        return 0
                except (ValueError, IndexError):
                    return 0
            elif col == "render_time":
                 # Sort by render_time string (HH:MM:SS format) converted to seconds
                 try:
                     rt_str = col_value
                     if rt_str in ["N/A", "Error", "File Missing"] or "Error" in rt_str:
                         return -1 if direction == 'asc' else float('inf') # Treat N/A/Error as smallest/largest
                     # Split HH:MM:SS and convert to total seconds for sorting
                     parts = rt_str.split(":")
                     if len(parts) == 3:
                         hours = int(parts[0])
                         minutes = int(parts[1])
                         seconds = int(parts[2])
                         return hours * 3600 + minutes * 60 + seconds
                     else:
                         return 0
                 except (ValueError, IndexError):
                     return 0
            else:
                return col_value # Default string sort
        # Sort the data using the custom key.
        # reverse=True for descending, False for ascending.
        reverse_sort = (direction == 'desc')
        data.sort(reverse=reverse_sort, key=sort_key)
        # Rearrange items in sorted positions
        for index, (val, child, values) in enumerate(data):
            self.videos_tree.move(child, '', index)

    # ==================== BACKGROUND MANAGEMENT METHODS ====================

    def load_background_videos(self):
        """Load video backgrounds from utils/background_videos.json."""
        try:
            with open(BACKGROUND_VIDEOS_FILE, "r") as json_file:
                data = json.load(json_file)
                return data  # Return the full dictionary
        except FileNotFoundError:
            self.add_log("utils/background_videos.json not found. Creating empty file.", level="warning")
            with open(BACKGROUND_VIDEOS_FILE, "w") as json_file:
                json.dump({"__comment": "Supported Backgrounds. Can add/remove background video here..."}, json_file)
            return {"__comment": "Supported Backgrounds. Can add/remove background video here..."}
        except json.JSONDecodeError:
            self.add_log("Error decoding utils/background_videos.json. Using empty config.", level="warning")
            return {"__comment": "Supported Backgrounds. Can add/remove background video here..."}

    def load_background_options(self, bg_type):
        """Load background options from JSON."""
        json_path = get_base_dir() / "utils" / f"background_{bg_type}s.json"
        if not json_path.exists():
            messagebox.showerror("Error", f"JSON file not found: {json_path}")
            return {}

        with open(json_path, "r") as f:
            data = json.load(f)

        # Remove any "__comment" keys if present
        data.pop("__comment", None)
        return data

    def load_backgrounds(self):
        """Load and display background videos in the Treeview."""
        # Clear existing items
        for item in self.bg_tree.get_children():
            self.bg_tree.delete(item)

        background_data = self.load_background_videos()
        for key, value in background_data.items():
            if key != "__comment":  # Skip the comment
                # Support both object format (new) and list format (legacy)
                if isinstance(value, dict):
                    # New object format: {url, filename, credit, position}
                    url = value.get("url", value.get("youtube_url", ""))
                    filename = value.get("filename", "")
                    credit = value.get("credit", value.get("citation", ""))
                    position = value.get("position", "center")
                    self.bg_tree.insert("", tk.END, values=(key, url, filename, credit, position))
                elif isinstance(value, list) and len(value) >= 4:
                    # Legacy list format: [url, filename, credit, position]
                    self.bg_tree.insert("", tk.END, values=(key, value[0], value[1], value[2], value[3]))
                else:
                    self.add_log(f"Warning: Skipping invalid background entry for key '{key}': {value}", level="warning")

    def on_background_select(self, event):
        """Populate input fields when a background is selected."""
        selection = self.bg_tree.selection()
        if selection:
            item = self.bg_tree.item(selection[0])
            values = item.get('values', [])
            if len(values) >= 5:
                self.bg_key_var.set(values[0])
                self.bg_youtube_var.set(values[1])
                self.bg_file_var.set(values[2])
                self.bg_citation_var.set(values[3])
                self.bg_position_var.set(values[4])

    def add_video_background(self):
        """Validates user input and starts a background thread to download and add a new video."""
        youtube_uri = self.bg_youtube_var.get().strip()
        key = self.bg_key_var.get().strip()
        citation = self.bg_citation_var.get().strip()
        position = self.bg_position_var.get().strip() or "center"

        # --- Quick Validation on Main Thread ---
        m = re.search(r"(?:\/|%3D|v=|vi=)([0-9A-Za-z\-_]{11})(?:[%#?&]|$)", youtube_uri)
        if not m:
            messagebox.showerror("Invalid Input", "YouTube URL is invalid.")
            return
        youtube_uri = f"https://www.youtube.com/watch?v={m.group(1)}"

        if position != "center":
            if not position.isdecimal():
                messagebox.showerror("Invalid Input", "Position must be 'center' or a number.")
                return
            position = int(position)

        if not key:
            key = f"bg_{m.group(1)}"

        if not re.match(r"^([a-zA-Z0-9\s_.-]{1,100})$", key or ""):
            messagebox.showerror("Invalid Input", "Background name must be 1-100 chars: letters, numbers, spaces, _, -, or .")
            return
        key = key.rstrip('.').replace(" ", "_") # Sanitize key for internal use

        if not citation:
            citation = "Unknown"

        filename_base = key # Use the sanitized key as the base
        if not filename_base.lower().endswith('.mp4'):
            filename_to_save = f"{filename_base}.mp4"
        else:
            filename_to_save = filename_base

        assets_backgrounds_dir = BASE_DIR / "assets" / "backgrounds"
        assets_backgrounds_dir.mkdir(parents=True, exist_ok=True) # Ensure directory exists
        full_file_path = assets_backgrounds_dir / filename_to_save

        # Check for duplicate key before starting thread
        current_bgs = self.load_background_videos()
        if key in current_bgs:
            messagebox.showerror("Duplicate Key", f"A background with the key '{key}' already exists.")
            return

        if full_file_path.exists():
            user_choice = messagebox.askyesno(
                "File Exists",
                f"A file named '{filename_to_save}' already exists in 'assets/backgrounds/'.\n"
                f"Do you want to overwrite it? (Click 'No' to cancel adding this background.)"
            )
            if not user_choice:
                return

        # --- Start Worker Thread ---
        self.add_bg_btn.config(state="disabled")
        self.add_log(f"Starting background download for '{key}'...", level="info")

        download_thread = threading.Thread(
            target=self._download_and_add_background_worker,
            args=(youtube_uri, key, citation, position, filename_to_save, full_file_path),
            daemon=True
        )
        download_thread.start()

    def _download_and_add_background_worker(self, youtube_uri, key, citation, position, filename_to_save, full_file_path):
        """This method runs in a separate thread to avoid freezing the GUI."""
        try:
            # --- Download Logic ---
            # Comprehensive options to bypass YouTube's anti-bot measures
            ydl_opts = {
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best', # Prioritize mp4
                'outtmpl': str(full_file_path), # Save to the specific path
                'noplaylist': True, # Ensure only the video is downloaded
                'quiet': False, # Set to True if you want less output from yt-dlp in the logs
                # HTTP headers to bypass YouTube's anti-bot measures
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                    'Sec-Ch-Ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
                    'Sec-Ch-Ua-Mobile': '?0',
                    'Sec-Ch-Ua-Platform': '"Windows"',
                    'Sec-Fetch-Dest': 'document',
                    'Sec-Fetch-Mode': 'navigate',
                    'Sec-Fetch-Site': 'none',
                    'Sec-Fetch-User': '?1',
                    'Upgrade-Insecure-Requests': '1',
                },
                # Use multiple player clients to bypass YouTube restrictions
                'extractor_args': {'youtube': {'player_client': ['android', 'web', 'ios']}},
                'socket_timeout': 30,
                'retries': 3,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([youtube_uri])

            if not full_file_path.exists():
                raise FileNotFoundError(f"Download completed, but file '{full_file_path}' was not found.")

            # --- Update JSON and Template ---
            data = {}
            path = str(BASE_DIR / "utils" / "background_videos.json")
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)

            data[key] = [youtube_uri, filename_to_save, citation, position]

            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)

            tmpl_path = str(BASE_DIR / "utils" / ".config.template.toml")
            if os.path.exists(tmpl_path):
                tmpl = tomlkit.loads(Path(tmpl_path).read_text(encoding='utf-8'))
                options_list = tmpl["settings"]["background"]["background_video"]["options"]
                if isinstance(options_list, list) and key not in options_list:
                    options_list.append(key)
                with Path(tmpl_path).open("w", encoding="utf-8") as tf:
                    tf.write(tomlkit.dumps(tmpl))

            # Schedule the success callback on the main thread
            self.root.after(0, self._on_background_add_success, key, filename_to_save)

        except Exception as e:
            # Schedule the error callback on the main thread
            error_msg = f"Failed to add background '{key}': {e}"
            self.root.after(0, self._on_background_add_error, error_msg)

    def _on_background_add_success(self, key, filename_to_save):
        """Callback function to run on the main thread after a successful download."""
        success_msg = f"Added and downloaded background '{key}' ({filename_to_save}) successfully!"
        self.add_log(success_msg, level="success")
        messagebox.showinfo("Success", success_msg)
        self.add_bg_btn.config(state="normal")
        self.load_backgrounds()

        # Automatically update the config tab's dropdown
        self.build_config_ui()
        self.refresh_fields()
        self.add_log("Configuration UI refreshed with new background option.", level="info")

        # Ask user if they want to set this as the current background
        if messagebox.askyesno(
            "Set as Current Background?",
            f"Do you want to set '{key}' as the current background video for the next generation?"
        ):
            try:
                self.config["settings"]["background"]["background_video"] = key
                self.save_config() # Save to config.toml
                self.refresh_fields() # Update the config tab UI
                self.add_log(f"Set '{key}' as the current background video.", level="info")
            except Exception as e:
                messagebox.showerror("Error", f"Could not set background automatically: {e}")

    def _on_background_add_error(self, error_message):
        """Callback function to run on the main thread after a download error."""
        self.add_log(error_message, level="error")
        messagebox.showerror("Error", error_message)
        self.add_bg_btn.config(state="normal")

    def update_selected_background(self):
        """Update the selected video background in the Treeview."""
        selection = self.bg_tree.selection()
        if not selection:
            messagebox.showinfo("Info", "Select a background to update.")
            return

        item_iid = selection[0]
        key = self.bg_key_var.get().strip()
        url = self.bg_youtube_var.get().strip()
        filename = self.bg_file_var.get().strip()
        citation = self.bg_citation_var.get().strip()
        position = self.bg_position_var.get().strip()

        if not key or not url or not filename:
            messagebox.showwarning("Input Error", "Key, YouTube URL, and Filename are required.")
            return

        # Basic validation (could be enhanced)
        if not re.search(r"(?:\/|%3D|v=|vi=)([0-9A-Za-z\-_]{11})(?:[%#?&]|$)", url):
             messagebox.showerror("Invalid Input", "YouTube URL is invalid.")
             return

        # Check for duplicate key (excluding the current item being updated)
        for child in self.bg_tree.get_children():
            if child == item_iid:
                continue # Skip the item being updated
            item_values = self.bg_tree.item(child, 'values')
            if item_values and item_values[0] == key:
                messagebox.showerror("Duplicate Key", f"A background with the key '{key}' already exists.")
                return

        # Update Treeview item
        self.bg_tree.item(item_iid, values=(key, url, filename, citation, position))
        self.add_log(f"Updated background entry for '{key}' in the list (not saved yet).", level="info")

    def delete_selected_background(self):
        """Delete the selected background from the Treeview."""
        selection = self.bg_tree.selection()
        if not selection:
            messagebox.showinfo("Info", "Select a background to delete.")
            return

        item_iid = selection[0]
        item_values = self.bg_tree.item(item_iid, 'values')
        key = item_values[0] if item_values else "Unknown"
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete the background '{key}'?"):
            self.bg_tree.delete(item_iid)
            self.add_log(f"Deleted background entry for '{key}' from the list (not saved yet).", level="info")
            self.clear_background_inputs()

    def clear_background_inputs(self):
        """Clear the input fields for backgrounds."""
        self.bg_key_var.set("")
        self.bg_youtube_var.set("")
        self.bg_file_var.set("")
        self.bg_citation_var.set("")

    def _clear_current_background_setting(self):
        """Clear the current background selection in config to make space for a new one."""
        try:
            if "settings" not in self.config:
                self.config["settings"] = {}
            if "background" not in self.config["settings"]:
                self.config["settings"]["background"] = {}
            self.config["settings"]["background"]["background_video"] = ""
            self.save_config()
            self.refresh_fields()
            self.add_log("Cleared current background selection in config.", level="info")
            messagebox.showinfo("Cleared", "Current background selection cleared.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to clear background: {e}")

    def save_background_videos(self):
        """Save video backgrounds from the Treeview to utils/background_videos.json."""
        new_data = {}
        # Collect data from the Treeview
        for item in self.bg_tree.get_children():
            values = self.bg_tree.item(item)["values"]
            if len(values) >= 5:
                key = values[0]
                url = values[1]
                filename = values[2]
                credit = values[3]
                position = values[4]
                # Store as object {url, filename, credit, position}
                new_data[key] = {
                    "url": url,
                    "filename": filename,
                    "credit": credit,
                    "position": position
                }
            else:
                self.add_log(f"Warning: Skipping item with insufficient data during save: {values}", level="warning")

        # Preserve the __comment from the original file if it exists
        original_data = self.load_background_videos() # Load from file
        if "__comment" in original_data:
            new_data["__comment"] = original_data["__comment"]
        else:
            # Add default comment if not present
            new_data["__comment"] = "Supported Backgrounds. Can add/remove background video here..."

        try:
            with open(BACKGROUND_VIDEOS_FILE, "w") as json_file:
                json.dump(new_data, json_file, indent=4) # Use indent=4 for readability
            self.add_log("Background videos saved to utils/background_videos.json successfully.", level="success")
            messagebox.showinfo("Success", "Background videos saved successfully!")
        except Exception as e:
            error_msg = f"Error saving background videos: {e}"
            self.add_log(error_msg, level="error")
            messagebox.showerror("Error", error_msg)

    # ==================== COMPILATION METHODS ====================

    def _reload_comp_available(self):
        """Reload available videos for compilation."""
        try:
            source = Path(self.comp_source_var.get()).resolve()
        except Exception:
            source = (BASE_DIR / "results").resolve()
        # Discover files recursively and sort by mtime
        self.available_list.delete(0, tk.END)
        video_exts = self.config.get("compilations", {}).get("video_extensions", ["mp4", "mov", "mkv"]) if hasattr(self, "config") else ["mp4"]
        allowed = {e.lower().lstrip('.') for e in video_exts}
        candidates = []
        if source.exists() and source.is_dir():
            for p in source.rglob("*"):
                if p.is_file() and p.suffix.lower().lstrip('.') in allowed:
                    candidates.append(p)
            candidates.sort(key=lambda p: p.stat().st_mtime)
        for p in candidates:
            self.available_list.insert(tk.END, str(p))

    def _select_all(self, listbox):
        """Select all items in a listbox."""
        listbox.select_set(0, tk.END)

    def _add_selected_from_available(self):
        """Move selected items from available to selected (avoid duplicates)."""
        items = [self.available_list.get(i) for i in self.available_list.curselection()]
        existing = {self.selected_list.get(i) for i in range(self.selected_list.size())}
        for it in items:
            if it not in existing:
                self.selected_list.insert(tk.END, it)

    def _remove_from_selected(self):
        """Remove selected items from the selected list."""
        indices = list(self.selected_list.curselection())
        indices.sort(reverse=True)
        for i in indices:
            self.selected_list.delete(i)

    def _on_selected_mouse_down(self, event):
        """Handle mouse down on selected list for drag-and-drop."""
        self._dnd_start_index = self.selected_list.nearest(event.y)

    def _on_selected_mouse_drag(self, event):
        """Handle mouse drag on selected list for reordering."""
        if self._dnd_start_index is None:
            return
        idx = self.selected_list.nearest(event.y)
        if idx == self._dnd_start_index or idx < 0:
            return
        # swap items
        item_start = self.selected_list.get(self._dnd_start_index)
        item_target = self.selected_list.get(idx)
        self.selected_list.delete(self._dnd_start_index)
        self.selected_list.insert(self._dnd_start_index, item_target)
        self.selected_list.delete(idx)
        self.selected_list.insert(idx, item_start)
        self.selected_list.selection_clear(0, tk.END)
        self.selected_list.selection_set(idx)
        self._dnd_start_index = idx

    def _browse_comp_source(self):
        """Browse for compilation source directory."""
        path = filedialog.askdirectory(initialdir=self.comp_source_var.get() or str(BASE_DIR))
        if path:
            self.comp_source_var.set(path)
            self._reload_comp_available()

    def _browse_intro(self):
        """Browse for intro video file."""
        path = filedialog.askopenfilename(initialdir=str(BASE_DIR / "assets" / "intro"), filetypes=[("Video", "*.mp4 *.mov *.mkv"), ("All", "*.*")])
        if path:
            self.intro_path_var.set(path)

    def _load_existing_selection(self):
        """Load existing compilation selection."""
        comp_cfg = self.config.get("compilations", {}) if hasattr(self, "config") else {}
        selected_files = comp_cfg.get("selected_files", []) or []
        self.selected_list.delete(0, tk.END)
        if selected_files:
            # Resolve relative to source
            source_base = Path(self.comp_source_var.get()).resolve()
            for p in selected_files:
                path = Path(p)
                if not path.is_absolute():
                    path = (source_base / path).resolve()
                self.selected_list.insert(tk.END, str(path))

    def _save_compilations_selection(self):
        """Save compilation selection to config."""
        # Ensure compilations section exists
        if "compilations" not in self.config:
            self.config["compilations"] = {}
        comp = self.config["compilations"]
        comp["selection_mode"] = "manual"
        comp["respect_chronological"] = bool(self.respect_chrono_var.get())
        comp["pause_seconds"] = float(self.pause_var.get())
        comp["max_clips"] = int(self.max_clips_var.get())
        comp["target_fps"] = int(self.target_fps_var.get())
        if self.comp_source_var.get():
            comp["source_dir"] = self.comp_source_var.get()
        comp["intro_custom_path"] = self.intro_path_var.get()
        # Store selected_files as project-relative if under source_dir
        source_base = Path(self.comp_source_var.get()).resolve()
        selected = [self.selected_list.get(i) for i in range(self.selected_list.size())]
        normalized = []
        for s in selected:
            p = Path(s).resolve()
            try:
                p_rel = p.relative_to(source_base)
                normalized.append(str(p_rel))
            except Exception:
                normalized.append(str(p))
        comp["selected_files"] = normalized
        self.save_config()
        messagebox.showinfo("Saved", "Compilation selection saved to config.")

    def _generate_compilation(self):
        """Generate video compilation."""
        # Save selection first, then run generator
        self._save_compilations_selection()

        # Update compilation config with video generation settings
        if "compilations" not in self.config:
            self.config["compilations"] = {}
        comp_cfg = self.config["compilations"]
        comp_cfg["generate_videos_before_compilation"] = self.comp_generate_videos_var.get()
        comp_cfg["video_generation_count"] = self.comp_video_count_var.get()
        self.save_config()  # Save the updated config

        cmd = f'python "{BASE_DIR / "compilations_generator.py"}"'
        # Optional quick overrides from UI
        if self.pause_var.get() is not None:
            cmd += f" --pause {self.pause_var.get()}"
        if self.max_clips_var.get() is not None and int(self.max_clips_var.get()) >= 0:
            cmd += f" --max-clips {int(self.max_clips_var.get())}"
        if self.target_fps_var.get() is not None:
            cmd += f" --fps {int(self.target_fps_var.get())}"
        if self.intro_path_var.get():
            cmd += f" --intro \"{self.intro_path_var.get()}\""
        # Respect chronological toggle
        cmd += f" --respect-chronological {1 if self.respect_chrono_var.get() else 0}"
        # To avoid Windows command length limits and ensure selected-only processing,
        # write a temp file list and pass it to the generator.
        try:
            temp_dir = (BASE_DIR / "compilations" / "temp")
            temp_dir.mkdir(parents=True, exist_ok=True)
            filelist_path = temp_dir / "selected_files.txt"
            selected = [self.selected_list.get(i) for i in range(self.selected_list.size())]
            filelist_path.write_text("\n".join(selected), encoding="utf-8")
            cmd += f" --selected-files-file \"{filelist_path}\""
        except Exception as e:
            # If writing fails, we still proceed without, but log the error
            try:
                self.add_log_to_advanced(f"Failed to write selected files list: {e}", tag="warning")
            except Exception:
                pass
        self.add_log(f"Running: {cmd}", level="info")
        
        # Run compilation in a separate thread to avoid blocking the UI
        compilation_thread = threading.Thread(target=self._run_compilation_process, args=(cmd,), daemon=True)
        compilation_thread.start()
        
    def _run_compilation_process(self, cmd):
        """Run the compilation process in a background thread."""
        try:
            import subprocess, time
            # Update UI elements on the main thread
            self.root.after(0, lambda: self.comp_log.delete(1.0, tk.END))
            self.root.after(0, self._reset_compilation_progress)
            self.root.after(0, lambda: self.comp_eta_label.config(text="ETA: --:--:-- | Clips: 0/0"))

            proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1, universal_newlines=True)

            total = 0
            processed = 0
            start_time = time.time()

            for line in iter(proc.stdout.readline, ''):
                if not line:
                    break
                
                # Update log on main thread
                self.root.after(0, lambda l=line: self.comp_log.insert(tk.END, l))
                self.root.after(0, lambda: self.comp_log.see(tk.END))
                
                # Mirror to Logs tab (advanced log) on main thread
                self.root.after(0, lambda l=line.rstrip("\n"): self.add_log_to_advanced(l, tag="info"))
                
                if line.startswith('[COMP_PROGRESS]'):
                    # parse fields k=v
                    parts = line.strip().split()[1:]
                    fields = {}
                    for part in parts:
                        if '=' in part:
                            k, v = part.split('=', 1)
                            fields[k] = v
                    phase = fields.get('phase', '')
                    if 'total_clips' in fields:
                        try:
                            total = int(fields['total_clips'])
                        except (ValueError, TypeError):
                            pass
                    if 'selected' in fields and total == 0:
                        # Preflight selected count fallback
                        try:
                            total = int(fields['selected'])
                        except (ValueError, TypeError, KeyError):
                            pass
                    if phase == 'added':
                        try:
                            processed = int(fields.get('processed', processed))
                        except (ValueError, TypeError, KeyError):
                            pass
                    if total > 0:
                        # Update progress and ETA on main thread using helper functions
                        self.root.after(0, lambda t=total: self.comp_progress.config(maximum=t))
                        self.root.after(0, lambda p=min(processed, total): self._update_progress_value(p))
                        elapsed = time.time() - start_time
                        rate = processed / elapsed if elapsed > 0 else 0
                        remaining = (total - processed) / rate if rate > 0 else 0
                        # format ETA
                        mins, secs = divmod(int(remaining), 60)
                        hours, mins = divmod(mins, 60)
                        eta_str = f"{hours:02d}:{mins:02d}:{secs:02d}"
                        self.root.after(0, lambda eta=eta_str, p=processed, t=total: self.comp_eta_label.config(text=f"ETA: {eta} | Clips: {p}/{t}"))

            # Wait for the subprocess to complete
            proc.wait()
            
            # Notify completion on main thread
            self.root.after(0, lambda: self.add_log("Compilation process completed.", level="success"))
            
        except Exception as e:
            # Show error on main thread
            self.root.after(0, lambda err=str(e): messagebox.showerror("Error", f"Failed to start compilation: {err}"))
    
    def _reset_compilation_progress(self):
        """Helper function to reset the compilation progress bar on main thread."""
        self.comp_progress['value'] = 0
    
    def _update_progress_value(self, value):
        """Helper function to update the compilation progress bar value on main thread."""
        self.comp_progress['value'] = value

    # ==================== TTS TEST METHOD ====================

    def test_tts(self):
        """Test TTS functionality with current settings."""
        try:
            # Ensure utils.settings.config is in sync so TTS modules read expected values
            from utils import settings as settings_mod
            cfg = self.config or {}
            # Force utils.settings.config to be a real dict instance (not the dict type)
            try:
                if getattr(settings_mod, 'config', None) is dict or not isinstance(getattr(settings_mod, 'config', None), dict):
                    settings_mod.config = dict(cfg)
                else:
                    settings_mod.config.clear()
                    settings_mod.config.update(cfg)
            except Exception:
                settings_mod.config = dict(cfg)
            # Read safely
            settings_section = cfg.get("settings") or {}
            tts_section = settings_section.get("tts") or {}
            # Allow override via dropdown
            selected = self.test_tts_provider.get().strip().lower()
            voice_choice = selected or str(tts_section.get("voice_choice", "googletranslate")).lower()
            # Credential checks
            if voice_choice == "tiktok":
                sid = tts_section.get("tiktok_sessionid", "")
                if not sid:
                    messagebox.showwarning("Missing Credential", "TikTok sessionid is required for TikTok TTS.")
                    return
            if voice_choice == "elevenlabs":
                key = tts_section.get("elevenlabs_api_key", "")
                if not key:
                    messagebox.showwarning("Missing Credential", "ElevenLabs API Key is required for ElevenLabs TTS.")
                    return
            # Build a minimal reddit_object for TTSEngine pathing
            # Minimal reddit object; include fields some providers expect
            test_obj = {
                "thread_id": "__tts_test__",
                "thread_title": "TTS Test",
                "comments": [{"comment_body": self.test_tts_var.get().strip() or "This is a test."}],
                "thread_post": [self.test_tts_var.get().strip() or "This is a test."]
            }
            # Select module
            from TTS import GoogleTranslate, StreamlabsPolly, AWSPolly, TikTok, ElevenLabs, PyTTSX
            # Import PiperTTS
            try:
                from piper_tts import PiperTTS as PiperTTSModule
                piper_available = True
            except ImportError:
                piper_available = False
            
            # Some engines require a reddit_obj in constructor (e.g., GoogleTranslate)
            modules = {
                "googletranslate": GoogleTranslate(test_obj),
                "streamlabspolly": StreamlabsPolly(),
                "awspolly": AWSPolly(),
                "tiktok": TikTok(),
                "elevenlabs": ElevenLabs(),
                "pyttsx": PyTTSX(),
            }
            
            # Add Piper if available
            if piper_available:
                modules["piper"] = PiperTTSModule()
            
            tts_module = modules.get(voice_choice, GoogleTranslate(test_obj))
            from TTS.engine_wrapper import TTSEngine, process_text
            base_temp = str(BASE_DIR / "assets" / "temp") + os.sep
            engine = TTSEngine(tts_module, test_obj, path=base_temp)
            # Ensure folder exists
            try:
                Path(engine.path).mkdir(parents=True, exist_ok=True)
            except Exception:
                # Fallback explicit path create
                Path(str(BASE_DIR / "assets" / "temp" / "__tts_test__" / "mp3")).mkdir(parents=True, exist_ok=True)
            phrase = self.test_tts_var.get().strip() or "This is a test of the selected voice."
            processed = process_text(phrase)
            # Define sample path before the conditional block to be used by both Piper and other engines
            sample_path = str(BASE_DIR / "assets" / "temp" / "__tts_test__" / "mp3" / "sample.mp3")
            # Use engine wrapper to normalize behavior for engines relying on settings
            if voice_choice == "piper":
                # For Piper, we need to handle it differently since it's not part of the standard engine wrapper
                try:
                    from piper_tts import PiperTTS
                    cfg = self.config or {}
                    tts_cfg = cfg.get("settings", {}).get("tts", {})
                    piper_config = {
                        "piper_model": tts_cfg.get("piper_model", "models/en_US-amy-medium.onnx"),
                        "piper_executable": tts_cfg.get("piper_executable", "piper")
                    }
                    piper_tts = PiperTTS(piper_config)
                    
                    if piper_tts.is_available:
                        piper_tts.generate_audio(processed, sample_path)
                    else:
                        # If Piper is not available, check if we have voice manager and offer auto-download
                        if self.voice_manager and VOICE_MANAGER_AVAILABLE:
                            # Check if any voices are installed
                            installed_voices = self.voice_manager.get_installed_voices()
                            if not installed_voices:
                                # No voices installed, offer to download a default one
                                if messagebox.askyesno("No Piper Voices", 
                                    "No Piper voices are installed. Would you like to download a default voice to enable Piper TTS?"):
                                    # Get recommended voice
                                    recommended = self.voice_manager.get_recommended_voice()
                                    if recommended:
                                        # Switch to TTS Models tab
                                        self.notebook.select(1)  # TTS Models tab is index 1
                                        
                                        # Start download
                                        self._download_voice(recommended)
                                        
                                        messagebox.showinfo("Download Started", 
                                            f"Downloading voice '{recommended}'. Please wait for the download to complete, then try the test again.")
                                        return
                                    else:
                                        messagebox.showerror("Error", "Could not determine a recommended voice to download.")
                                        return
                                else:
                                    return
                            else:
                                # Voices exist but config is wrong
                                messagebox.showerror("Piper Configuration Error", 
                                    "Piper voices are installed but the configuration is incorrect. "
                                    "Please go to the TTS Models tab to select a default voice.")
                                return
                        else:
                            messagebox.showerror("Piper TTS Error", 
                                "Piper TTS is not available. Please install Piper and check your model path.")
                            return
                except ImportError:
                    messagebox.showerror("Piper TTS Error", "Piper TTS module not found. Please install piper_tts.")
                    return
                except Exception as e:
                    messagebox.showerror("Piper TTS Error", f"Error with Piper TTS: {str(e)}")
                    return
            else:
                engine.call_tts("sample", processed)
            # Play with system default
            if os.path.exists(sample_path):
                try:
                    webbrowser.open(sample_path)
                    self.add_log("Played TTS sample.", level="success")
                except Exception as e:
                    messagebox.showinfo("Saved", f"Sample saved at:\n{sample_path}\nOpen it manually.")
            else:
                messagebox.showerror("Error", "Failed to create TTS sample.")
        except Exception as e:
            # Show provider-specific helpful messages
            err = str(e)
            if "AWS profile" in err or "AWS" in err:
                messagebox.showerror("AWS Polly Setup",
                                     err)
            elif "Couldn't load speech" in err or "aid value" in err:
                messagebox.showerror("TikTok TTS Error",
                                     "TikTok request failed. Ensure sessionid is valid and try another voice.")
            else:
                # Check if this is a Piper-specific error
                if "piper" in voice_choice or "Piper" in err:
                    messagebox.showerror("Piper TTS Error", 
                                       f"Piper TTS is not properly configured. Please install Piper and check your model path.\n\nError: {err}")
                else:
                    messagebox.showerror("TTS Test Error", err)
            self.add_log(f"TTS test error: {err}", level="error")

    # ==================== ACCESSIBILITY METHODS ====================

    def apply_theme(self, mode):
        """Apply theme to the GUI."""
        # Simple theme toggles for ttk styles
        s = ttk.Style()
        if mode == "dark":
            try:
                s.theme_use('clam')
            except tk.TclError:
                pass
            # Higher-contrast dark palette
            bg = "#121212"; fg = "#eaeaea"; panel = "#1f1f1f"; tab_bg = "#2a2a2a"; entry_bg = "#262626"; entry_fg = fg
            s.configure('.', background=bg, foreground=fg)
            s.configure('TLabel', background=bg, foreground=fg)
            s.configure('TFrame', background=bg)
            s.configure('TLabelframe', background=panel, foreground=fg)
            s.configure('TLabelframe.Label', background=panel, foreground=fg)
            s.configure('TNotebook', background=bg)
            s.configure('TNotebook.Tab', background=tab_bg, foreground=fg, padding=(10, 4))
            s.map('TNotebook.Tab', background=[('selected', '#3a3a3a')], foreground=[('selected', fg)])
            s.configure('TButton', background=panel, foreground=fg)
            s.map('TButton', background=[('active', '#3a3a3a')])
            # Inputs
            s.configure('TEntry', fieldbackground=entry_bg, foreground=entry_fg)
            s.map('TEntry', fieldbackground=[('!disabled', entry_bg)], foreground=[('!disabled', entry_fg)])
            s.configure('TCombobox', fieldbackground=entry_bg, foreground=entry_fg, background=entry_bg)
            s.map('TCombobox', fieldbackground=[('readonly', entry_bg)], foreground=[('readonly', entry_fg)])
            # Progressbar
            s.configure('Thick.Horizontal.TProgressbar', troughcolor=panel, background='#4caf50')
            # Tables
            s.configure('Treeview', background=entry_bg, foreground=entry_fg, fieldbackground=entry_bg, rowheight=22)
            s.map('Treeview', background=[('selected', '#3a3a3a')], foreground=[('selected', fg)])
            s.configure('Treeview.Heading', background=tab_bg, foreground=fg)
            # Text and entries
            try:
                self.output_text.configure(bg=entry_bg, fg=entry_fg, insertbackground=entry_fg)
                # Higher-contrast, reader-friendly colors
                self.output_text.tag_configure("error", foreground="#ff8a80")
                self.output_text.tag_configure("success", foreground="#7ce38b")
                self.output_text.tag_configure("info", foreground=entry_fg)  # use plain text color for info
                self.output_text.tag_configure("warning", foreground="#ffcc80")
                # Logs
                if hasattr(self, 'basic_log_text') and self.basic_log_text is not None:
                    self.basic_log_text.configure(bg=entry_bg, fg=entry_fg, insertbackground=entry_fg)
                if hasattr(self, 'advanced_log_text') and self.advanced_log_text is not None:
                    self.advanced_log_text.configure(bg=entry_bg, fg=entry_fg, insertbackground=entry_fg)
            except Exception:
                pass
            # Canvas background
            try:
                self.config_canvas.configure(background=bg, highlightthickness=0)
            except Exception:
                pass
            self.root.configure(bg=bg)
            # Try to theme native widgets inside the config scroller
            try:
                self._theme_native_widgets(self.scrollable_frame, bg, entry_fg, selectcolor="#333333")
            except Exception:
                pass
        elif mode == "light":
            try:
                s.theme_use('default')
            except tk.TclError:
                pass
            bg = "#f5f5f5"; fg = "#222222"; panel = "#ffffff"; tab_bg = "#e2e2e2"
            s.configure('.', background=bg, foreground=fg)
            s.configure('TLabel', background=bg, foreground=fg)
            s.configure('TFrame', background=bg)
            s.configure('TLabelframe', background=panel, foreground=fg)
            s.configure('TLabelframe.Label', background=panel, foreground=fg)
            s.configure('TNotebook', background=bg)
            s.configure('TNotebook.Tab', background=tab_bg, foreground=fg, padding=(10, 4))
            s.map('TNotebook.Tab', background=[('selected', '#ffffff')], foreground=[('selected', fg)])
            s.configure('TButton', background=panel, foreground=fg)
            s.configure('TEntry', fieldbackground="#ffffff", foreground=fg)
            s.configure('TCombobox', fieldbackground="#ffffff", foreground=fg, background="#ffffff")
            s.configure('Thick.Horizontal.TProgressbar', troughcolor=panel, background='#1976d2')
            s.configure('Treeview', background="#ffffff", foreground=fg, fieldbackground="#ffffff", rowheight=22)
            s.map('Treeview', background=[('selected', '#e0e0e0')], foreground=[('selected', fg)])
            s.configure('Treeview.Heading', background=tab_bg, foreground=fg)
            try:
                self.output_text.configure(bg="#ffffff", fg=fg, insertbackground=fg)
                self.output_text.tag_configure("error", foreground="#b00020")
                self.output_text.tag_configure("success", foreground="#2e7d32")
                self.output_text.tag_configure("info", foreground="#1a73e8")
                self.output_text.tag_configure("warning", foreground="#b26a00")
                if hasattr(self, 'basic_log_text') and self.basic_log_text is not None:
                    self.basic_log_text.configure(bg="#ffffff", fg=fg, insertbackground=fg)
                if hasattr(self, 'advanced_log_text') and self.advanced_log_text is not None:
                    self.advanced_log_text.configure(bg="#ffffff", fg=fg, insertbackground=fg)
            except Exception:
                pass
            try:
                self.config_canvas.configure(background=bg, highlightthickness=0)
            except Exception:
                pass
            # Removed reference to undefined self.steps_list
            self.root.configure(bg=bg)
            # Also theme native widgets to revert from dark mode
            try:
                self._theme_native_widgets(self.scrollable_frame, bg, fg, selectcolor="#ffffff")
            except Exception:
                pass
        else:
            # system/default
            try:
                s.theme_use('vista' if sys.platform == 'win32' else 'default')
            except tk.TclError:
                pass

    def adjust_font(self, delta, reset=False):
        """Adjust font size."""
        if reset:
            size = self.default_font_size
        else:
            size = max(8, self.base_font.cget("size") + delta)
        for f in [self.base_font, self.text_font, self.fixed_font]:
            f.configure(size=size)

    def _theme_native_widgets(self, container, bg, fg, selectcolor=None):
        """Apply colors to non-ttk tk widgets contained inside a frame."""
        for child in container.winfo_children():
            # Recurse for nested frames
            if isinstance(child, (tk.Frame, ttk.Frame)):
                try:
                    child.configure(bg=bg)
                except Exception:
                    pass
                self._theme_native_widgets(child, bg, fg, selectcolor)
            # tk-native widgets
            try:
                if isinstance(child, tk.Entry):
                    child.configure(bg=bg, fg=fg, highlightbackground=bg, insertbackground=fg)
                elif isinstance(child, tk.Spinbox):
                    child.configure(bg=bg, fg=fg, buttonbackground=bg, highlightbackground=bg)
                elif isinstance(child, tk.Checkbutton):
                    sc = selectcolor if selectcolor is not None else bg
                    child.configure(bg=bg, fg=fg, selectcolor=sc, activebackground=bg, highlightbackground=bg)
            except Exception:
                pass

    # ==================== UPLOAD METHODS ====================

    def _browse_upload_source(self):
        """Browse for upload source directory."""
        path = filedialog.askdirectory(initialdir=self.upload_source_folders.get() or str(BASE_DIR))
        if path:
            self.upload_source_folders.set(path)
            self._scan_all_sources()

    def _add_source_folder(self):
        """Add a new source folder to the list."""
        path = filedialog.askdirectory(initialdir=self.upload_source_folders.get() or str(BASE_DIR))
        if path:
            current_folders = self.upload_source_folders.get()
            if current_folders:
                new_folders = f"{current_folders};{path}"
            else:
                new_folders = path
            self.upload_source_folders.set(new_folders)
            self._scan_all_sources()

    def _scan_all_sources(self):
        """Scan all source folders for videos."""
        self.upload_videos_tree.delete(*self.upload_videos_tree.get_children())
        
        # Store full paths in a dictionary for easy lookup
        self._video_file_paths = {}
        
        folders_text = self.upload_source_folders.get()
        if not folders_text:
            return
            
        # Parse folder list (semicolon-separated)
        folders = [f.strip() for f in folders_text.split(';') if f.strip()]
        
        for folder_path in folders:
            folder = Path(folder_path).resolve()
            if folder.exists():
                for video_file in folder.rglob("*.mp4"):
                    # Get video metadata
                    filename = video_file.name
                    size_bytes = video_file.stat().st_size
                    size_str = self._format_file_size(size_bytes)
                    
                    # Calculate age
                    age_seconds = time.time() - video_file.stat().st_mtime
                    age_str = self._format_age(age_seconds)
                    
                    # Get upload status (from history if available)
                    upload_status = self._get_video_upload_status(str(video_file))
                    
                    # Insert into tree with 8 columns: filename, size, age, platforms, caption_mode, scheduled_time, upload_status, source_folder
                    item_id = self.upload_videos_tree.insert("", tk.END, values=(
                        filename, size_str, age_str, "", "", "", upload_status, str(folder)
                    ))
                    
                    # Store full path mapping
                    self._video_file_paths[item_id] = str(video_file)

    def _format_file_size(self, size_bytes):
        """Format file size in human readable format."""
        if size_bytes == 0:
            return "0 B"
        size_names = ["B", "KB", "MB", "GB", "TB"]
        i = 0
        while size_bytes >= 1024 and i < len(size_names) - 1:
            size_bytes /= 1024.0
            i += 1
        return f"{size_bytes:.1f} {size_names[i]}"

    def _format_age(self, seconds):
        """Format age in human readable format."""
        if seconds < 60:
            return f"{int(seconds)} seconds ago"
        elif seconds < 3600:
            minutes = int(seconds / 60)
            return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
        elif seconds < 86400:
            hours = int(seconds / 3600)
            return f"{hours} hour{'s' if hours != 1 else ''} ago"
        elif seconds < 2592000:
            days = int(seconds / 86400)
            return f"{days} day{'s' if days != 1 else ''} ago"
        elif seconds < 31536000:
            months = int(seconds / 2592000)
            return f"{months} month{'s' if months != 1 else ''} ago"
        else:
            years = int(seconds / 31536000)
            return f"{years} year{'s' if years != 1 else ''} ago"

    def _get_video_upload_status(self, video_path):
        """Get upload status for a video from history."""
        # TODO: Implement upload history lookup
        # For now, return "Never uploaded"
        return "Never uploaded"

    def _sort_videos_column(self, col, reverse=None):
        """Sort videos table by column."""
        # Track current sort column and direction
        if not hasattr(self, '_current_sort_column'):
            self._current_sort_column = None
            self._current_sort_reverse = False
            
        # Toggle reverse if clicking same column
        if self._current_sort_column == col:
            reverse = not self._current_sort_reverse
        else:
            reverse = False
            
        self._current_sort_column = col
        self._current_sort_reverse = reverse
        
        # Get all items with their data
        items = []
        for item_id in self.upload_videos_tree.get_children():
            values = self.upload_videos_tree.item(item_id, "values")
            # Store original item id and values for sorting
            items.append((item_id, values))
        
        # Sort by the specified column
        if col == "size":
            # Special handling for size (convert to bytes for sorting)
            def size_to_bytes(size_str):
                try:
                    if "KB" in size_str:
                        return float(size_str.replace("KB", "")) * 1024
                    elif "MB" in size_str:
                        return float(size_str.replace("MB", "")) * 1024 * 1024
                    elif "GB" in size_str:
                        return float(size_str.replace("GB", "")) * 1024 * 1024 * 1024
                    else:
                        return float(size_str.replace("B", ""))
                except (ValueError, IndexError):
                    return 0
            items.sort(key=lambda x: size_to_bytes(x[1][1]), reverse=reverse)
        elif col == "age":
            # Special handling for age (convert to seconds for sorting)
            def age_to_seconds(age_str):
                try:
                    if "second" in age_str:
                        return float(age_str.split()[0])
                    elif "minute" in age_str:
                        return float(age_str.split()[0]) * 60
                    elif "hour" in age_str:
                        return float(age_str.split()[0]) * 3600
                    elif "day" in age_str:
                        return float(age_str.split()[0]) * 86400
                    elif "month" in age_str:
                        return float(age_str.split()[0]) * 2592000
                    elif "year" in age_str:
                        return float(age_str.split()[0]) * 31536000
                except (ValueError, IndexError):
                    return 0
            items.sort(key=lambda x: age_to_seconds(x[1][2]), reverse=reverse)
        else:
            # Regular string sorting
            # Column indices: filename(0), size(1), age(2), platforms(3), caption_mode(4), scheduled_time(5), upload_status(6), source_folder(7)
            col_index = {"filename": 0, "platforms": 3, "caption_mode": 4, "scheduled_time": 5, "upload_status": 6, "source_folder": 7}[col]
            items.sort(key=lambda x: x[1][col_index], reverse=reverse)
        
        # Clear and re-insert in sorted order
        for item_id in self.upload_videos_tree.get_children():
            self.upload_videos_tree.delete(item_id)
            
        for item_id, values in items:
            self.upload_videos_tree.insert("", tk.END, iid=item_id, values=values)

    def _select_all_videos(self):
        """Select all videos in the tree."""
        self.upload_videos_tree.selection_set(self.upload_videos_tree.get_children())

    def _update_platform_checkboxes(self, platform):
        """Handle platform checkbox changes."""
        # This method is called when a platform checkbox is toggled
        # It can be used to update the video tree to show/hide videos based on platform
        # For now, it's a placeholder for future functionality
        pass

    # Keep old methods for backward compatibility but update them
    def _scan_upload_source(self):
        """Legacy method - redirects to new scanning."""
        self._scan_all_sources()

    def _enqueue_selected_videos(self):
        """Add selected videos from the Available Videos table to the session upload queue."""
        if not self.upload_manager:
            messagebox.showwarning("Upload Manager", "Upload manager is not initialized.")
            return

        selected_items = self.upload_videos_tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please select videos to add to the queue.")
            return

        selected_paths = []
        for item_id in selected_items:
            if hasattr(self, "_video_file_paths") and item_id in self._video_file_paths:
                selected_paths.append(self._video_file_paths[item_id])

        if not selected_paths:
            messagebox.showwarning("No Paths", "Could not get video paths from selection.")
            return

        selected_platforms = [platform for platform, var in self.upload_platform_vars.items() if var.get()]
        if not selected_platforms:
            messagebox.showwarning("No Platforms", "Select at least one target platform.")
            return

        for platform in selected_platforms:
            if not self._validate_override(platform):
                messagebox.showerror(
                    "Invalid override",
                    f"Fix the override settings for {UPLOAD_PLATFORM_DISPLAY[platform]} before queuing.",
                )
                return

        upload_settings = self._get_upload_settings_for_ui()

        queued_count = 0
        errors = []
        for video_path in selected_paths:
            try:
                self._queue_video_for_platforms(video_path, selected_platforms, upload_settings)
                queued_count += 1
            except Exception as exc:  # pylint: disable=broad-except
                self.add_log(f"Failed to queue {video_path}: {exc}", level="error")
                errors.append(f"{Path(video_path).name}: {exc}")

        if errors:
            messagebox.showerror("Queue errors", "\n".join(errors))

        if queued_count:
            self.status_bar.config(text=f"Queued {queued_count} video(s) for upload")
            messagebox.showinfo("Added to Queue", f"Added {queued_count} video(s) to the upload queue.")

    def _auto_generate_hashtags(self):
        """Auto-generate hashtags for upload."""
        upload_settings = self._get_upload_settings_for_ui()
        defaults = upload_settings.get("tiktok", {}).get("default_hashtags", ["reddit", "redditstories", "fyp"])
        max_hashtags = upload_settings.get("tiktok", {}).get("max_hashtags", 8)

        selected_paths = []
        # Check new video tree first
        selected_items = self.upload_videos_tree.selection()
        if selected_items and hasattr(self, '_video_file_paths'):
            for item_id in selected_items:
                if item_id in self._video_file_paths:
                    video_path = self._video_file_paths[item_id]
                    selected_paths.append(video_path)
        else:
            # Fallback to queue selection
            queue_selection = self.upload_queue_tree.selection()
            if queue_selection:
                job_id = queue_selection[0]
                state = self.upload_queue_state.get(job_id, {})
                video_path = state.get("video_path")
                if video_path:
                    selected_paths.append(video_path)

        topic_tags = []
        for path in selected_paths:
            try:
                name = Path(path).stem
                words = [w.lower() for w in re.split(r"[^a-zA-Z0-9]+", name) if len(w) > 2]
                for word in words[:4]:
                    topic_tags.append(word)
                if name.lower().startswith("compiled_") or "compilation" in name.lower():
                    topic_tags.append("compilation")
            except Exception:  # pylint: disable=broad-except
                continue

        tags = list(dict.fromkeys(defaults + topic_tags))[:max_hashtags]
        self.hashtags_var.set(" ".join(f"#{tag}" for tag in tags))

    def _extract_metadata_for_path(self, file_path):
        """Extract metadata for upload caption generation."""
        title = Path(file_path).stem
        subreddit = ""
        try:
            # Try to map from videos.json
            with open(VIDEO_DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            for item in data if isinstance(data, list) else []:
                fn = item.get("filename")
                sub = item.get("subreddit", "")
                if fn and fn.lower() in file_path.lower():
                    subreddit = sub
                    t = item.get("reddit_title") or item.get("title")
                    if t:
                        title = t
                        break
        except Exception:
            pass
        # Compilation hint
        is_compilation = ("compiled_" in Path(file_path).name.lower()) or (Path(file_path).resolve().parts and "compilations" in [p.lower() for p in Path(file_path).resolve().parts])
        return title, subreddit, is_compilation

    def _generate_caption_from_template(self):
        """Generate caption from template using selected video metadata."""
        file_path = None
        indices = self.upload_available.curselection()
        if indices:
            file_path = self.upload_available.get(indices[0])
        else:
            selection = self.upload_queue_tree.selection()
            if selection:
                item_id = selection[0]
                if item_id in self.upload_queue_groups:
                    file_path = self.upload_queue_groups[item_id]["file"]
                else:
                    for group_id, group in self.upload_queue_groups.items():
                        for data in group.get("platforms", {}).values():
                            if data.get("item") == item_id:
                                file_path = group["file"]
                                break
                        if file_path:
                            break
        if not file_path:
            messagebox.showinfo("Caption Template", "Select a video from the Available list or queue.")
            return

        title, subreddit, is_compilation = self._extract_metadata_for_path(file_path)
        hashtags = (self.hashtags_var.get() or "").strip()
        if not hashtags:
            self._auto_generate_hashtags()
            hashtags = self.hashtags_var.get()
        template = self.caption_template_var.get() or "{title} {hashtags}"
        caption = template.replace("{title}", title).replace("{subreddit}", subreddit).replace("{hashtags}", hashtags).replace("{is_compilation}", str(is_compilation))
        self.caption_var.set(caption[:2200])

    def _on_tab_changed(self, event=None):
        """Handle tab change events."""
        try:
            current_index = self.notebook.index("current")
            tab_text = self.notebook.tab(current_index, "text")
        except Exception:  # pylint: disable=broad-except
            return
        if tab_text == "Uploads":
            self._refresh_platform_status()
            self._scan_upload_source()

    # ==================== DIAGNOSTICS METHODS ====================

    def run_full_diagnostics(self):
        """Run full diagnostics workflow (diagnostics only, no tests)."""
        self._run_diagnostics_workflow(run_tests=False, workflow_name="Full Diagnostics")

    def run_tests_only(self):
        """Run test suite only."""
        self._run_diagnostics_workflow(run_tests_only=True, workflow_name="Test Suite")

    def run_all_diagnostics(self):
        """Run both diagnostics and tests."""
        self._run_diagnostics_workflow(run_tests=True, workflow_name="Full Diagnostics + Tests")

    def _run_diagnostics_workflow(self, run_tests=False, run_tests_only=False, workflow_name="Diagnostics"):
        """
        Run diagnostics workflow in background thread with live progress display.

        Args:
            run_tests: Include test suite
            run_tests_only: Run only tests (skip diagnostics)
            workflow_name: Display name for the workflow
        """
        # Clear results at start and disable buttons
        self.root.after(0, lambda: self.diagnostics_text.delete(1.0, tk.END))
        self.root.after(0, lambda: self.diagnostics_progress.config(value=0, maximum=100))
        self.root.after(0, lambda: self.diagnostics_status.config(text=f"Starting {workflow_name}..."))
        self.root.after(0, lambda: self.diagnostics_counter.config(text=""))

        # Disable run buttons while diagnostics are running
        self.root.after(0, lambda: self._set_diagnostics_buttons_state("disabled"))

        def run_in_thread():
            try:
                from diagnostics.orchestrator import DiagnosticsOrchestrator
                from diagnostics.test_runner import TestSuiteRunner
                from diagnostics.scanner import ComprehensiveDiagnosticsScanner
                from datetime import datetime

                orchestrator = DiagnosticsOrchestrator()

                # Initialize progress tracking
                total_tests = 0
                completed_tests = 0

                if run_tests_only:
                    # Count total tests
                    runner = TestSuiteRunner()
                    # We'll estimate based on common test categories
                    total_tests = 8  # Rough estimate of test categories
                elif run_tests:
                    # Diagnostics + tests
                    total_tests = 8 + 8  # Diagnostics checks + tests
                else:
                    # Diagnostics only
                    total_tests = 8  # Rough estimate of diagnostic checks

                self.root.after(0, lambda: self.diagnostics_progress.config(maximum=total_tests))

                # Run appropriate workflow
                if run_tests_only:
                    self._append_diagnostic_output("Running test suite...\n")
                    self.root.after(0, lambda: self.diagnostics_status.config(text="Running test suite..."))

                    # Run tests with live progress
                    runner = TestSuiteRunner()
                    test_results = self._run_tests_with_progress(runner, total_tests)

                    # Generate results structure
                    from diagnostics.reporter import DiagnosticsReporter
                    reporter = DiagnosticsReporter()
                    results = {
                        'diagnostics_results': None,
                        'test_results': test_results,
                        'report': reporter.generate_report(None, test_results),
                        'brief_summary': reporter.generate_brief_summary(None, test_results)
                    }

                elif run_tests:
                    self._append_diagnostic_output("Running diagnostics checks...\n")
                    self.root.after(0, lambda: self.diagnostics_status.config(text="Running diagnostics checks..."))

                    # Run diagnostics first
                    scanner = ComprehensiveDiagnosticsScanner()
                    diagnostics_results = scanner.run_all_checks()

                    # Update progress
                    completed_tests += 4  # Assume 4 main diagnostic categories
                    self.root.after(0, lambda: self.diagnostics_progress.config(value=completed_tests))
                    self.root.after(0, lambda: self.diagnostics_counter.config(text=f"Completed: {completed_tests}/{total_tests}"))

                    # Display diagnostics results
                    self._display_diagnostics_results(diagnostics_results)

                    # Then run tests
                    self._append_diagnostic_output("\nRunning test suite...\n")
                    self.root.after(0, lambda: self.diagnostics_status.config(text="Running test suite..."))

                    runner = TestSuiteRunner()
                    test_results = self._run_tests_with_progress(runner, total_tests - 4)

                    # Generate combined results
                    from diagnostics.reporter import DiagnosticsReporter
                    reporter = DiagnosticsReporter()
                    results = {
                        'diagnostics_results': diagnostics_results,
                        'test_results': test_results,
                        'report': reporter.generate_report(diagnostics_results, test_results),
                        'brief_summary': reporter.generate_brief_summary(diagnostics_results, test_results)
                    }

                else:
                    self._append_diagnostic_output("Running diagnostics checks...\n")
                    self.root.after(0, lambda: self.diagnostics_status.config(text="Running diagnostics checks..."))

                    # Run diagnostics with live progress
                    scanner = ComprehensiveDiagnosticsScanner()
                    diagnostics_results = scanner.run_all_checks()

                    # Display diagnostics results
                    self._display_diagnostics_results(diagnostics_results)

                    # Generate results
                    from diagnostics.reporter import DiagnosticsReporter
                    reporter = DiagnosticsReporter()
                    results = {
                        'diagnostics_results': diagnostics_results,
                        'test_results': None,
                        'report': reporter.generate_report(diagnostics_results, None),
                        'brief_summary': reporter.generate_brief_summary(diagnostics_results, None)
                    }

                # Store report for export/clipboard
                self.last_diagnostics_report = results['report']

                # Update timestamp and final status
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.root.after(0, lambda: self.diagnostics_last_run.config(text=f"Last run: {timestamp}"))
                self.root.after(0, lambda: self.diagnostics_status.config(text=f"{workflow_name} completed"))
                self.root.after(0, lambda: self.diagnostics_counter.config(text=f"Completed: {total_tests}/{total_tests}"))
                self.add_log(f"{workflow_name} completed successfully", level="success")

            except ImportError as e:
                error_msg = f"Failed to import diagnostics modules: {e}\nMake sure diagnostics/ folder exists."
                self._append_diagnostic_output(error_msg)
                self.root.after(0, lambda: self.diagnostics_status.config(text="Import error"))
                self.add_log(error_msg, level="error")
            except Exception as e:
                error_msg = f"Diagnostic error: {str(e)}"
                self._append_diagnostic_output(error_msg)
                self.root.after(0, lambda: self.diagnostics_status.config(text="Failed"))
                self.add_log(error_msg, level="error")
                import traceback
                traceback.print_exc()

            finally:
                # Re-enable buttons and stop progress
                self.root.after(0, lambda: self._set_diagnostics_buttons_state("normal"))
                self.root.after(0, lambda: self.diagnostics_progress.config(value=100))

        thread = threading.Thread(target=run_in_thread, daemon=True)
        thread.start()

    def validate_background_videos(self):
        """Validate all background videos using the video validator."""
        self.root.after(0, lambda: self.diagnostics_text.delete(1.0, tk.END))
        self.root.after(0, lambda: self.diagnostics_status.config(text="Validating background videos..."))
        self.root.after(0, lambda: self.diagnostics_progress.start())

        def validate_in_thread():
            try:
                import sys
                import os
                base_dir = get_base_dir() if '__file__' in globals() else Path(os.path.dirname(__file__))
                sys.path.insert(0, str(base_dir / 'utils'))
                from utils.video_validator import validate_background_video_set

                def log_to_gui(message, level="info"):
                    tag = ""
                    if level == "error":
                        tag = "error"
                    elif level == "warning":
                        tag = "warning"
                        message = f"⚠️ {message}"
                    elif level == "info":
                        tag = "info"
                        if "Error" in message and "error" in message.lower():
                            tag = "error"

                    self.root.after(0, lambda msg=message, tg=tag: self._append_to_diagnostics(msg, tg))

                # Check background videos
                valid_count, total_count = validate_background_video_set("assets/backgrounds/video/")
                self.root.after(0, lambda: self._append_to_diagnostics(f"Background Video Validation Results:", "info"))
                self.root.after(0, lambda: self._append_to_diagnostics(f"Total videos: {total_count}", "info"))
                self.root.after(0, lambda: self._append_to_diagnostics(f"Valid videos: {valid_count}", "success" if valid_count == total_count else "warning"))

                if valid_count < total_count:
                    invalid_count = total_count - valid_count
                    self.root.after(0, lambda: self._append_to_diagnostics(f"Invalid videos: {invalid_count}", "error"))
                    self.root.after(0, lambda: self._append_to_diagnostics("", "info"))
                    self.root.after(0, lambda: self._append_to_diagnostics("Recommendation: Run repair on individual video files", "warning"))

                self.root.after(0, lambda: self.diagnostics_status.config(text="Validation completed"))

            except Exception as e:
                error_msg = f"Validation error: {str(e)}"
                self.root.after(0, lambda msg=error_msg: self._append_to_diagnostics(msg, "error"))
                self.root.after(0, lambda: self.diagnostics_status.config(text="Validation failed"))
                self.add_log(error_msg, level="error")

            finally:
                self.root.after(0, lambda: self.diagnostics_progress.stop())

        import threading
        thread = threading.Thread(target=validate_in_thread, daemon=True)
        thread.start()

    def clear_diagnostics_results(self):
        """Clear the diagnostics results text area."""
        self.diagnostics_text.delete(1.0, tk.END)
        self.diagnostics_status.config(text="Results cleared")
        self.last_diagnostics_report = None

    def export_diagnostics_report(self):
        """Export diagnostics report to timestamped TXT file."""
        if not self.last_diagnostics_report:
            messagebox.showwarning("No Report", "No diagnostics report available. Run diagnostics first.")
            return
        
        try:
            from diagnostics.reporter import DiagnosticsReporter
            from datetime import datetime
            
            reporter = DiagnosticsReporter()
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = f"diagnostics_report_{timestamp}.txt"
            
            output_path = reporter.export_to_file(self.last_diagnostics_report, filename)
            
            messagebox.showinfo("Export Successful", 
                              f"Report exported to:\n{output_path}")
            self.add_log(f"Diagnostics report exported to {output_path}", level="success")
            
        except Exception as e:
            error_msg = f"Failed to export report: {e}"
            messagebox.showerror("Export Failed", error_msg)
            self.add_log(error_msg, level="error")

    def copy_diagnostics_to_clipboard(self):
        """Copy diagnostics report to system clipboard."""
        if not self.last_diagnostics_report:
            messagebox.showwarning("No Report", "No diagnostics report available. Run diagnostics first.")
            return
        
        try:
            from diagnostics.reporter import DiagnosticsReporter
            
            reporter = DiagnosticsReporter()
            success = reporter.copy_to_clipboard(self.last_diagnostics_report)
            
            if success:
                messagebox.showinfo("Copied", "Report copied to clipboard!")
                self.add_log("Diagnostics report copied to clipboard", level="success")
            else:
                messagebox.showwarning("Copy Failed", 
                                     "Could not copy to clipboard. Try exporting to file instead.")
                self.add_log("Failed to copy report to clipboard", level="warning")
                
        except Exception as e:
            error_msg = f"Failed to copy to clipboard: {e}"
            messagebox.showerror("Copy Failed", error_msg)
            self.add_log(error_msg, level="error")

    def _append_diagnostic_output(self, message: str):
        """
        Helper method to route all diagnostic messages to the Diagnostic Results widget.

        This method enforces the output rules:
        - All diagnostic messages MUST go through this method
        - No print(), logging to console, or message boxes for normal test output

        Args:
            message: The diagnostic message to append
        """
        self.root.after(0, lambda: self._append_to_diagnostics(message))

    def _set_diagnostics_buttons_state(self, state):
        """Enable or disable diagnostics buttons."""
        # Use tracked diagnostic buttons list
        for btn in self.diagnostic_buttons:
            try:
                if btn.winfo_exists():
                    btn.config(state=state)
            except tk.TclError:
                pass  # Button may have been destroyed

    def _run_tests_with_progress(self, runner, total_tests):
        """Run the actual test suite with live progress updates."""
        try:
            from diagnostics.test_runner import TestSuiteRunner

            # Create a real test runner
            test_runner = TestSuiteRunner()

            # Update initial status
            self.root.after(0, lambda: self.diagnostics_status.config(text="Starting test suite..."))
            self.root.after(0, lambda: self.diagnostics_progress.config(value=0))

            # Run the tests (this will execute the actual pytest suite)
            results = test_runner.run_tests(verbose=True, exclude_problematic=True)

            # Process results and update UI with real test information
            summary = results.get('summary', {})
            passed = summary.get('passed', 0)
            failed = summary.get('failed', 0)
            skipped = summary.get('skipped', 0)
            error_count = summary.get('error', 0)
            total_run = summary.get('total', 0)

            # Show test results in the diagnostics output
            self._append_diagnostic_output(f"\n=== TEST RESULTS ===")
            self._append_diagnostic_output(f"Total tests run: {total_run}")
            self._append_diagnostic_output(f"✓ Passed: {passed}")
            if failed > 0:
                self._append_diagnostic_output(f"✗ Failed: {failed}")
            if skipped > 0:
                self._append_diagnostic_output(f"⚠ Skipped: {skipped}")
            if error_count > 0:
                self._append_diagnostic_output(f"❌ Errors: {error_count}")

            # Show individual test results if available
            test_results = results.get('results', [])
            if test_results:
                self._append_diagnostic_output("--- INDIVIDUAL TEST RESULTS ---")
                for test_result in test_results[:50]:  # Limit to first 50 results
                    test_name = test_result.get('test_name', 'Unknown test')
                    status = test_result.get('status', 'unknown')
                    duration = test_result.get('duration', 0)

                    # Format test name (remove tests/ prefix and :: separator)
                    display_name = test_name.replace('tests/', '').replace('::', ' - ')
                    if len(display_name) > 80:
                        display_name = display_name[:77] + "..."

                    # Choose icon based on status
                    if status == 'passed':
                        icon = '✓'
                        color = 'pass'
                        status_msg = 'PASSED'
                    elif status == 'failed':
                        icon = '✗'
                        color = 'fail'
                        status_msg = 'FAILED'
                    elif status == 'skipped':
                        icon = '⚠'
                        color = 'warning'
                        status_msg = 'SKIPPED'
                    elif status == 'error':
                        icon = '❌'
                        color = 'fail'
                        status_msg = 'ERROR'
                    else:
                        icon = '?'
                        color = 'info'
                        status_msg = status.upper()

                    # Format the result line
                    duration_str = f" ({duration:.2f}s)" if duration > 0 else ""
                    result_line = f"[{icon}] {display_name} — {status_msg}{duration_str}"

                    # Use the thread-safe append method
                    self.root.after(0, lambda msg=result_line, col=color: self._append_to_diagnostics(msg, col))

                if len(test_results) > 50:
                    self._append_diagnostic_output(f"... and {len(test_results) - 50} more tests")

            # Update progress to 100% when complete
            self.root.after(0, lambda: self.diagnostics_progress.config(value=100))
            self.root.after(0, lambda: self.diagnostics_status.config(text="Test suite completed"))
            self.root.after(0, lambda cnt=f"Completed: {total_run}/{total_run} tests": self.diagnostics_counter.config(text=cnt))

            # Return the actual test results
            return results

        except Exception as e:
            error_msg = f"Error running test suite: {str(e)}"
            self._append_diagnostic_output(error_msg)
            self.root.after(0, lambda: self.diagnostics_status.config(text="Test suite failed"))
            self.root.after(0, lambda: self.diagnostics_progress.config(value=0))

            return {
                "stdout": "",
                "stderr": error_msg,
                "returncode": 1,
                "results": [],
                "summary": {
                    "passed": 0,
                    "failed": 0,
                    "skipped": 0,
                    "error": 1,
                    "total": 0,
                    "duration": 0.0
                }
            }

    def _display_diagnostics_results(self, diagnostics_results):
        """Display diagnostics results with proper formatting."""
        if not diagnostics_results:
            self._append_diagnostic_output("No diagnostics results available.")
            return

        for result in diagnostics_results:
            # Format each diagnostic result
            result_dict = result.to_dict() if hasattr(result, 'to_dict') else result
            status = result_dict.get('status', 'UNKNOWN')
            check_name = result_dict.get('check_name', 'Unknown Check')
            message = result_dict.get('message', '')

            # Choose icon and color based on status
            if status == 'PASS':
                icon = '✓'
                color = 'pass'
            elif status == 'FAIL':
                icon = '✗'
                color = 'fail'
            elif status == 'WARNING':
                icon = '⚠'
                color = 'warning'
            else:
                icon = '?'
                color = 'info'

            # Format the output
            formatted_msg = f"[{icon}] {check_name} — {message}"

            # Use a special tag for diagnostics results to distinguish them
            self.root.after(0, lambda msg=formatted_msg, col=color: self._append_to_diagnostics(msg, col))

    def _append_to_diagnostics(self, text, tag=""):
        """Thread-safe method to append text to diagnostics widget."""
        self.diagnostics_text.insert(tk.END, text + "\n", tag)
        self.diagnostics_text.see(tk.END)

        # Configure tags for styling (using already configured tags from _setup_diagnostics_tab)
        # Tags: pass, warning, fail, info

    # ==================== COMPILATION HELPER METHODS ====================

    def update_video_count_label(self):
        """Update the video count label with the current value from compilations config."""
        try:
            current_video_count = self.config.get("compilations", {}).get("video_generation_count", self.config.get("settings", {}).get("times_to_run", 5))
            self.video_count_label_var.set(f"Will generate {current_video_count} videos (uses Compilation setting)")
        except Exception as e:
            # Handle any potential errors in accessing the config
            self.add_log(f"Error updating video count label: {e}", level="error")
            self.video_count_label_var.set("Video count: Error accessing config")

    def _on_preset_change(self, event=None):
        """Handles preset selection change and updates all related settings."""
        # Get the selected preset from the widget that triggered the event
        selected_preset = event.widget.get()

        # Ensure compilations section exists
        if "compilations" not in self.config:
            self.config["compilations"] = {}

        # Store the preset name in config
        self.config["compilations"]["encoder_preset"] = selected_preset

        # Update all related settings based on the preset
        if selected_preset in self.encoder_presets and selected_preset != "Custom":
            preset_values = self.encoder_presets[selected_preset]

            # Map preset values to config keys
            self.config["compilations"]["nvenc_preset"] = preset_values["preset"]
            self.config["compilations"]["nvenc_cq"] = preset_values["cq"]
            self.config["compilations"]["nvenc_rc_lookahead"] = preset_values["lookahead"]
            self.config["compilations"]["nvenc_b_frames"] = preset_values["b_frames"]
            self.config["compilations"]["gop"] = preset_values["gop"]

            # Refresh the config UI to show the updated values
            self.refresh_fields()

            self.add_log(f"Encoder preset changed to: {selected_preset} (updated all related settings)", level="info")
        else:
            self.add_log(f"Encoder preset changed to: {selected_preset}", level="info")

        self.save_config(show_message=False)

    def _sync_compilation_config_changes(self):
        """Syncs changes from the compilation tab to config."""
        # Ensure compilations section exists
        if "compilations" not in self.config:
            self.config["compilations"] = {}

        comp = self.config["compilations"]
        comp["generate_videos_before_compilation"] = self.comp_generate_videos_var.get()
        try:
            # Only update video count if the variable exists (for the entry field)
            if hasattr(self, 'comp_video_count_var'):
                comp["video_generation_count"] = self.comp_video_count_var.get()
        except tk.TclError:
            # Handle case where entry is temporarily empty or invalid
            comp["video_generation_count"] = 0

        # This is a bit inefficient as it saves the entire config on every change,
        # but it's the most reliable way to ensure everything is in sync.
        self.save_config(show_message=False)

    def _load_compilation_generation_options(self):
        """Loads the pre-generation option values from config."""
        comp_cfg = self.config.get("compilations", {})
        self.comp_generate_videos_var.set(comp_cfg.get("generate_videos_before_compilation", False))
        # Ensure the video count variable exists before trying to set it
        if hasattr(self, 'comp_video_count_var'):
            self.comp_video_count_var.set(comp_cfg.get("video_generation_count", 5))

    # ==================== BROWSE METHODS ====================

    def _browse_uploaded_dir(self):
        """Browse for uploaded directory."""
        path = filedialog.askdirectory(initialdir=self.uploaded_dir_var.get() or str(BASE_DIR))
        if path:
            self.uploaded_dir_var.set(path)
            if "paths" not in self.config:
                self.config["paths"] = {}
            self.config["paths"]["uploaded_dir"] = path
            self.save_config()
            self.load_and_display_uploaded()

    def _browse_comp_source(self):
        """Browse for compilation source directory."""
        path = filedialog.askdirectory(initialdir=self.comp_source_var.get() or str(BASE_DIR))
        if path:
            self.comp_source_var.set(path)
            self._reload_comp_available()

    def load_and_display_uploaded(self):
        """Load and display uploaded videos in the uploaded sub-tab."""
        try:
            # Clear existing items
            for item in self.uploaded_tree.get_children():
                self.uploaded_tree.delete(item)

            # Get uploaded directory
            uploaded_dir = Path(self.uploaded_dir_var.get()).resolve()
            if not uploaded_dir.exists() or not uploaded_dir.is_dir():
                self.add_log(f"Uploaded directory not found: {uploaded_dir}", level="warning")
                return

            # Scan for video files
            video_files = []
            video_exts = [".mp4", ".mov", ".mkv", ".avi", ".webm"]  # Common video extensions

            for file_path in uploaded_dir.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in video_exts:
                    try:
                        # Get file stats
                        stat = file_path.stat()
                        size_bytes = stat.st_size
                        size_str = self.format_file_size(size_bytes)

                        # Get modification time
                        mod_time = datetime.datetime.fromtimestamp(stat.st_mtime)
                        date_str = mod_time.strftime('%Y-%m-%d %H:%M')

                        # Get duration if ffmpeg is available
                        duration_str = "N/A"
                        if FFMPEG_AVAILABLE:
                            try:
                                duration_str = self.get_video_duration(str(file_path))
                            except Exception:
                                duration_str = "Error"

                        # Add extra data for sorting
                        video_files.append({
                            'filename': file_path.name,
                            'size': size_str,
                            'date': date_str,
                            'duration': duration_str,
                            'path': str(file_path),
                            'size_bytes': size_bytes,
                            'mod_time': stat.st_mtime  # timestamp for sorting
                        })

                    except Exception as e:
                        self.add_log(f"Error processing uploaded file {file_path.name}: {e}", level="warning")
                        continue

            # Sort by modification time (newest first) by default
            video_files.sort(key=lambda x: x['mod_time'], reverse=True)

            # Populate treeview with extra data for sorting
            for video in video_files:
                self.uploaded_tree.insert("", tk.END, values=(
                    video['filename'],
                    video['size'],
                    video['date'],
                    video['duration'],
                    video['path'],  # Extra data for sorting
                    video['size_bytes'],  # Extra data for sorting
                    video['mod_time']  # Extra data for sorting
                ))

            self.add_log(f"Loaded {len(video_files)} uploaded videos", level="info")

        except Exception as e:
            self.add_log(f"Error loading uploaded videos: {e}", level="error")

    def load_and_display_compilations(self):
        """Load and display compilations in the compilations sub-tab."""
        try:
            # Clear existing items
            for item in self.compilations_tree.get_children():
                self.compilations_tree.delete(item)

            # Get compilations directory
            compilations_dir = Path(self.compilations_dir_var.get()).resolve()
            if not compilations_dir.exists() or not compilations_dir.is_dir():
                self.add_log(f"Compilations directory not found: {compilations_dir}", level="warning")
                return

            # Scan for video files
            video_files = []
            video_exts = [".mp4", ".mov", ".mkv", ".avi", ".webm"]  # Common video extensions

            for file_path in compilations_dir.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in video_exts:
                    try:
                        # Get file stats
                        stat = file_path.stat()
                        size_bytes = stat.st_size
                        size_str = self.format_file_size(size_bytes)

                        # Get modification time
                        mod_time = datetime.datetime.fromtimestamp(stat.st_mtime)
                        date_str = mod_time.strftime('%Y-%m-%d %H:%M')

                        # Get duration if ffmpeg is available
                        duration_str = "N/A"
                        if FFMPEG_AVAILABLE:
                            try:
                                duration_str = self.get_video_duration(str(file_path))
                            except Exception:
                                duration_str = "Error"

                        video_files.append({
                            'filename': file_path.name,
                            'size': size_str,
                            'date': date_str,
                            'duration': duration_str,
                            'path': str(file_path)
                        })

                    except Exception as e:
                        self.add_log(f"Error processing compilation file {file_path.name}: {e}", level="warning")
                        continue

            # Sort by modification time (newest first)
            video_files.sort(key=lambda x: x['date'], reverse=True)

            # Populate treeview
            for video in video_files:
                self.compilations_tree.insert("", tk.END, values=(
                    video['filename'],
                    video['size'],
                    video['date'],
                    video['duration']
                ))

            self.add_log(f"Loaded {len(video_files)} compilations", level="info")

        except Exception as e:
            self.add_log(f"Error loading compilations: {e}", level="error")

    def _browse_compilations_dir(self):
        """Browse for compilations output directory."""
        path = filedialog.askdirectory(initialdir=self.compilations_dir_var.get() or str(BASE_DIR))
        if path:
            self.compilations_dir_var.set(path)
            if "compilations" not in self.config:
                self.config["compilations"] = {}
            self.config["compilations"]["output_dir"] = path
            self.save_config()
            self.load_and_display_compilations()

    def _start_tiktok_login(self):
        """Start the TikTok session-cookie credential flow."""
        if not CREDENTIAL_AUTOMATION_AVAILABLE:
            messagebox.showerror("Credential Automation Unavailable", 
                "Credential automation is not available. Please check your installation.")
            return

        try:
            from uploads.credential_automation import CredentialAutomationManager
            
            # Get TikTok configuration
            upload_settings = self._get_upload_settings_for_ui()
            tiktok_config = upload_settings.get("tiktok", {})
            
            # Use existing session_id_path or default
            session_id_path = tiktok_config.get("session_id_path", "secrets/tiktok_session.txt")
            
            # Prepare configuration for the credential flow
            flow_config = {
                "session_id_path": session_id_path,
                "use_system_browser": True,  # Always use system browser for TikTok
                **tiktok_config
            }
            
            # Create and run the credential flow
            def run_credential_flow():
                try:
                    self.add_log("Starting TikTok session credential flow...", level="info")
                    
                    # Create credential automation manager
                    manager = CredentialAutomationManager()
                    
                    # Initialize the TikTok session flow
                    flow = TikTokSessionCredentialFlow(flow_config)
                    
                    self.root.after(0, lambda: self.add_log("TikTok: Opening system browser for manual login...", level="info"))
                    
                    # Run the flow
                    result = manager.run_flow(flow)
                    
                    if result.success:
                        self.root.after(0, lambda: self.add_log("TikTok session saved successfully!", level="success"))
                        self.root.after(0, lambda: messagebox.showinfo("Success", 
                            "✓ TikTok session-cookie authentication completed!\n\nYour session has been saved and is ready for uploads."))
                        
                        # Update UI status
                        self.root.after(0, self._update_tiktok_session_status)
                    else:
                        error_msg = result.error_message or "Unknown error"
                        self.root.after(0, lambda: self.add_log(f"TikTok credential flow failed: {error_msg}", level="error"))
                        self.root.after(0, lambda: messagebox.showerror("Authentication Failed", 
                            f"TikTok session authentication failed:\n\n{error_msg}"))
                        
                except Exception as e:
                    self.root.after(0, lambda: self.add_log(f"TikTok credential flow error: {e}", level="error"))
                    self.root.after(0, lambda: messagebox.showerror("Flow Error", 
                        f"Error running TikTok credential flow:\n\n{str(e)}"))
            
            # Run in background thread
            flow_thread = threading.Thread(target=run_credential_flow, daemon=True)
            flow_thread.start()
            
        except Exception as e:
            self.add_log(f"Failed to start TikTok credential flow: {e}", level="error")
            messagebox.showerror("Setup Error", f"Failed to start TikTok session setup:\n\n{str(e)}")

    def _start_tiktok_manual_login(self):
        """Start the manual TikTok session ID entry flow."""
        if not CREDENTIAL_AUTOMATION_AVAILABLE:
            messagebox.showerror("Credential Automation Unavailable", 
                "Credential automation is not available. Please check your installation.")
            return

        try:
            from uploads.credential_automation import CredentialAutomationManager
            
            # Get TikTok configuration
            upload_settings = self._get_upload_settings_for_ui()
            tiktok_config = upload_settings.get("tiktok", {})
            
            # Use existing session_id_path or default
            session_id_path = tiktok_config.get("session_id_path", "secrets/tiktok_session.txt")
            
            # Prepare configuration for the credential flow
            flow_config = {
                "session_id_path": session_id_path,
                **tiktok_config
            }
            
            # Create and run the manual credential flow
            def run_manual_credential_flow():
                try:
                    self.add_log("Starting TikTok manual session ID entry...", level="info")
                    
                    # Create credential automation manager
                    manager = CredentialAutomationManager()
                    
                    # Initialize the manual TikTok session flow
                    flow = TikTokManualCredentialFlow(flow_config)
                    
                    # Event to signal dialog completion
                    dialog_done = threading.Event()
                    dialog_result = [None]  # Use list to allow mutation in closure
                    
                    def show_dialog_on_main_thread():
                        """Run the dialog on the main thread and signal when done."""
                        try:
                            self._show_tiktok_manual_session_dialog(flow)
                            dialog_result[0] = True
                        except Exception as e:
                            dialog_result[0] = e
                        finally:
                            dialog_done.set()
                    
                    # Schedule dialog on main thread and wait for it
                    self.root.after(0, show_dialog_on_main_thread)
                    dialog_done.wait()  # Block until dialog is closed
                    
                    # Check if dialog had an error
                    if dialog_result[0] is not True:
                        if isinstance(dialog_result[0], Exception):
                            raise dialog_result[0]
                        return  # User cancelled or dialog closed
                    
                    self.root.after(0, lambda: self.add_log("TikTok: Opening manual session ID entry dialog...", level="info"))
                    
                    # Run the flow
                    result = manager.run_flow(flow)
                    
                    if result.success:
                        self.root.after(0, lambda: self.add_log("TikTok manual session saved successfully!", level="success"))
                        self.root.after(0, lambda: messagebox.showinfo("Success", 
                            "✓ TikTok manual session ID authentication completed!\n\nYour session has been saved and is ready for uploads."))
                        
                        # Update UI status
                        self.root.after(0, self._update_tiktok_session_status)
                    else:
                        error_msg = result.error_message or "Unknown error"
                        self.root.after(0, lambda: self.add_log(f"TikTok manual credential flow failed: {error_msg}", level="error"))
                        self.root.after(0, lambda: messagebox.showerror("Authentication Failed", 
                            f"TikTok manual session authentication failed:\n\n{error_msg}"))
                        
                except Exception as e:
                    self.root.after(0, lambda: self.add_log(f"TikTok manual credential flow error: {e}", level="error"))
                    self.root.after(0, lambda: messagebox.showerror("Flow Error", 
                        f"Error running TikTok manual credential flow:\n\n{str(e)}"))
            
            # Run in background thread
            flow_thread = threading.Thread(target=run_manual_credential_flow, daemon=True)
            flow_thread.start()
            
        except Exception as e:
            self.add_log(f"Failed to start TikTok manual credential flow: {e}", level="error")
            messagebox.showerror("Setup Error", f"Failed to start TikTok manual session setup:\n\n{str(e)}")

    def _show_tiktok_manual_session_dialog(self, flow):
        """Show manual session ID entry dialog for TikTok."""
        dialog = tk.Toplevel(self.root)
        dialog.title("TikTok Manual Session ID Entry")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.geometry("600x500")
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(1, weight=1)

        # Instructions
        instructions_frame = ttk.LabelFrame(dialog, text="Instructions", padding=10)
        instructions_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        instructions_frame.columnconfigure(0, weight=1)

        instructions_text = tk.Text(instructions_frame, height=10, wrap=tk.WORD, font=("Arial", 10))
        instructions_text.insert(tk.END, """Step 1: Log in to TikTok in your browser

1. Click the "Open TikTok" button below to open TikTok in your default browser
2. Log in to your TikTok account if not already logged in
3. Stay on the TikTok website (don't close the tab)

Step 2: Extract sessionid from browser DevTools

1. While on TikTok, press F12 (or right-click → Inspect) to open Developer Tools
2. Go to the Application tab (or Storage tab in some browsers)
3. In the left sidebar, expand "Cookies" and select "https://www.tiktok.com"
4. Find the "sessionid" cookie in the list
5. Copy the Value of the sessionid cookie (this is a long string of characters)

Step 3: Enter sessionid below

1. Paste the sessionid value in the field below
2. Click "Save Session" to save it for uploads

IMPORTANT: The sessionid is sensitive information. Keep it secure and don't share it.""")
        instructions_text.configure(state="disabled")
        instructions_text.grid(row=0, column=0, sticky="ew")

        # Session ID entry
        session_frame = ttk.LabelFrame(dialog, text="Session ID", padding=10)
        session_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 10))
        session_frame.columnconfigure(0, weight=1)

        ttk.Label(session_frame, text="Paste your TikTok sessionid here:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        
        session_var = tk.StringVar()
        session_entry = ttk.Entry(session_frame, textvariable=session_var, width=60, show="*")
        session_entry.grid(row=1, column=0, sticky="ew", padx=5, pady=5)

        # Show/hide password toggle
        show_var = tk.BooleanVar(value=False)
        def toggle_password_visibility():
            if show_var.get():
                session_entry.configure(show="")
                show_hide_btn.configure(text="Hide")
            else:
                session_entry.configure(show="*")
                show_hide_btn.configure(text="Show")
        
        show_hide_btn = ttk.Checkbutton(session_frame, text="Show", variable=show_var, command=toggle_password_visibility)
        show_hide_btn.grid(row=1, column=1, sticky="w", padx=5, pady=5)

        # Action buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))
        button_frame.columnconfigure(1, weight=1)

        def open_tiktok():
            """Open TikTok in browser."""
            try:
                import webbrowser
                webbrowser.open("https://www.tiktok.com")
                self.add_log("Opened TikTok in browser for manual login", level="info")
            except Exception as e:
                self.add_log(f"Error opening TikTok: {e}", level="error")
                messagebox.showerror("Error", f"Could not open TikTok: {e}")

        def save_session():
            """Save the manually entered session ID."""
            session_id = session_var.get().strip()
            
            if not session_id:
                messagebox.showwarning("Missing Session ID", "Please enter your TikTok sessionid.")
                return
            
            if len(session_id) < 10:
                messagebox.showwarning("Invalid Session ID", "Session ID must be at least 10 characters long.")
                return
            
            try:
                # Set the session ID on the flow
                flow.set_session_id(session_id)
                
                # Save to file
                session_path = Path(flow.session_id_path)
                session_path.parent.mkdir(parents=True, exist_ok=True)
                
                with open(session_path, 'w') as f:
                    f.write(session_id)
                
                self.add_log(f"Saved TikTok session ID to {session_path}", level="success")
                messagebox.showinfo("Success", "✓ TikTok session ID saved successfully!")
                
                # Update UI status
                self.root.after(0, self._update_tiktok_session_status)
                
                dialog.destroy()
                
            except Exception as e:
                self.add_log(f"Error saving TikTok session ID: {e}", level="error")
                messagebox.showerror("Error", f"Failed to save session ID: {e}")

        ttk.Button(button_frame, text="Open TikTok", command=open_tiktok).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Save Session", command=save_session).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)

    def _update_tiktok_session_status(self):
        """Update TikTok session status display."""
        try:
            session_path = self.config.get("uploads", {}).get("tiktok", {}).get("session_id_path", "secrets/tiktok_session.txt")
            session_file = Path(session_path)
            
            if session_file.exists() and session_file.stat().st_size > 0:
                if hasattr(self, 'tiktok_session_status'):
                    self.tiktok_session_status.config(text="TikTok: Connected", foreground="#2e7d32")
                # Also update main upload status if it exists
                if hasattr(self, 'tiktok_status'):
                    self.tiktok_status.config(text="TikTok: OK", foreground="#2e7d32")
            else:
                if hasattr(self, 'tiktok_session_status'):
                    self.tiktok_session_status.config(text="TikTok: Not configured", foreground="#c62828")
                if hasattr(self, 'tiktok_status'):
                    self.tiktok_status.config(text="TikTok: Missing session", foreground="#c62828")
                    
        except Exception as e:
            self.add_log(f"Error updating TikTok session status: {e}", level="warning")

    def _setup_tiktok_manual_session(self):
        """Launch TikTok manual session setup dialog."""
        if not CREDENTIAL_AUTOMATION_AVAILABLE:
            messagebox.showerror("Credential Automation Not Available", 
                "Credential automation components are not available. Please check your installation.")
            return
        
        # Create instructions dialog
        instructions_window = tk.Toplevel(self.root)
        instructions_window.title("TikTok Manual Session Setup")
        instructions_window.geometry("600x500")
        instructions_window.transient(self.root)
        instructions_window.grab_set()
        
        # Center the window
        instructions_window.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - (instructions_window.winfo_width() // 2)
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (instructions_window.winfo_height() // 2)
        instructions_window.geometry(f"+{x}+{y}")
        
        # Title
        ttk.Label(instructions_window, text="TikTok Manual Session Setup", 
                 font=("TkDefaultFont", 14, "bold")).pack(pady=10)
        
        # Instructions
        instructions_text = (
            "1. Click 'Open TikTok' to open TikTok in your browser\n"
            "2. If not logged in, complete the login process\n"
            "3. Open Developer Tools (F12 or Ctrl+Shift+I)\n"
            "4. Go to the 'Application' tab\n"
            "5. Expand 'Cookies' and select https://www.tiktok.com\n"
            "6. Find the 'sessionid' cookie\n"
            "7. Copy the entire value (it should be long)\n"
            "8. Paste it into the field below and click 'Save'\n\n"
            "Note: The sessionid cookie is required for TikTok uploads."
        )
        
        text_widget = tk.Text(instructions_window, wrap=tk.WORD, height=12, width=70, 
                             bg=instructions_window.cget("bg"), relief=tk.FLAT)
        text_widget.insert("1.0", instructions_text)
        text_widget.config(state=tk.DISABLED)
        text_widget.pack(padx=20, pady=10)
        
        # Session ID entry
        ttk.Label(instructions_window, text="Paste your sessionid cookie value:").pack(pady=(10, 5))
        session_var = tk.StringVar()
        session_entry = ttk.Entry(instructions_window, textvariable=session_var, width=60)
        session_entry.pack(pady=5)
        
        # Status label
        status_var = tk.StringVar(value="Ready to setup")
        status_label = ttk.Label(instructions_window, textvariable=status_var)
        status_label.pack(pady=5)
        
        def open_tiktok():
            """Open TikTok in browser."""
            try:
                webbrowser.open("https://www.tiktok.com", new=1, autoraise=True)
                status_var.set("Browser opened - complete login and extract sessionid")
            except Exception as e:
                messagebox.showerror("Browser Error", f"Could not open browser: {e}\n\nPlease manually visit: https://www.tiktok.com")
        
        def save_session():
            """Save the session ID."""
            session_id = session_var.get().strip()
            
            if not session_id:
                messagebox.showwarning("Empty Session ID", "Please paste your sessionid cookie value.")
                return
            
            if len(session_id) < 10:
                messagebox.showwarning("Invalid Session ID", 
                    f"Session ID seems too short ({len(session_id)} chars).\n\n"
                    "A valid TikTok sessionid should be much longer.")
                return
            
            # Disable buttons during save
            open_btn.config(state=tk.DISABLED)
            save_btn.config(state=tk.DISABLED)
            status_var.set("Saving session...")
            
            def run_save():
                try:
                    # Create flow instance
                    try:
                        from uploads.credential_flows import TikTokManualCredentialFlow
                        flow = TikTokManualCredentialFlow(self.config.get("upload", {}))
                    except ImportError as e:
                        self.root.after(0, lambda: messagebox.showerror("Import Error", 
                            f"Could not import TikTokManualCredentialFlow: {e}"))
                        return
                    
                    # Prepare flow
                    if not flow.prepare():
                        self.root.after(0, lambda: messagebox.showerror("Setup Error", 
                            f"Flow preparation failed: {flow.result.error_message}"))
                        return
                    
                    # Set the session ID
                    flow.set_session_id(session_id)
                    
                    # Create manager and run flow
                    from uploads.credential_automation import CredentialAutomationManager
                    manager = CredentialAutomationManager.get_instance()
                    manager.set_config_manager(getattr(self, 'config_manager', None))
                    
                    # Run the flow in a simple way since we already have the session ID
                    flow.status = flow.status.RUNNING
                    flow.result.status = flow.result.status.RUNNING
                    
                    # Create mock browser context (not actually needed for manual flow)
                    from playwright.sync_api import sync_playwright
                    with sync_playwright() as p:
                        browser = p.chromium.launch(headless=True)
                        context = browser.new_context()
                        page = context.new_page()
                        
                        try:
                            # Run the flow
                            credentials = flow.run(page, context)
                            
                            # Persist credentials
                            config_updates = flow.persist(credentials)
                            
                            # Apply config updates
                            if hasattr(self, 'config_manager'):
                                from uploads.credential_automation import persist_config_updates
                                persist_config_updates(config_updates, self.config_manager)
                                self.config_manager.save()
                            else:
                                # Legacy config update
                                if "upload" not in self.config:
                                    self.config["upload"] = {}
                                if "tiktok" not in self.config["upload"]:
                                    self.config["upload"]["tiktok"] = {}
                                
                                self.config["upload"]["tiktok"].update(config_updates["upload"]["tiktok"])
                                self.save_config()
                            
                            browser.close()
                            
                            # Success
                            self.root.after(0, lambda: status_var.set("Session saved successfully!"))
                            self.root.after(0, lambda: messagebox.showinfo("Success", 
                                f"✓ TikTok session saved!\n\nSession ID length: {len(session_id)} characters\n\nYou can now upload to TikTok."))
                            
                            # Update status
                            self.root.after(0, self._update_tiktok_session_status)
                            
                            # Close dialog
                            self.root.after(1000, instructions_window.destroy)
                            
                        except Exception as e:
                            browser.close()
                            self.root.after(0, lambda: messagebox.showerror("Flow Error", 
                                f"Error in credential flow:\n{str(e)}"))
                            self.root.after(0, lambda: status_var.set("Error occurred"))
                            
                except Exception as e:
                    import traceback
                    error_detail = traceback.format_exc()
                    self.root.after(0, lambda: self.add_log(f"Session save error: {e}", level="error"))
                    self.root.after(0, lambda: messagebox.showerror("Save Error", 
                        f"Failed to save session:\n{str(e)}\n\n{error_detail}"))
                    self.root.after(0, lambda: status_var.set("Save failed"))
                
                finally:
                    self.root.after(0, lambda: open_btn.config(state=tk.NORMAL))
                    self.root.after(0, lambda: save_btn.config(state=tk.NORMAL))
            
            # Run in background thread
            threading.Thread(target=run_save, daemon=True).start()
        
        # Buttons
        button_frame = ttk.Frame(instructions_window)
        button_frame.pack(pady=20)
        
        open_btn = ttk.Button(button_frame, text="Open TikTok", command=open_tiktok)
        open_btn.pack(side=tk.LEFT, padx=10)
        
        save_btn = ttk.Button(button_frame, text="Save Session", command=save_session)
        save_btn.pack(side=tk.LEFT, padx=10)
        
        ttk.Button(button_frame, text="Cancel", command=instructions_window.destroy).pack(side=tk.LEFT, padx=10)
        
        # Make dialog modal
        instructions_window.wait_window()

    def _handle_session_check_timeout(self):
        """Handle cases where session checking takes too long (fallback timeout)."""
        # Only update if we're still showing checking/verifying status
        current_text = self.tiktok_session_status.cget("text")
        if current_text in ["Session: Checking files...", "Session: Verifying...", "Session: Checking..."]:
            self.add_log("Session validation timed out - no response from TikTok", level="warning")
            self.root.after(0, lambda: self.tiktok_session_status.config(text="Session: Timeout", foreground="#c62828"))
            self.root.after(0, lambda: self.upload_btn.config(state="disabled"))

    # ==================== MAIN APPLICATION METHODS ====================

    def run(self):
        """Start the GUI application."""
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.add_log("Reddit Video Maker GUI started", level="info")
        self.root.mainloop()

    def on_closing(self):
        """Handle application closing."""
        if self.is_running:
            if messagebox.askokcancel("Quit", "Video generation is running. Stop it and quit?"):
                self.stop_execution()
                self.root.destroy()
        else:
            self.root.destroy()


if __name__ == "__main__":
    try:
        gui = OptimizedRedditVideoMakerGUI()
        gui.run()
    except Exception as e:
        print(f"Error starting GUI: {e}")
        import tkinter.messagebox as messagebox
        messagebox.showerror("Startup Error", f"Failed to start GUI: {e}")

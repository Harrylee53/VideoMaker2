# GUInew.py - Reddit Video Maker GUI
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
import time  # Added for time tracking
import tkinter.font as tkfont
import yt_dlp
import tkinter.simpledialog as simpledialog

# Constants
BASE_DIR = Path(__file__).resolve().parent
CONFIG_FILE = str(BASE_DIR / "config.toml")
VIDEO_DATA_FILE = str(BASE_DIR / "video_creation" / "data" / "videos.json")
RESULTS_BASE_DIR = str(BASE_DIR / "results")
BACKGROUND_VIDEOS_FILE = Path(__file__).resolve().parent / "utils" / "background_videos.json"

# Try to import ffmpeg for video duration
try:
    import ffmpeg
    FFMPEG_AVAILABLE = True
except ImportError:
    FFMPEG_AVAILABLE = False
    print("Warning: ffmpeg-python not found. Video duration will not be displayed.")
# Allowed TTS providers (Ensure PyTTSX is included)
TTS_PROVIDERS = [
    "GoogleTranslate",
    "AWSPolly",
    "StreamlabsPolly",
    "TikTok",
    "PyTTSX",  # Added/Confirmed PyTTSX
    "ElevenLabs",
]
# Supported languages with user-friendly names
LANGUAGE_OPTIONS = [
    ("Auto Detect", "auto"),
    ("English", "en"),
    ("English (United States)", "en"), # Maps to 'en'
    ("English (United Kingdom)", "en"), # Maps to 'en'
    ("English (Canada)", "en"),       # Maps to 'en'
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
    # Add more languages as needed
]
DISPLAY_TO_CODE = {display: code for display, code in LANGUAGE_OPTIONS}
CODE_TO_DISPLAY = {}
for display, code in LANGUAGE_OPTIONS:
    if code not in CODE_TO_DISPLAY:
        CODE_TO_DISPLAY[code] = display
POLLY_VOICES = [
    "Brian", "Emma", "Russell", "Joey", "Matthew", "Joanna", "Kimberly", "Amy",
    "Geraint", "Nicole", "Justin", "Ivy", "Kendra", "Salli", "Raveena"
]
TIKTOK_DISPLAY_TO_CODE = {
    "Ghost Face": "en_us_ghostface", "Chewbacca": "en_us_chewbacca", "C3PO": "en_us_c3po",
    "Stitch": "en_us_stitch", "Stormtrooper": "en_us_stormtrooper", "Rocket": "en_us_rocket",
    "English AU - Female": "en_au_001", "English AU - Male": "en_au_002",
    "English UK - Male 1": "en_uk_001", "English UK - Male 2": "en_uk_003",
    "English US - Female (Int. 1)": "en_us_001", "English US - Female (Int. 2)": "en_us_002",
    "English US - Male 1": "en_us_006", "English US - Male 2": "en_us_007",
    "English US - Male 3": "en_us_009", "English US - Male 4": "en_us_010",
    "French - Male 1": "fr_001", "French - Male 2": "fr_002", "German - Female": "de_001",
    "German - Male": "de_002", "Spanish - Male": "es_002", "Spanish MX - Male": "es_mx_002",
    "Portuguese BR - Female 1": "br_001", "Portuguese BR - Female 2": "br_003",
    "Portuguese BR - Female 3": "br_004", "Portuguese BR - Male": "br_005",
    "Indonesian - Female": "id_001", "Japanese - Female 1": "jp_001",
    "Japanese - Female 2": "jp_003", "Japanese - Female 3": "jp_005", "Japanese - Male": "jp_006",
    "Korean - Male 1": "kr_002", "Korean - Female": "kr_003", "Korean - Male 2": "kr_004"
}
TIKTOK_CODE_TO_DISPLAY = {v: k for k, v in TIKTOK_DISPLAY_TO_CODE.items()}

class RedditVideoMakerGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Reddit Video Maker - Config & Execution GUI")
        self.root.geometry("1400x800")
        self.root.minsize(1200, 700)
        self.template_config = {}
        self.config = {}
        self.input_widgets = {}
        self.process = None
        self.process_queue = queue.Queue()
        self.is_running = False
        # --- Add Counter Variable for Progress ---
        self.completed_count = 0
        # ---------------------------------------
        # --- Video List Data for Completed Videos Tab ---
        self.video_data = [] # Stores loaded video info
        # ------------------------------------------------
        # --- Variables for sorting in Completed Videos Tab ---
        # Dictionary to store the sort state for each column: {column_name: 'asc'|'desc'|None}
        self.column_sort_states = {}
        # --- Progress tracking variables ---
        self.batch_size = 1
        self.current_video = 0
        self.start_time = None
        self.last_progress = 0 # Track last render progress
        # --- Compilation Tab Variables ---
        self.comp_generate_videos_var = tk.BooleanVar()
        self.comp_video_count_var = tk.IntVar()
        self.encoder_preset_var = tk.StringVar()
        # -----------------------------------------------------
        self.setup_ui()
        self.load_config()

    def setup_ui(self):
        """Set up the main user interface."""
        # Base fonts
        self.base_font = tkfont.nametofont("TkDefaultFont")
        self.text_font = tkfont.nametofont("TkTextFont")
        self.fixed_font = tkfont.nametofont("TkFixedFont")
        self.default_font_size = self.base_font.cget("size")

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Set up all tabs
        self.setup_config_tab()
        self.setup_video_generator_tab()
        self.setup_logs_tab()
        self.setup_completed_videos_tab()
        self.setup_backgrounds_tab()
        self.setup_accessibility_tab()
        self.setup_compilation_generator_tab()
        self.setup_documentation_tab()
        self.setup_uploads_tab()
        self.setup_diagnostics_tab()

        self.setup_status_bar()

    # --- Updated load_background_videos method ---
    def add_background_action(self, bg_type):
        """Add a new background video or audio entry to the JSON file."""
        if bg_type not in ["video", "audio"]:
            messagebox.showerror("Error", "Invalid background type.")
            return

        # Prompt for common fields
        uri = simpledialog.askstring("Add Background", "Enter the YouTube URI:")
        if not uri:
            return  # User canceled

        filename = simpledialog.askstring("Add Background", "Enter the filename (no extension):")
        if not filename:
            return

        credit = simpledialog.askstring("Add Background", "Enter the credit (e.g., creator name):")
        if not credit:
            return

        # For videos, prompt for position (optional, default "center")
        pos = "center"  # Default
        if bg_type == "video":
            pos = simpledialog.askstring("Add Background Video", "Enter the position (e.g., 'center', or leave blank for default):") or "center"

        # Load existing data
        json_path = Path(__file__).resolve().parent / "utils" / f"background_{bg_type}s.json"
        if not json_path.exists():
            messagebox.showerror("Error", f"JSON file not found: {json_path}")
            return

        with open(json_path, "r") as f:
            data = json.load(f)

        # Add new entry (key is typically the name or a unique identifier)
        new_key = filename.lower().replace(" ", "_")  # Generate a key from filename
        if bg_type == "video":
            data[new_key] = [uri, filename, credit, pos]
        else:  # Audio
            data[new_key] = [uri, filename, credit]

        # Save back to JSON
        with open(json_path, "w") as f:
            json.dump(data, f, indent=4)

        self.load_backgrounds() # Refresh the Treeview in the GUI
        messagebox.showinfo("Success", f"Added new background {bg_type}: {filename}")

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
        json_path = Path(__file__).resolve().parent / "utils" / f"background_{bg_type}s.json"
        if not json_path.exists():
            messagebox.showerror("Error", f"JSON file not found: {json_path}")
            return {}

        with open(json_path, "r") as f:
            data = json.load(f)
        
        # Remove any "__comment" keys if present
        data.pop("__comment", None)
        return data

    # --- REPLACED setup_backgrounds_tab method ---
    def setup_backgrounds_tab(self):
        """Tab to list, add, and delete background videos (merged from web GUI)."""
        self.backgrounds_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.backgrounds_frame, text="Backgrounds")

        # Top controls: refresh
        ctrl_frame = ttk.Frame(self.backgrounds_frame)
        ctrl_frame.pack(fill=tk.X, padx=5, pady=5)
        self.refresh_bg_btn = ttk.Button(ctrl_frame, text="Refresh", command=self.load_backgrounds) # Reuse load_backgrounds
        self.refresh_bg_btn.pack(side=tk.LEFT, padx=5)
        # Save button added to controls
        self.save_bg_btn = ttk.Button(ctrl_frame, text="Save Changes", command=self.save_background_videos) # New save method
        self.save_bg_btn.pack(side=tk.LEFT, padx=5)

        # Tree of backgrounds
        tree_frame = ttk.Frame(self.backgrounds_frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.bg_tree = ttk.Treeview(tree_frame, columns=("key", "youtube", "file", "citation", "position"), show="headings")
        self.bg_tree.heading("key", text="Key")
        self.bg_tree.heading("youtube", text="YouTube URL")
        self.bg_tree.heading("file", text="Filename")
        self.bg_tree.heading("citation", text="Citation")
        self.bg_tree.heading("position", text="Position")
        self.bg_tree.column("key", width=160, anchor='w')
        self.bg_tree.column("youtube", width=260, anchor='w')
        self.bg_tree.column("file", width=180, anchor='w')
        self.bg_tree.column("citation", width=180, anchor='w')
        self.bg_tree.column("position", width=100, anchor='center')
        v_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.bg_tree.yview)
        h_scroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.bg_tree.xview)
        self.bg_tree.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)
        self.bg_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)

        # Bind selection event to populate input fields
        self.bg_tree.bind("<<TreeviewSelect>>", self.on_background_select)

        # Input fields and Buttons (LabelFrame)
        form = ttk.LabelFrame(self.backgrounds_frame, text="Edit Background", padding=10)
        form.pack(fill=tk.X, padx=5, pady=5)

        # Key
        ttk.Label(form, text="Key:").grid(row=0, column=0, sticky="e", padx=5, pady=2)
        self.bg_key_var = tk.StringVar()
        self.bg_key_entry = ttk.Entry(form, textvariable=self.bg_key_var, width=40)
        self.bg_key_entry.grid(row=0, column=1, sticky="w", padx=5, pady=2)

        # YouTube URL
        ttk.Label(form, text="YouTube link:").grid(row=1, column=0, sticky="e", padx=5, pady=2)
        self.bg_youtube_var = tk.StringVar()
        self.bg_youtube_entry = ttk.Entry(form, textvariable=self.bg_youtube_var, width=60)
        self.bg_youtube_entry.grid(row=1, column=1, sticky="w", padx=5, pady=2)

        # Filename
        ttk.Label(form, text="Filename:").grid(row=2, column=0, sticky="e", padx=5, pady=2)
        self.bg_file_var = tk.StringVar()
        self.bg_file_entry = ttk.Entry(form, textvariable=self.bg_file_var, width=40)
        self.bg_file_entry.grid(row=2, column=1, sticky="w", padx=5, pady=2)

        # Citation
        ttk.Label(form, text="Credit (optional):").grid(row=3, column=0, sticky="e", padx=5, pady=2)
        self.bg_citation_var = tk.StringVar()
        self.bg_citation_entry = ttk.Entry(form, textvariable=self.bg_citation_var, width=40)
        self.bg_citation_entry.grid(row=3, column=1, sticky="w", padx=5, pady=2)

        # Position
        ttk.Label(form, text="Vertical position:").grid(row=4, column=0, sticky="e", padx=5, pady=2)
        self.bg_position_var = tk.StringVar()
        self.bg_position_entry = ttk.Entry(form, textvariable=self.bg_position_var, width=20)
        self.bg_position_entry.grid(row=4, column=1, sticky="w", padx=5, pady=2)

        # Buttons
        btns = ttk.Frame(form)
        btns.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8,0))
        self.add_bg_btn = ttk.Button(btns, text="Add Background", command=self.add_video_background) # New add method
        self.add_bg_btn.pack(side=tk.LEFT, padx=5)
        self.update_bg_btn = ttk.Button(btns, text="Update Selected", command=self.update_selected_background) # New update method
        self.update_bg_btn.pack(side=tk.LEFT, padx=5)
        self.del_bg_btn = ttk.Button(btns, text="Delete Selected", command=self.delete_selected_background) # New delete method
        self.del_bg_btn.pack(side=tk.LEFT, padx=5)
        self.clear_form_btn = ttk.Button(btns, text="Clear Form", command=self.clear_background_inputs)
        self.clear_form_btn.pack(side=tk.LEFT, padx=5)
        self.clear_current_bg_btn = ttk.Button(btns, text="Clear Current (config)", command=self._clear_current_background_setting)
        self.clear_current_bg_btn.pack(side=tk.LEFT, padx=5)

        # If you still have buttons that call add_background_action, ensure they use lambda:
        # add_video_btn = ttk.Button(self.backgrounds_frame, text="Add Background Video (Old)", command=lambda: self.add_background_action("video"))
        # add_audio_btn = ttk.Button(self.backgrounds_frame, text="Add Background Audio (Old)", command=lambda: self.add_background_action("audio"))

        # Load data initially
        self.load_backgrounds() # Initial load

    # --- New Methods for Backgrounds Tab ---

    def load_backgrounds(self):
        """Load and display background videos in the Treeview."""
        # Clear existing items
        for item in self.bg_tree.get_children():
            self.bg_tree.delete(item)

        background_data = self.load_background_videos()
        for key, value in background_data.items():
            if key != "__comment":  # Skip the comment
                # value is a list [url, filename, credit, position], match to columns
                if isinstance(value, list) and len(value) >= 4:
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
            ydl_opts = {
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best', # Prioritize mp4
                'outtmpl': str(full_file_path), # Save to the specific path
                'noplaylist': True, # Ensure only the video is downloaded
                'quiet': False, # Set to True if you want less output from yt-dlp in the logs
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
        self.bg_position_var.set("")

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
                # Store as list [url, filename, credit, position]
                new_data[key] = [url, filename, credit, position]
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

    # --- End New Methods for Backgrounds Tab ---

    # --- Rest of the methods remain largely unchanged ---
    # (Only the parts related to the Backgrounds tab were modified above)
    # --- Keeping the rest of your original code for brevity ---
    # You would paste the rest of your original methods here (setup_config_tab, setup_video_generator_tab, etc.)
    # Make sure to update any calls to `load_backgrounds` if the signature or behavior changed significantly.
    # For this update, `load_backgrounds` is just the population method, and `save_background_videos` handles saving.

    def setup_config_tab(self):
        config_frame = ttk.Frame(self.notebook)
        self.notebook.add(config_frame, text="Configuration")
        container = ttk.Frame(config_frame)
        container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        canvas = tk.Canvas(container)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        self.scrollable_frame = ttk.Frame(canvas)
        self.config_canvas = canvas
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        # Enable mouse wheel scrolling on the config canvas
        def _on_mousewheel(event):
            delta = int(-1 * (event.delta / 120)) if sys.platform == "win32" else (-1 if event.num == 5 else 1)
            canvas.yview_scroll(delta, "units")
            return "break"
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        canvas.bind_all("<Button-4>", _on_mousewheel)  # Linux scroll up
        canvas.bind_all("<Button-5>", _on_mousewheel)  # Linux scroll down
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        btn_frame = ttk.Frame(config_frame)
        btn_frame.pack(fill=tk.X, pady=(5, 0))
        ttk.Button(btn_frame, text="Reload Config", command=self.load_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Save Config", command=lambda: self.save_config(show_message=True)).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Import Config", command=self.import_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Export Config", command=self.export_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Save Profile", command=self.save_profile).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Load Profile", command=self.load_profile).pack(side=tk.LEFT, padx=5)
        # Credential status badges
        self.creds_frame = ttk.Frame(config_frame)
        self.creds_frame.pack(fill=tk.X, pady=(6, 0))
        self.tiktok_status = ttk.Label(self.creds_frame, text="TikTok: Unknown", foreground="#666")
        self.eleven_status = ttk.Label(self.creds_frame, text="ElevenLabs: Unknown", foreground="#666")
        self.tiktok_status.pack(side=tk.LEFT, padx=5)
        self.eleven_status.pack(side=tk.LEFT, padx=12)

    def setup_video_generator_tab(self):  # Renamed from setup_execution_tab
        exec_frame = ttk.Frame(self.notebook)
        self.notebook.add(exec_frame, text="Video Generator") # Renamed tab
        control_frame = ttk.LabelFrame(exec_frame, text="Execution Control", padding=10)
        control_frame.pack(fill=tk.X, padx=5, pady=5)
        # --- Execution Options REMOVED ---
        # The Post ID and Times to run inputs are removed from here.
        # They are configured via the main config.toml file.
        # -------------------------------
        # --- Progress Label ---
        # This label now reflects the times_to_run value from the GUI's config (self.config)
        self.progress_info_var = tk.StringVar(value="Progress: 0 / 1 videos completed")
        self.progress_info_label = ttk.Label(control_frame, textvariable=self.progress_info_var, font=("Arial", 9))
        self.progress_info_label.pack(fill=tk.X, pady=(0, 10)) # Pack directly inside control_frame
        # --------------------
        # --- NEW: Estimated Time Label (Moved here) ---
        self.estimate_label = ttk.Label(control_frame, text="Estimated Time: N/A", font=("Arial", 9))
        self.estimate_label.pack(fill=tk.X, pady=(0, 5))
        # ---------------------------------------------
        # --- NEW: Time Elapsed Label ---
        self.elapsed_label = ttk.Label(control_frame, text="Time Elapsed: 00:00:00", font=("Arial", 9))
        self.elapsed_label.pack(fill=tk.X, pady=(0, 5))
        # -------------------------------
        # --- NEW: Current Status Label ---
        self.status_label = ttk.Label(control_frame, text="Status: Ready", font=("Arial", 9))
        self.status_label.pack(fill=tk.X, pady=(0, 10))
        # ---------------------------------
        # --- Control Buttons ---
        btn_frame = ttk.Frame(control_frame)
        btn_frame.pack(fill=tk.X)
        self.start_btn = ttk.Button(btn_frame, text="Start Video Generation",
                                   command=self.start_execution) # Removed style for simplicity
        self.start_btn.pack(side=tk.LEFT, padx=(0, 5))
        self.stop_btn = ttk.Button(btn_frame, text="Stop", command=self.stop_execution, state="disabled")
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        self.open_results_btn = ttk.Button(btn_frame, text="Open Results Folder", command=self.open_results_folder)
        self.open_results_btn.pack(side=tk.RIGHT)
        # ----------------------
        # --- Test TTS Controls ---
        tts_test_frame = ttk.LabelFrame(exec_frame, text="Voice & TTS", padding=10)
        tts_test_frame.pack(fill=tk.X, padx=5, pady=(0,5))
        ttk.Label(tts_test_frame, text="Provider:").pack(side=tk.LEFT, padx=(0,5))
        self.test_tts_provider = ttk.Combobox(tts_test_frame, values=["googletranslate","tiktok","elevenlabs","awspolly","streamlabspolly","pyttsx"], width=18)
        self.test_tts_provider.pack(side=tk.LEFT, padx=(0,8))
        self.test_tts_provider.set("googletranslate")
        ttk.Label(tts_test_frame, text="Text:").pack(side=tk.LEFT, padx=(0,5))
        self.test_tts_var = tk.StringVar(value="This is a test of the selected voice.")
        ttk.Entry(tts_test_frame, textvariable=self.test_tts_var, width=50).pack(side=tk.LEFT, padx=(0,8))
        ttk.Button(tts_test_frame, text="Play Sample", command=self.test_tts).pack(side=tk.LEFT)
        # --- Progress Section ---
        progress_frame = ttk.LabelFrame(exec_frame, text="Progress", padding=10)
        progress_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        # --- NEW: Determinate Progress Bar (full width, thicker) ---
        self.progress_style = ttk.Style()
        self.progress_style.layout('Thick.Horizontal.TProgressbar',
                                   self.progress_style.layout('Horizontal.TProgressbar'))
        self.progress_style.configure('Thick.Horizontal.TProgressbar', thickness=18)
        self.progress = ttk.Progressbar(progress_frame, mode="determinate", style='Thick.Horizontal.TProgressbar')
        self.progress.pack(fill=tk.X, padx=4, pady=6)
        # --- END NEW ---
        self.status_var = tk.StringVar(value="Ready to start")
        status_label = ttk.Label(progress_frame, textvariable=self.status_var, font=("Arial", 10, "bold"))
        status_label.pack(pady=(0, 10))
        self.output_text = scrolledtext.ScrolledText(progress_frame, height=18, wrap=tk.WORD)
        self.output_text.pack(fill=tk.BOTH, expand=True)
        self.output_text.tag_configure("error", foreground="red")
        self.output_text.tag_configure("success", foreground="green")
        self.output_text.tag_configure("info", foreground="blue")
        self.output_text.tag_configure("warning", foreground="orange")
        # Combine timeline into the same console (use a tag to style)
        self.output_text.tag_configure("timeline", foreground="#888888")
        self.steps_list = None
        # ---------------------------

    def setup_logs_tab(self):
        logs_frame = ttk.Frame(self.notebook)
        self.notebook.add(logs_frame, text="Logs")
        self.logs_notebook = ttk.Notebook(logs_frame)
        self.logs_notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.basic_logs_frame = ttk.Frame(self.logs_notebook)
        self.logs_notebook.add(self.basic_logs_frame, text="Basic Log")
        self.setup_basic_log_ui(self.basic_logs_frame)
        self.advanced_logs_frame = ttk.Frame(self.logs_notebook)
        self.logs_notebook.add(self.advanced_logs_frame, text="Advanced Log")
        self.setup_advanced_log_ui(self.advanced_logs_frame)
        log_controls = ttk.Frame(logs_frame)
        log_controls.pack(fill=tk.X, padx=5, pady=(5, 0))
        ttk.Button(log_controls, text="Clear Logs", command=self.clear_logs).pack(side=tk.LEFT, padx=5)
        ttk.Button(log_controls, text="Save Logs", command=self.save_logs).pack(side=tk.LEFT, padx=5)

    def setup_basic_log_ui(self, parent_frame):
        self.basic_log_text = scrolledtext.ScrolledText(parent_frame, height=30, wrap=tk.WORD)
        self.basic_log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.basic_log_text.tag_configure("error", foreground="red")
        self.basic_log_text.tag_configure("success", foreground="green")
        self.basic_log_text.tag_configure("warning", foreground="orange")
        self.basic_log_text.tag_configure("info", foreground="black")

    def setup_advanced_log_ui(self, parent_frame):
        self.advanced_log_text = scrolledtext.ScrolledText(parent_frame, height=30, wrap=tk.WORD)
        self.advanced_log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.advanced_log_text.tag_configure("error", foreground="red")
        self.advanced_log_text.tag_configure("success", foreground="green")
        self.advanced_log_text.tag_configure("info", foreground="blue")
        self.advanced_log_text.tag_configure("warning", foreground="orange")

    # --- New Method: Setup Completed Videos Tab ---
    def setup_completed_videos_tab(self):
        """Setup the Completed Videos tab with sub-tabs for Results, Uploaded, and Compilations."""
        self.completed_videos_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.completed_videos_frame, text="Completed Videos")

        self.completed_nb = ttk.Notebook(self.completed_videos_frame)
        self.completed_nb.pack(fill=tk.BOTH, expand=True)

        # Results Tab (existing)
        results_tab = ttk.Frame(self.completed_nb)
        self.completed_nb.add(results_tab, text="Results")
        controls_frame = ttk.Frame(results_tab)
        controls_frame.pack(fill=tk.X, padx=5, pady=5)
        self.refresh_videos_btn = ttk.Button(controls_frame, text="Refresh List", command=self.load_and_display_videos)
        self.refresh_videos_btn.pack(side=tk.LEFT, padx=5)
        self.open_selected_btn = ttk.Button(controls_frame, text="Open Selected Video", command=self.open_selected_video, state="disabled")
        self.open_selected_btn.pack(side=tk.LEFT, padx=5)
        tree_frame = ttk.Frame(results_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        # --- Update Columns Definition ---
        # Add "render_time" to the list of columns displayed
        columns = ("filename", "size", "date_created", "duration", "render_time") # <<-- KEY CHANGE
        self.videos_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=20, selectmode="browse")
        # --- End Update Columns ---
        # --- Update Headings Definitions with Sorting Commands ---
        # The command now passes the column name and requests sorting
        # We'll handle determining the sort direction inside on_header_click
        self.videos_tree.heading("filename", text="Filename", command=lambda: self.on_header_click("filename"))
        self.videos_tree.heading("size", text="Size", command=lambda: self.on_header_click("size"))
        self.videos_tree.heading("date_created", text="Date Created", command=lambda: self.on_header_click("date_created"))
        self.videos_tree.heading("duration", text="Video Duration", command=lambda: self.on_header_click("duration"))
        # --- NEW: Add Render Time Heading with Sorting ---
        self.videos_tree.heading("render_time", text="Render Time", command=lambda: self.on_header_click("render_time")) # <<-- KEY CHANGE
        # --- END NEW ---
        # --- End Headings Definitions ---
        # --- Update Column Widths ---
        self.videos_tree.column("filename", width=250, anchor='w') # Slightly narrower for new column
        self.videos_tree.column("size", width=80, anchor='center')
        self.videos_tree.column("date_created", width=120, anchor='center')
        self.videos_tree.column("duration", width=80, anchor='center') # Adjusted width
        # --- NEW: Add Render Time Column Width ---
        self.videos_tree.column("render_time", width=80, anchor='center') # <<-- KEY CHANGE
        # --- END NEW ---
        # --- End Column Widths ---
        # --- NEW: Bind selection event to enable/disable open button ---
        self.videos_tree.bind("<<TreeviewSelect>>", self.on_treeview_select)
        # --- END NEW ---
        # --- MODIFIED: Bind custom double-click handler ---
        # Bind to the Treeview itself, but the handler will distinguish header vs item clicks
        self.videos_tree.bind("<Double-1>", self.on_treeview_double_click)
        # --- END MODIFIED ---
        # Scrollbars
        v_scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.videos_tree.yview)
        self.videos_tree.configure(yscrollcommand=v_scrollbar.set)
        h_scrollbar = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.videos_tree.xview) # Horizontal scrollbar added
        self.videos_tree.configure(xscrollcommand=h_scrollbar.set)
        # Pack Treeview and Scrollbars
        self.videos_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X) # Pack horizontal scrollbar
        # Load data initially (Results)
        self.load_and_display_videos()

        # Uploaded Tab
        uploaded_tab = ttk.Frame(self.completed_nb)
        self.completed_nb.add(uploaded_tab, text="Uploaded")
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
        up_tree_frame = ttk.Frame(uploaded_tab)
        up_tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        up_columns = ("filename", "size", "date_created", "duration")
        self.uploaded_tree = ttk.Treeview(up_tree_frame, columns=up_columns, show="headings", height=18, selectmode="browse")
        for col, title in zip(up_columns, ["Filename", "Size", "Date Created", "Duration"]):
            self.uploaded_tree.heading(col, text=title)
        self.uploaded_tree.column("filename", width=300, anchor='w')
        self.uploaded_tree.column("size", width=80, anchor='center')
        self.uploaded_tree.column("date_created", width=140, anchor='center')
        self.uploaded_tree.column("duration", width=80, anchor='center')
        up_vsb = ttk.Scrollbar(up_tree_frame, orient="vertical", command=self.uploaded_tree.yview)
        self.uploaded_tree.configure(yscrollcommand=up_vsb.set)
        self.uploaded_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        up_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.load_and_display_uploaded()

        # Compilations Tab
        compilations_tab = ttk.Frame(self.completed_nb)
        self.completed_nb.add(compilations_tab, text="Compilations")
        comp_controls = ttk.Frame(compilations_tab)
        comp_controls.pack(fill=tk.X, padx=5, pady=5)
        self.compilations_dir_var = tk.StringVar(value=self.config.get("compilations", {}).get("output_dir", "compilations"))
        ttk.Label(comp_controls, text="Folder:").pack(side=tk.LEFT)
        ttk.Entry(comp_controls, textvariable=self.compilations_dir_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Button(comp_controls, text="Browse", command=self._browse_compilations_dir).pack(side=tk.LEFT, padx=5)
        ttk.Button(comp_controls, text="Refresh", command=self.load_and_display_compilations).pack(side=tk.LEFT)
        comp_tree_frame = ttk.Frame(compilations_tab)
        comp_tree_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        comp_columns = ("filename", "size", "date_created", "duration")
        self.compilations_tree = ttk.Treeview(comp_tree_frame, columns=comp_columns, show="headings", height=18, selectmode="browse")
        for col, title in zip(comp_columns, ["Filename", "Size", "Date Created", "Duration"]):
            self.compilations_tree.heading(col, text=title)
        self.compilations_tree.column("filename", width=300, anchor='w')
        self.compilations_tree.column("size", width=80, anchor='center')
        self.compilations_tree.column("date_created", width=140, anchor='center')
        self.compilations_tree.column("duration", width=80, anchor='center')
        comp_vsb = ttk.Scrollbar(comp_tree_frame, orient="vertical", command=self.compilations_tree.yview)
        self.compilations_tree.configure(yscrollcommand=comp_vsb.set)
        self.compilations_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        comp_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.load_and_display_compilations()

    def setup_compilation_generator_tab(self):  # New tab for future features
        compilation_generator_frame = ttk.Frame(self.notebook)
        self.notebook.add(compilation_generator_frame, text="Compilation Generator")

        container = ttk.Frame(compilation_generator_frame)
        container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Top controls: source dir, refresh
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

        # Middle: Available (left) and Selected (right)
        lists_frame = ttk.Frame(container)
        lists_frame.pack(fill=tk.BOTH, expand=True)

        left_frame = ttk.Labelframe(lists_frame, text="Available videos (chronological)")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        right_frame = ttk.Labelframe(lists_frame, text="Selected videos (drag to reorder)")
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0))

        self.available_list = tk.Listbox(left_frame, selectmode=tk.EXTENDED)
        self.available_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left_scroll = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.available_list.yview)
        self.available_list.configure(yscrollcommand=left_scroll.set)
        left_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        # Double-click to add to selected
        self.available_list.bind('<Double-Button-1>', lambda e: self._add_selected_from_available())

        self.selected_list = tk.Listbox(right_frame, selectmode=tk.EXTENDED)
        self.selected_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_scroll = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.selected_list.yview)
        self.selected_list.configure(yscrollcommand=right_scroll.set)
        right_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Drag-and-drop reorder within selected_list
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

        # Bottom controls: settings
        settings = ttk.Labelframe(container, text="Settings")
        settings.pack(fill=tk.X, pady=(8, 0))
        self.pause_var = tk.DoubleVar(value=0.2)
        self.max_clips_var = tk.IntVar(value=0)
        self.respect_chrono_var = tk.BooleanVar(value=True)
        self.intro_path_var = tk.StringVar(value="")
        self.target_fps_var = tk.IntVar(value=30)

        # Load from config if available
        comp_cfg = self.config.get("compilations", {}) if hasattr(self, "config") else {}
        self.pause_var.set(comp_cfg.get("pause_seconds", 0.2))
        self.max_clips_var.set(comp_cfg.get("max_clips", 0))
        self.respect_chrono_var.set(comp_cfg.get("respect_chronological", True))
        self.intro_path_var.set(comp_cfg.get("intro_custom_path", ""))
        self.target_fps_var.set(comp_cfg.get("target_fps", 30))

        # Initialize encoder preset system
        self.encoder_presets = {
            "Very Fast": {"preset": "p5", "cq": 28, "lookahead": 12, "b_frames": 1, "gop": 150},
            "Fast": {"preset": "p4", "cq": 25, "lookahead": 16, "b_frames": 2, "gop": 120},
            "Balanced": {"preset": "p3", "cq": 20, "lookahead": 20, "b_frames": 2, "gop": 90},
            "High Quality": {"preset": "p2", "cq": 18, "lookahead": 24, "b_frames": 3, "gop": 60},
            "Ultra Quality": {"preset": "p1", "cq": 16, "lookahead": 32, "b_frames": 4, "gop": 48},
            "Custom": {"preset": "p3", "cq": 20, "lookahead": 20, "b_frames": 2, "gop": 90}
        }
        self.encoder_preset_var = tk.StringVar()
        # Load current preset or determine from existing settings
        current_preset = comp_cfg.get("encoder_preset", "Balanced")
        self.encoder_preset_var.set(current_preset)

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

        # Encoder Quality Preset Dropdown
        row += 1
        ttk.Label(settings, text="Encoder Quality:").grid(row=row, column=0, sticky="e", padx=6, pady=4)
        preset_cb = ttk.Combobox(settings, textvariable=self.encoder_preset_var, values=list(self.encoder_presets.keys()), width=20, state="readonly")
        preset_cb.grid(row=row, column=1, sticky="w", padx=6, pady=4)
        preset_cb.bind("<<ComboboxSelected>>", self._on_preset_change)
        # Add tooltip
        self._create_tooltip(preset_cb, "Quality presets: Fast (quick, lower quality), Balanced (good quality/speed), High Quality (best quality, slower), Ultra Quality (maximum quality)")

        # Pre-generation options
        pre_gen_frame = ttk.LabelFrame(container, text="Video Generation")
        pre_gen_frame.pack(fill=tk.X, pady=(8, 0))

        self.comp_generate_videos_var = tk.BooleanVar()
        self.comp_generate_videos_cb = ttk.Checkbutton(
            pre_gen_frame,
            text="Generate Videos Before Compilation",
            variable=self.comp_generate_videos_var,
            command=self._sync_compilation_config_changes
        )
        self.comp_generate_videos_cb.grid(row=0, column=0, sticky="w", padx=6, pady=4)

        # Show current video_generation_count value as read-only label (will be updated dynamically)
        self.video_count_label_var = tk.StringVar()
        self.video_count_label = ttk.Label(pre_gen_frame, textvariable=self.video_count_label_var)
        self.video_count_label.grid(row=0, column=1, sticky="w", padx=12, pady=4)
        # Update the label text initially
        self.update_video_count_label()
        # Add tooltip explanations
        self._create_tooltip(self.comp_generate_videos_cb, "When enabled, videos will be generated using the current Video Generator settings before creating compilation")


        # Action buttons
        actions = ttk.Frame(container)
        actions.pack(fill=tk.X, pady=10)
        ttk.Button(actions, text="Save Selection", command=self._save_compilations_selection).pack(side=tk.LEFT)
        ttk.Button(actions, text="Generate Compilation", command=self._generate_compilation).pack(side=tk.LEFT, padx=8)

        # Progress / Logs
        prog_frame = ttk.Labelframe(container, text="Compilation Progress")
        prog_frame.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.comp_progress = ttk.Progressbar(prog_frame, mode='determinate')
        self.comp_progress.pack(fill=tk.X, padx=8, pady=6)
        self.comp_eta_label = ttk.Label(prog_frame, text="ETA: --:--:-- | Clips: 0/0")
        self.comp_eta_label.pack(anchor='w', padx=8)
        self.comp_log = tk.Text(prog_frame, height=10)
        self.comp_log.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        

        # Initially load lists
        self._reload_comp_available()
        self._load_existing_selection()
        self._load_compilation_generation_options()


    def update_video_count_label(self):
        """Update the video count label with the current value from compilations config."""
        current_video_count = self.config.get("compilations", {}).get("video_generation_count", self.config.get("settings", {}).get("times_to_run", 5))
        self.video_count_label_var.set(f"Will generate {current_video_count} videos (uses Compilation setting)")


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

    def _sync_compilation_config_changes(self, event=None):
        """Syncs changes from compilation tab to config and saves."""
        if "compilations" not in self.config:
            self.config["compilations"] = {}

        self.config["compilations"]["generate_videos_before_compilation"] = self.comp_generate_videos_var.get()
        try:
            self.config["compilations"]["video_generation_count"] = self.comp_video_count_var.get()
        except tk.TclError:
            # Handle case where entry is temporarily empty or invalid
            self.config["compilations"]["video_generation_count"] = 0

        self.save_config(show_message=False)
        # We will need to refresh the config tab as well
        self.refresh_fields()
        # Update the video count label to reflect the change
        self.update_video_count_label()

    def _load_compilation_generation_options(self):
        """Loads the pre-generation option values from config."""
        comp_cfg = self.config.get("compilations", {})
        self.comp_generate_videos_var.set(comp_cfg.get("generate_videos_before_compilation", False))
        self.comp_video_count_var.set(comp_cfg.get("video_generation_count", 5))

    def _create_tooltip(self, widget, text):
        """Create a tooltip for a widget."""
        # Simple tooltip implementation for tkinter widgets
        def enter(event):
            x, y, _, _ = widget.bbox("insert")
            x += widget.winfo_rootx() + 25
            y += widget.winfo_rooty() + 25
            self.tooltip = tk.Toplevel(widget)
            self.tooltip.wm_overrideredirect(True)
            self.tooltip.wm_geometry(f"+{x}+{y}")
            label = tk.Label(self.tooltip, text=text, justify='left',
                           background="#ffffe0", relief='solid', borderwidth=1,
                           font=("tahoma", "8", "normal"))
            label.pack(ipadx=1)

        def leave(event):
            if hasattr(self, 'tooltip'):
                self.tooltip.destroy()
                delattr(self, 'tooltip')

        widget.bind('<Enter>', enter)
        widget.bind('<Leave>', leave)

    def _browse_comp_source(self):
        path = filedialog.askdirectory(initialdir=self.comp_source_var.get() or str(BASE_DIR))
        if path:
            self.comp_source_var.set(path)
            self._reload_comp_available()

    def _reload_comp_available(self):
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
        listbox.select_set(0, tk.END)

    def _add_selected_from_available(self):
        # Move selected items from available to selected (avoid duplicates)
        items = [self.available_list.get(i) for i in self.available_list.curselection()]
        existing = {self.selected_list.get(i) for i in range(self.selected_list.size())}
        for it in items:
            if it not in existing:
                self.selected_list.insert(tk.END, it)

    def _remove_from_selected(self):
        indices = list(self.selected_list.curselection())
        indices.sort(reverse=True)
        for i in indices:
            self.selected_list.delete(i)

    def _on_selected_mouse_down(self, event):
        self._dnd_start_index = self.selected_list.nearest(event.y)

    def _on_selected_mouse_drag(self, event):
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

    def _browse_intro(self):
        path = filedialog.askopenfilename(initialdir=str(BASE_DIR / "assets" / "intro"), filetypes=[("Video", "*.mp4 *.mov *.mkv"), ("All", "*.*")])
        if path:
            self.intro_path_var.set(path)

    def _load_existing_selection(self):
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
        try:
            # Run generator and stream logs
            import subprocess, threading, queue, time
            self.comp_log.delete(1.0, tk.END)
            self.comp_progress['value'] = 0
            self.comp_eta_label.config(text="ETA: --:--:-- | Clips: 0/0")

            proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1, universal_newlines=True)

            total = 0
            processed = 0
            start_time = time.time()

            def reader():
                nonlocal total, processed
                for line in iter(proc.stdout.readline, ''):
                    if not line:
                        break
                    self.comp_log.insert(tk.END, line)
                    self.comp_log.see(tk.END)
                    # Mirror to Logs tab (advanced log)
                    try:
                        self.add_log_to_advanced(line.rstrip("\n"), tag="info")
                    except Exception:
                        pass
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
                            except:
                                pass
                        if 'selected' in fields and total == 0:
                            # Preflight selected count fallback
                            try:
                                total = int(fields['selected'])
                            except:
                                pass
                        if phase == 'added':
                            try:
                                processed = int(fields.get('processed', processed))
                            except:
                                pass
                        if total > 0:
                            self.comp_progress['maximum'] = total
                            self.comp_progress['value'] = min(processed, total)
                            elapsed = time.time() - start_time
                            rate = processed / elapsed if elapsed > 0 else 0
                            remaining = (total - processed) / rate if rate > 0 else 0
                            # format ETA
                            mins, secs = divmod(int(remaining), 60)
                            hours, mins = divmod(mins, 60)
                            eta_str = f"{hours:02d}:{mins:02d}:{secs:02d}"
                            self.comp_eta_label.config(text=f"ETA: {eta_str} | Clips: {processed}/{total}")

            t = threading.Thread(target=reader, daemon=True)
            t.start()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start compilation: {e}")

    def setup_status_bar(self):
        self.status_bar = ttk.Label(self.root, text="Ready", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def setup_documentation_tab(self):
        doc = ttk.Frame(self.notebook)
        self.notebook.add(doc, text="Documentation")
        # Scrollable text
        text_frame = ttk.Frame(doc)
        text_frame.pack(fill=tk.BOTH, expand=True)
        scroll_y = ttk.Scrollbar(text_frame, orient=tk.VERTICAL)
        self.docs_text = tk.Text(text_frame, wrap=tk.WORD, yscrollcommand=scroll_y.set)
        scroll_y.config(command=self.docs_text.yview)
        self.docs_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self._populate_docs_text()

    def _populate_docs_text(self):
        lines = []
        lines.append("Reddit Video Maker – Documentation\n")
        lines.append("\n")
        lines.append("Overview\n")
        lines.append("- Generate vertical videos from Reddit posts with TTS, background, and overlays.\n")
        lines.append("- Compile multiple outputs into one video with optional intro and pauses.\n\n")

        lines.append("Quick Tutorial\n")
        lines.append("1) Configure settings in the Config tab (or edit config.toml).\n")
        lines.append("2) Generate individual videos in the Video Generator tab.\n")
        lines.append("3) Open Compilation Generator: select clips, set pause/FPS/intro, Generate.\n\n")

        lines.append("Compilation Features\n")
        lines.append("- Manual selection with drag-and-drop ordering.\n")
        lines.append("- Chronological ordering toggle.\n")
        lines.append("- Configurable pause between clips.\n")
        lines.append("- Optional intro video from assets/intro or custom path.\n")
        lines.append("- NVENC-accelerated fast pipeline for NVIDIA GPUs.\n\n")

        lines.append("Config Reference (config.toml)\n")
        lines.append("[settings.gpu]\n")
        lines.append("- encoder: 'nvidia' | 'amd' | 'intel' | 'cpu' – selects hardware encoder.\n\n")

        lines.append("[compilations]\n")
        lines.append("- source_dir: Where generated videos are located (e.g., 'results').\n")
        lines.append("- output_dir: Where compiled videos are saved ('compilations').\n")
        lines.append("- temp_dir: Temp workspace.\n")
        lines.append("- video_extensions: Allowed file types.\n")
        lines.append("- selection_mode: 'manual' or 'all'.\n")
        lines.append("- selected_files: List of selected files (relative or absolute).\n")
        lines.append("- respect_chronological: If true, sort by file time.\n")
        lines.append("- max_clips: 0 = unlimited; otherwise cap.\n")
        lines.append("- intro_default_path: Fallback intro ('assets/intro/default_intro.mp4').\n")
        lines.append("- intro_custom_path: Override intro path.\n")
        lines.append("- pause_seconds: Black/silent gap length between clips.\n")
        lines.append("- target_width/target_height: Output resolution (1080x1920).\n")
        lines.append("- target_fps: Output frame rate.\n")
        lines.append("- letterbox: Keep aspect via pad (true).\n")
        lines.append("- use_crf/crf/bitrate/audio_bitrate/preset: Encoding quality options.\n")
        lines.append("- encoder: Optional per-compilation override of GPU encoder.\n")
        lines.append("- fast_ffmpeg: Use a single-pass ffmpeg pipeline for speed (true).\n")
        lines.append("- decode_hw: 'cuda' | 'auto' | 'none' – use GPU decoding when available.\n")
        lines.append("- nvenc_preset: NVENC preset p1..p7 (lower is faster).\n")
        lines.append("- nvenc_cq: Constant quality value (lower is higher quality).\n")
        lines.append("- nvenc_rc_lookahead: Lookahead frames (0..32).\n")
        lines.append("- nvenc_b_frames: B-frames (0..4).\n")
        lines.append("- gop: Keyframe interval (e.g., 60).\n\n")

        lines.append("Editing Config\n")
        lines.append("- Use the Config tab to edit values with validation.\n")
        lines.append("- Or open 'config.toml' directly in an editor.\n")
        lines.append("- After changes, click 'Reload Config' in the Config tab or restart the app.\n\n")

        lines.append("Tips\n")
        lines.append("- For fastest compiles on NVIDIA: encoder='nvidia', fast_ffmpeg=true, decode_hw='cuda', nvenc_preset='p1', nvenc_cq≈20-23.\n")
        lines.append("- Keep results on an SSD and minimize scanning large folders.\n")
        lines.append("- Use the Compilation Progress panel to monitor ETA and logs.\n")

        self.docs_text.delete(1.0, tk.END)
        self.docs_text.insert(tk.END, "".join(lines))

    def setup_uploads_tab(self):
        uploads = ttk.Frame(self.notebook)
        self.notebook.add(uploads, text="Uploads")

        # Top controls: Pick source folder and files
        top = ttk.Frame(uploads)
        top.pack(fill=tk.X, padx=8, pady=8)
        self.upload_source_var = tk.StringVar(value=str((BASE_DIR / "results").resolve()))
        ttk.Label(top, text="Source:").pack(side=tk.LEFT)
        ttk.Entry(top, textvariable=self.upload_source_var, width=50).pack(side=tk.LEFT, padx=5)
        ttk.Button(top, text="Browse", command=self._browse_upload_source).pack(side=tk.LEFT)
        ttk.Button(top, text="Scan", command=self._scan_upload_source).pack(side=tk.LEFT, padx=6)

        # File list and queue
        mid = ttk.Frame(uploads)
        mid.pack(fill=tk.BOTH, expand=True, padx=8)
        left = ttk.Labelframe(mid, text="Available")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0,6), pady=(0,8))
        right = ttk.Labelframe(mid, text="Queue")
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6,0), pady=(0,8))

        self.upload_available = tk.Listbox(left, selectmode=tk.EXTENDED)
        self.upload_available.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.upload_available.yview).pack(side=tk.RIGHT, fill=tk.Y)

        self.upload_queue = ttk.Treeview(right, columns=("file", "status"), show="headings", height=12)
        self.upload_queue.heading("file", text="File")
        self.upload_queue.heading("status", text="Status")
        self.upload_queue.column("file", width=360, anchor='w')
        self.upload_queue.column("status", width=120, anchor='center')
        self.upload_queue.pack(fill=tk.BOTH, expand=True)

        # Controls under list
        actions = ttk.Frame(uploads)
        actions.pack(fill=tk.X, padx=8, pady=(0,8))
        ttk.Button(actions, text="→ Add to Queue", command=self._add_to_upload_queue).pack(side=tk.LEFT)
        ttk.Button(actions, text="Remove from Queue", command=self._remove_from_upload_queue).pack(side=tk.LEFT, padx=6)

        # Caption / hashtags / schedule
        form = ttk.Labelframe(uploads, text="Details")
        form.pack(fill=tk.X, padx=8, pady=(0,8))
        self.caption_var = tk.StringVar()
        ttk.Label(form, text="Caption").grid(row=0, column=0, sticky="e", padx=5, pady=4)
        ttk.Entry(form, textvariable=self.caption_var, width=70).grid(row=0, column=1, columnspan=4, sticky="we", padx=5, pady=4)
        # Caption template
        self.caption_template_var = tk.StringVar(value="{title} {hashtags}")
        ttk.Label(form, text="Caption Template").grid(row=1, column=0, sticky="e", padx=5, pady=4)
        ttk.Entry(form, textvariable=self.caption_template_var, width=70).grid(row=1, column=1, columnspan=3, sticky="we", padx=5, pady=4)
        ttk.Button(form, text="Use template", command=self._generate_caption_from_template).grid(row=1, column=4, sticky="w", padx=5)
        self.hashtags_var = tk.StringVar()
        ttk.Label(form, text="Hashtags").grid(row=2, column=0, sticky="e", padx=5, pady=4)
        ttk.Entry(form, textvariable=self.hashtags_var, width=70).grid(row=2, column=1, columnspan=3, sticky="we", padx=5, pady=4)
        ttk.Button(form, text="Auto-generate", command=self._auto_generate_hashtags).grid(row=2, column=4, sticky="w", padx=5)

        self.schedule_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(form, text="Schedule", variable=self.schedule_var).grid(row=3, column=0, sticky="w", padx=5)
        self.schedule_date = ttk.Entry(form, width=12)
        self.schedule_time = ttk.Entry(form, width=8)
        ttk.Label(form, text="Date (YYYY-MM-DD)").grid(row=3, column=1, sticky="e", padx=5)
        self.schedule_date.grid(row=3, column=2, sticky="w")
        ttk.Label(form, text="Time (HH:MM)").grid(row=3, column=3, sticky="e", padx=5)
        self.schedule_time.grid(row=3, column=4, sticky="w")

        run = ttk.Frame(uploads)
        run.pack(fill=tk.X, padx=8, pady=(0,8))
        ttk.Button(run, text="Login to TikTok", command=self._login_tiktok).pack(side=tk.LEFT)
        ttk.Button(run, text="Start Upload", command=self._start_uploads).pack(side=tk.LEFT, padx=6)
        ttk.Button(run, text="Stop", command=self._stop_uploads).pack(side=tk.LEFT)

    def _browse_upload_source(self):
        path = filedialog.askdirectory(initialdir=self.upload_source_var.get() or str(BASE_DIR))
        if path:
            self.upload_source_var.set(path)
            self._scan_upload_source()

    def _scan_upload_source(self):
        folder = Path(self.upload_source_var.get()).resolve()
        self.upload_available.delete(0, tk.END)
        if folder.exists():
            for p in folder.rglob("*.mp4"):
                self.upload_available.insert(tk.END, str(p))

    def _add_to_upload_queue(self):
        for idx in self.upload_available.curselection():
            fp = self.upload_available.get(idx)
            self.upload_queue.insert("", tk.END, values=(fp, "Queued"))

    def _remove_from_upload_queue(self):
        for item in self.upload_queue.selection():
            self.upload_queue.delete(item)

    def _auto_generate_hashtags(self):
        defaults = self.config.get("uploads", {}).get("tiktok", {}).get("default_hashtags", ["reddit", "redditstories", "fyp"]) if hasattr(self, "config") else ["reddit", "redditstories", "fyp"]
        # Basic topic extraction from filename
        try:
            indices = self.upload_available.curselection()
            if not isinstance(indices, tuple):
                indices = tuple(indices)

            topic_tags = []
            for idx in indices:
                try:
                    fp = self.upload_available.get(idx)
                    name = Path(fp).stem
                    words = [w.lower() for w in re.split(r"[^a-zA-Z0-9]+", name) if len(w) > 2]
                    # pick top nouns-ish words by simple heuristic
                    for w in words[:4]:
                        topic_tags.append(w)
                    # compilation hint
                    if name.lower().startswith("compiled_") or "compilation" in name.lower():
                        topic_tags.append("compilation")
                except:
                    continue
        except:
            topic_tags = []

        tags = list(dict.fromkeys(defaults + topic_tags))[: self.config.get("uploads", {}).get("tiktok", {}).get("max_hashtags", 8)]
        self.hashtags_var.set(" ".join(["#"+t for t in tags]))

    def _extract_metadata_for_path(self, file_path):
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
        sel = self.upload_queue.selection()
        if not sel:
            return
        fp = self.upload_queue.item(sel[0], 'values')[0]
        title, subreddit, is_compilation = self._extract_metadata_for_path(fp)
        hashtags = (self.hashtags_var.get() or "").strip()
        if not hashtags:
            self._auto_generate_hashtags()
            hashtags = self.hashtags_var.get()
        template = self.caption_template_var.get() or "{title} {hashtags}"
        caption = template.replace("{title}", title).replace("{subreddit}", subreddit).replace("{hashtags}", hashtags).replace("{is_compilation}", str(is_compilation))
        self.caption_var.set(caption[:2200])

    # --- NEW: Diagnostics Tab Setup ---
    def setup_diagnostics_tab(self):
        """Setup the diagnostics tab for bot health checks and troubleshooting."""
        diagnostics_frame = ttk.Frame(self.notebook)
        self.notebook.add(diagnostics_frame, text="Diagnostics")

        # Diagnostic controls
        controls_frame = ttk.Frame(diagnostics_frame)
        controls_frame.pack(fill=tk.X, padx=5, pady=5)

        # Run diagnostics button
        ttk.Button(controls_frame, text="Run Diagnostics", command=self.run_diagnostics_gui).pack(side=tk.LEFT, padx=5)

        # Validate videos button
        ttk.Button(controls_frame, text="Validate Background Videos", command=self.validate_background_videos).pack(side=tk.LEFT, padx=5)

        # Clear results button
        ttk.Button(controls_frame, text="Clear Results", command=self.clear_diagnostics_results).pack(side=tk.LEFT, padx=5)

        # Results area
        results_frame = ttk.LabelFrame(diagnostics_frame, text="Diagnostic Results")
        results_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Create text widget for results
        self.diagnostics_text = tk.Text(results_frame, wrap=tk.WORD, height=20)
        diagnostics_scrollbar = ttk.Scrollbar(results_frame, orient=tk.VERTICAL, command=self.diagnostics_text.yview)
        self.diagnostics_text.configure(yscrollcommand=diagnostics_scrollbar.set)

        self.diagnostics_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        diagnostics_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Progress bar for long-running diagnostics
        self.diagnostics_progress = ttk.Progressbar(diagnostics_frame, mode='indeterminate')
        self.diagnostics_progress.pack(fill=tk.X, padx=5, pady=(0, 5))

        # Status label
        self.diagnostics_status = ttk.Label(diagnostics_frame, text="Ready to run diagnostics")
        self.diagnostics_status.pack(anchor='w', padx=5, pady=(0, 5))

    def run_diagnostics_gui(self):
        """Run diagnostics and display results in GUI."""
        # Schedule initial GUI updates
        self.root.after(0, lambda: self.diagnostics_text.delete(1.0, tk.END))
        self.root.after(0, lambda: self.diagnostics_text.insert(tk.END, "Starting diagnostics...\n", "info"))
        self.root.after(0, lambda: self.diagnostics_status.config(text="Running diagnostics..."))
        self.root.after(0, lambda: self.diagnostics_progress.start())

        def run_in_thread():
            try:
                self.root.after(0, lambda: self._append_to_diagnostics("🔧 Initializing diagnostic tools...", "info"))

                # Import diagnostic utilities
                diagnostic_file = os.path.join(BASE_DIR, "utils", "diagnostic.py")
                if not os.path.exists(diagnostic_file):
                    raise ImportError(f"Diagnostic module not found at: {diagnostic_file}")

                # Execute diagnostic script as subprocess
                cmd = [sys.executable, diagnostic_file]

                # Run the diagnostic process
                self.root.after(0, lambda: self._append_to_diagnostics("⚙️ Running system diagnostics...", "info"))
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    cwd=str(BASE_DIR)
                )

                # Read output line by line
                for line in iter(process.stdout.readline, ''):
                    if line.strip():
                        # Determine message type based on content
                        line_lower = line.lower()
                        if "error" in line_lower or "✗" in line:
                            self.root.after(0, lambda text=f"❌ {line.strip()}": self._append_to_diagnostics(text, "error"))
                        elif "warning" in line_lower or "⚠️" in line:
                            self.root.after(0, lambda text=f"⚠️ {line.strip()}": self._append_to_diagnostics(text, "warning"))
                        elif "success" in line_lower or "✓" in line or "ok" in line_lower:
                            self.root.after(0, lambda text=f"✅ {line.strip()}": self._append_to_diagnostics(text, "success"))
                        else:
                            self.root.after(0, lambda text=f"ℹ️ {line.strip()}": self._append_to_diagnostics(text, "info"))

                process.wait()
                return_code = process.returncode

                if return_code == 0:
                    self.root.after(0, lambda: self._append_to_diagnostics("✅ Diagnostics completed successfully!", "success"))
                    self.root.after(0, lambda: self.diagnostics_status.config(text="Diagnostics completed"))
                else:
                    self.root.after(0, lambda: self._append_to_diagnostics(f"⚠️ Diagnostics finished with code: {return_code}", "warning"))
                    self.root.after(0, lambda: self.diagnostics_status.config(text="Diagnostics completed with warnings"))

            except FileNotFoundError as e:
                error_msg = f"❌ FFmpeg not found. Please install FFmpeg to run diagnostics."
                self.root.after(0, lambda msg=error_msg: self._append_to_diagnostics(msg, "error"))
                self.root.after(0, lambda: self.diagnostics_status.config(text="FFmpeg not found"))
            except Exception as e:
                error_msg = f"❌ Diagnostic error: {str(e)}"
                self.root.after(0, lambda msg=error_msg: self._append_to_diagnostics(msg, "error"))
                self.root.after(0, lambda: self.diagnostics_status.config(text="Diagnostics failed"))
                self.add_log(error_msg, level="error")

            finally:
                self.root.after(0, lambda: self.diagnostics_progress.stop())

        import threading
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
                sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'utils'))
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

    def _append_to_diagnostics(self, text, tag=""):
        """Thread-safe method to append text to diagnostics widget."""
        self.diagnostics_text.insert(tk.END, text + "\n", tag)
        self.diagnostics_text.see(tk.END)

        # Configure tags for styling
        self.diagnostics_text.tag_configure("error", foreground="red")
        self.diagnostics_text.tag_configure("success", foreground="green")
        self.diagnostics_text.tag_configure("warning", foreground="orange")
        self.diagnostics_text.tag_configure("info", foreground="blue")

    # --- END NEW ---

    def _login_tiktok(self):
        # Launch Playwright persistent context for user to login once
        try:
            from playwright.sync_api import sync_playwright
        except Exception as e:
            messagebox.showerror("Playwright Missing", f"Install Playwright: pip install playwright\nThen run: python -m playwright install\n\n{e}")
            return

        # Check for recent login attempts to avoid rate limiting
        prof = Path(self.config.get("uploads", {}).get("tiktok", {}).get("profile_dir", str(BASE_DIR / "profiles" / "tiktok"))).resolve()
        prof.mkdir(parents=True, exist_ok=True)

        # Clear browser data to fix "Maximum attempts reached" error
        try:
            import shutil
            # Clear cookies and local storage to reset login attempts
            if prof.exists():
                for item in prof.rglob("*"):
                    if item.is_file() and ("cookie" in item.name.lower() or "storage" in item.name.lower() or "session" in item.name.lower()):
                        try:
                            item.unlink()
                        except:
                            pass
        except:
            pass

        # Give user instructions about TikTok rate limiting
        instructions = """TikTok Login Instructions:

1. A browser window will open to TikTok
2. Log in with your TikTok account
3. If you see "Maximum attempts reached":
   • Wait 30-60 minutes before trying again
   • Clear browser cache manually if needed
   • Try a different browser or device
   • Use a new/incognito window
4. Once logged in, close the browser window
5. The profile will be saved for future use

Click OK when ready to proceed."""

        if not messagebox.askokcancel("TikTok Login", instructions):
            return

        def run_login():
            try:
                with sync_playwright() as p:
                    # Add arguments to help avoid detection and rate limiting
                    browser = p.chromium.launch_persistent_context(
                        user_data_dir=str(prof),
                        headless=False,
                        args=[
                            '--disable-blink-features=AutomationControlled',
                            '--disable-web-security',
                            '--disable-features=VizDisplayCompositor',
                            '--disable-background-timer-throttling',
                            '--disable-backgrounding-occluded-windows',
                            '--disable-renderer-backgrounding',
                            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
                        ]
                    )
                    page = browser.new_page()

                    # Clear any existing local storage and cookies
                    page.add_init_script("""
                        localStorage.clear();
                        sessionStorage.clear();
                        // Clear any TikTok-specific blocking data
                        indexedDB.deleteDatabase('tiktok_web');
                        indexedDB.deleteDatabase('tiktokWeb');
                    """)

                    # Try to navigate to upload page with retries
                    max_retries = 3
                    for attempt in range(max_retries):
                        try:
                            page.goto("https://www.tiktok.com/upload", timeout=120000, wait_until="domcontentloaded")
                            break
                        except Exception as nav_error:
                            if attempt < max_retries - 1:
                                self.add_log(f"Navigation attempt {attempt + 1} failed, retrying...", level="warning")
                                page.wait_for_timeout(2000)
                            else:
                                raise nav_error

                    # Give user time to login manually with helpful guidance
                    login_msg = """Browser window opened successfully!

If you encounter "Maximum attempts reached" error:
• This is TikTok's rate limiting
• Wait 30-60 minutes before trying again
• Try using a different browser or incognito mode
• Make sure you're not logged into multiple TikTok accounts
• Consider using a VPN if issues persist

Once logged in, close the browser window."""

                    messagebox.showinfo("TikTok Login", login_msg)

                    # Wait for user to close the browser
                    while page.context.pages:
                        page.wait_for_timeout(1000)

                    browser.close()
                    self.add_log("TikTok login session saved successfully", level="success")

            except Exception as login_error:
                error_msg = str(login_error)
                if "Maximum attempts reached" in error_msg or "rate limit" in error_msg.lower():
                    helpful_error = """TikTok Login Failed: Maximum Attempts Reached

This error means TikTok has detected too many login attempts.

To resolve this issue:
1. Close all browser windows
2. Wait 30-60 minutes before trying again
3. Try using a different browser (Chrome, Firefox, Edge)
4. Use incognito/private browsing mode
5. Clear all browser cookies and cache manually
6. Try accessing tiktok.com from your regular browser first
7. Consider using a VPN if you have one

The bot will automatically clear stored session data on the next attempt."""
                    messagebox.showerror("TikTok Login Blocked", helpful_error)
                else:
                    messagebox.showerror("Login Error", f"Failed to open TikTok login: {login_error}")

                self.add_log(f"TikTok login failed: {login_error}", level="error")

        threading.Thread(target=run_login, daemon=True).start()

    def _start_uploads(self):
        try:
            from playwright.sync_api import sync_playwright
        except Exception as e:
            messagebox.showerror("Playwright Missing", f"Install Playwright: pip install playwright\nThen run: python -m playwright install\n\n{e}")
            return
        self._stop_flag = False
        def worker():
            prof = Path(self.config.get("uploads", {}).get("tiktok", {}).get("profile_dir", str(BASE_DIR / "profiles" / "tiktok"))).resolve()
            uploaded_dir = Path(self.config.get("paths", {}).get("uploaded_dir", str(BASE_DIR / "uploaded"))).resolve()
            uploaded_dir.mkdir(parents=True, exist_ok=True)
            with sync_playwright() as p:
                browser = p.chromium.launch_persistent_context(user_data_dir=str(prof), headless=False)
                page = browser.new_page()
                for item in self.upload_queue.get_children():
                    if self._stop_flag:
                        break
                    file_path = self.upload_queue.item(item, 'values')[0]
                    self.upload_queue.set(item, "status", "Uploading")
                    try:
                        page.goto("https://www.tiktok.com/upload", timeout=120000)
                        # Upload file input
                        page.set_input_files('input[type="file"]', file_path)
                        # Wait for upload to process
                        page.wait_for_selector('textarea[placeholder*="Describe your post"]', timeout=180000)
                        # Caption + hashtags
                        caption = (self.caption_var.get() or "").strip()
                        tags = (self.hashtags_var.get() or "").strip()
                        full_caption = (caption + " " + tags).strip()
                        page.fill('textarea[placeholder*="Describe your post"]', full_caption[:2200])
                        # Schedule
                        if self.schedule_var.get():
                            try:
                                page.click('label:has-text("Schedule")')
                                if self.schedule_date.get().strip():
                                    page.fill('input[type="date"]', self.schedule_date.get().strip())
                                if self.schedule_time.get().strip():
                                    page.fill('input[type="time"]', self.schedule_time.get().strip())
                            except Exception:
                                pass
                        # Visibility
                        vis = (self.config.get("uploads", {}).get("tiktok", {}).get("visibility", "public")).lower()
                        try:
                            page.click('div[role="button"]:has-text("Who can view this video")')
                            page.click(f'text={"Public" if vis=="public" else ("Friends" if vis=="friends" else "Private")}')
                        except Exception:
                            pass
                        # Post/Schedule button
                        try:
                            if self.schedule_var.get():
                                page.click('button:has-text("Schedule")', timeout=120000)
                            else:
                                page.click('button:has-text("Post")', timeout=120000)
                        except Exception:
                            page.click('button:has-text("Post")', timeout=120000)
                        # Success wait
                        page.wait_for_timeout(5000)
                        # Move file to uploaded
                        dst = uploaded_dir / Path(file_path).name
                        try:
                            import shutil
                            shutil.move(file_path, dst)
                        except Exception:
                            pass
                        self.upload_queue.set(item, "status", "Scheduled" if self.schedule_var.get() else "Posted")
                    except Exception as e:
                        self.upload_queue.set(item, "status", f"Failed: {e}")
                browser.close()
        threading.Thread(target=worker, daemon=True).start()

    def _stop_uploads(self):
        self._stop_flag = True

    # --- NEW: Accessibility tab for theme and font size ---
    def setup_accessibility_tab(self):
        acc = ttk.Frame(self.notebook)
        self.notebook.add(acc, text="Accessibility")
        ttk.Label(acc, text="Theme").grid(row=0, column=0, sticky="e", padx=8, pady=8)
        theme_box = ttk.Combobox(acc, values=["System", "Light", "Dark"], width=20)
        theme_box.set("System")
        theme_box.grid(row=0, column=1, sticky="w", padx=8, pady=8)
        ttk.Button(acc, text="Apply", command=lambda: self.apply_theme(theme_box.get().lower())).grid(row=0, column=2, padx=8, pady=8)
        ttk.Label(acc, text="Font Size").grid(row=1, column=0, sticky="e", padx=8, pady=8)
        ttk.Button(acc, text="-", width=3, command=lambda: self.adjust_font(-1)).grid(row=1, column=1, sticky="w", padx=(8,2), pady=8)
        ttk.Button(acc, text="+", width=3, command=lambda: self.adjust_font(1)).grid(row=1, column=1, sticky="w", padx=(48,2), pady=8)
        ttk.Button(acc, text="Reset", command=lambda: self.adjust_font(0, reset=True)).grid(row=1, column=2, padx=8, pady=8)

    def apply_theme(self, mode):
        # Simple theme toggles for ttk styles
        s = ttk.Style()
        if mode == "dark":
            try:
                s.theme_use('clam')
            except:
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
                self.basic_log_text.configure(bg=entry_bg, fg=entry_fg, insertbackground=entry_fg)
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
            except:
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
                self.basic_log_text.configure(bg="#ffffff", fg=fg, insertbackground=fg)
                self.advanced_log_text.configure(bg="#ffffff", fg=fg, insertbackground=fg)
            except Exception:
                pass
            try:
                self.config_canvas.configure(background=bg, highlightthickness=0)
            except Exception:
                pass
            try:
                self.steps_list.configure(bg="#ffffff", fg=fg, selectbackground="#e0e0e0", selectforeground=fg)
            except Exception:
                pass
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
            except:
                pass

    def adjust_font(self, delta, reset=False):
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

    def load_config(self):
        try:
            if Path(CONFIG_FILE).exists():
                self.config = toml.load(CONFIG_FILE)
                self.add_log("Config loaded successfully", level="info")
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
                self.template_config = toml.load(template_path)
            else:
                self.template_config = {}
                self.add_log("Template config not found. UI may not have all options.", level="warning")
        except Exception as e:
            self.add_log(f"Error loading template config: {e}", level="error")
            self.config = {}
        self.build_config_ui()
        self.refresh_fields()
        self.update_credential_status()
        self.update_credential_status()

    def save_config(self, show_message=False):
        try:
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
                        if value.lower() in ["true", "false"]:
                            value = value.lower() == "true"
                        else:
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
            with open(CONFIG_FILE, "w") as f:
                toml.dump(self.config, f)
            if show_message:
                messagebox.showinfo("Saved", f"Config saved to {CONFIG_FILE}")
            self.add_log("Configuration saved successfully", level="success")
            self.status_bar.config(text="Config saved")
            self.update_credential_status()
        except Exception as e:
            messagebox.showerror("Error", f"Error saving config: {e}")
            self.add_log(f"Error saving config: {e}", level="error")

    def import_config(self):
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
                self.update_credential_status()
            except Exception as e:
                messagebox.showerror("Error", f"Error importing config: {e}")
                self.add_log(f"Error importing config: {e}", level="error")

    def export_config(self):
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
            except Exception as e:
                messagebox.showerror("Error", f"Error exporting config: {e}")
                self.add_log(f"Error exporting config: {e}", level="error")

    # --- NEW: Profiles (save/load named configs) ---
    def save_profile(self):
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

    def build_config_ui(self):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.input_widgets.clear()
        if not self.config:
            return
        row = 0
        row = self.recurse_sections(self.config, [], row)

    def recurse_sections(self, d, path, row):
        subsections = {k: v for k, v in d.items() if isinstance(v, dict)}
        values = {k: v for k, v in d.items() if not isinstance(v, dict)}
        if values:
            row = self.add_section_ui(path, values, row)
        for key, sub in subsections.items():
            row = self.recurse_sections(sub, path + [key], row)
        return row

    def add_section_ui(self, section_path, settings_dict, row):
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

        elif key == "encoder_preset":
            # Import encoder presets here to ensure availability
            widget = ttk.Combobox(self.scrollable_frame, values=self.encoder_presets.keys(), width=38, state="readonly")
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
        self.update_credential_status()

    def start_execution(self):
        if self.is_running:
            return
        # Save the current config state from the GUI *before* starting
        self.save_config()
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
        self.status_label.config(text="Status: Initializing...")
        # -----------------------------
        # --- END NEW ---
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        # --- MODIFIED: Progress bar mode ---
        # self.progress_bar.config(mode='indeterminate') # Removed
        # self.progress_bar.start() # Removed
        # --- END MODIFIED ---
        self.status_var.set("Initializing...")
        self.output_text.delete(1.0, tk.END)
        self.execution_thread = threading.Thread(target=self.run_main_process)
        self.execution_thread.daemon = True
        self.execution_thread.start()
        # --- NEW: Schedule periodic GUI updates ---
        self.root.after(1000, self.update_elapsed_time) # Start updating elapsed time every second
        self.root.after(100, self.update_gui_from_queue) # Schedule queue polling for thread-safety
        # ----------------------------------------
        # Note: monitor_process is removed as logic is in update_gui_from_queue

    # --- NEW: Method to update elapsed time ---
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

    # --- END NEW ---
    # --- NEW: Method to update GUI safely using after() ---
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
                    # --- NEW: Enhanced Progress Parsing (from previous update) ---
                    if "BATCH_START:" in msg_data:
                        try:
                            self.batch_size = int(msg_data.split(":")[1].strip())
                            self.progress["maximum"] = self.batch_size * 100
                            self.current_video = 0
                            print(f"DEBUG: Batch size set to {self.batch_size}") # Debug print
                            # --- NEW: Update status label ---
                            self.status_label.config(text="Status: Batch started")
                            # -----------------------------
                            # --- NEW: Reset progress bar ---
                            # self.process_queue.put(('progress_update', 0)) # Optional: explicit reset
                            # -----------------------------
                        except (ValueError, IndexError):
                            print(f"DEBUG: Failed to parse BATCH_START: {msg_data}") # Debug print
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
                                print(f"DEBUG: Render progress {prog}%, total {total_prog}") # Debug print
                            # --- END MODIFIED ---
                        except (ValueError, IndexError):
                            print(f"DEBUG: Failed to parse RENDER_PROGRESS: {msg_data}") # Debug print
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
                            print(f"DEBUG: Video {completed_index} complete") # Debug print
                            # --- NEW: Update status label ---
                            # self.status_label.config(text=f"Status: Video {completed_index} complete") # Handled by progress update or time left
                            # -----------------------------
                            # --- END MODIFIED ---
                        except (ValueError, IndexError):
                            print(f"DEBUG: Failed to parse VIDEO_COMPLETE: {msg_data}") # Debug print
                    # --- NEW: Handle STEP_COMPLETE messages for granular status ---
                    elif "STEP_COMPLETE:" in msg_data:
                        try:
                            parts = msg_data.split(":")[1].strip().split()
                            step_name = parts[0]
                            percent = None
                            if len(parts) > 1:
                                try:
                                    percent = int(parts[1])
                                except:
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
                    # --- End Show Simplified Output ---
                elif msg_type == 'error':
                    error_msg = f"ERROR: {msg_data}"
                    self.append_output(error_msg, "error")
                    self.add_log(error_msg, level="error")
                    self.add_log_to_advanced(error_msg, tag="error")
                    # Surface error prominently in status bar
                    self.status_bar.config(text=error_msg)
                    self.status_label.config(text=f"Status: {error_msg}")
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

    # --- END NEW: Method to update GUI safely using after() ---
    def run_main_process(self):
        try:
            cmd = [sys.executable, "main.py"]
            # Post ID override logic removed.
            # The main.py script will read post_id from config.toml.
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

    # --- NEW: TTS test using current settings ---
    def test_tts(self):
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
            # Some engines require a reddit_obj in constructor (e.g., GoogleTranslate)
            modules = {
                "googletranslate": GoogleTranslate(test_obj),
                "streamlabspolly": StreamlabsPolly(),
                "awspolly": AWSPolly(),
                "tiktok": TikTok(),
                "elevenlabs": ElevenLabs(),
                "pyttsx": PyTTSX(),
            }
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
            # Use engine wrapper to normalize behavior for engines relying on settings
            engine.call_tts("sample", processed)
            # Play with system default
            sample_path = str(BASE_DIR / "assets" / "temp" / "__tts_test__" / "mp3" / "sample.mp3")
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
            elif "Couldn’t load speech" in err or "aid value" in err:
                messagebox.showerror("TikTok TTS Error",
                                     "TikTok request failed. Ensure sessionid is valid and try another voice.")
            else:
                messagebox.showerror("TTS Test Error", err)
            self.add_log(f"TTS test error: {err}", level="error")

    def update_credential_status(self):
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

    def append_output(self, text, tag=""):
        """Append text to the simplified execution output area"""
        self.output_text.insert(tk.END, text + "\n", tag)
        self.output_text.see(tk.END)

    def add_log(self, message, level="info"):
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
            self.basic_log_text.insert(tk.END, log_entry, tag)
            self.basic_log_text.see(tk.END)

    def add_log_to_advanced(self, message, tag=""):
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        self.advanced_log_text.insert(tk.END, log_entry, tag)
        self.advanced_log_text.see(tk.END)

    def stop_execution(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            stop_msg = "🛑 Process terminated by user"
            self.append_output(stop_msg, "warning")
            self.add_log(stop_msg, level="warning")
            self.add_log_to_advanced(stop_msg, tag="warning")
        self.execution_finished()

    def execution_finished(self):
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

    def open_results_folder(self):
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

    def clear_logs(self):
        self.basic_log_text.delete(1.0, tk.END)
        self.advanced_log_text.delete(1.0, tk.END)
        self.add_log("Logs cleared by user.", level="info")
        self.add_log_to_advanced("Logs cleared by user.", tag="info")

    def save_logs(self):
        current_tab_index = self.logs_notebook.index(self.logs_notebook.select())
        log_text_widget = None
        log_type_name = ""
        if current_tab_index == 0:
            log_text_widget = self.basic_log_text
            log_type_name = "Basic"
        elif current_tab_index == 1:
            log_text_widget = self.advanced_log_text
            log_type_name = "Advanced"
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

    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.add_log("Reddit Video Maker GUI started", level="info")
        self.root.mainloop()

    def on_closing(self):
        if self.is_running:
            if messagebox.askokcancel("Quit", "Video generation is running. Stop it and quit?"):
                self.stop_execution()
                self.root.destroy()
        else:
            self.root.destroy()

    # --- Methods for Completed Videos Tab ---
    def load_and_display_videos(self):
        """Load video data from file and display it in the Treeview."""
        self.video_data = self.load_video_data()
        self.populate_videos_treeview()

    def _browse_uploaded_dir(self):
        path = filedialog.askdirectory(initialdir=self.uploaded_dir_var.get() or str(BASE_DIR))
        if path:
            self.uploaded_dir_var.set(path)
            if "paths" not in self.config:
                self.config["paths"] = {}
            self.config["paths"]["uploaded_dir"] = path
            self.save_config()
            self.load_and_display_uploaded()

    def _browse_compilations_dir(self):
        path = filedialog.askdirectory(initialdir=self.compilations_dir_var.get() or str(BASE_DIR))
        if path:
            self.compilations_dir_var.set(path)
            if "compilations" not in self.config:
                self.config["compilations"] = {}
            self.config["compilations"]["output_dir"] = path
            self.save_config()
            self.load_and_display_compilations()

    def _scan_folder_for_videos(self, folder):
        results = []
        try:
            base = Path(folder).resolve()
            if not base.exists():
                return results
            exts = {".mp4", ".mov", ".mkv"}
            for p in base.rglob("*"):
                if p.is_file() and p.suffix.lower() in exts:
                    try:
                        size_bytes = p.stat().st_size
                        mtime = p.stat().st_mtime
                        date_str = datetime.datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M')
                        duration = self.get_video_duration(str(p)) if 'FFMPEG_AVAILABLE' in globals() and FFMPEG_AVAILABLE else "N/A"
                        results.append((p.name, size_bytes, date_str, duration))
                    except Exception:
                        continue
        except Exception:
            return results
        return results

    def load_and_display_uploaded(self):
        for item in self.uploaded_tree.get_children():
            self.uploaded_tree.delete(item)
        for name, size_bytes, date_str, duration in self._scan_folder_for_videos(self.uploaded_dir_var.get()):
            self.uploaded_tree.insert("", tk.END, values=(name, self.format_file_size(size_bytes), date_str, duration))

    def load_and_display_compilations(self):
        for item in self.compilations_tree.get_children():
            self.compilations_tree.delete(item)
        for name, size_bytes, date_str, duration in self._scan_folder_for_videos(self.compilations_dir_var.get()):
            self.compilations_tree.insert("", tk.END, values=(name, self.format_file_size(size_bytes), date_str, duration))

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

    # --- NEW: Method to handle Treeview selection ---
    def on_treeview_select(self, event):
        """Enable or disable the 'Open Selected Video' button based on selection."""
        selection = self.videos_tree.selection()
        if selection:
            self.open_selected_btn.config(state="normal")
        else:
            self.open_selected_btn.config(state="disabled")

    # --- MODIFIED: Method to handle double-clicks on Treeview ---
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

    # --- END MODIFIED ---
    # --- NEW: Method to open selected video ---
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

    # --- END NEW ---
    # --- NEW: Method for sorting Treeview ---
    # --- Modified/NEW Method: Handle Header Click for Sorting ---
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

    # --- Modified/NEW Method: Perform the Actual Sorting ---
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

    # --- END NEW ---
    # --- Modified Method: Update Progress Label ---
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


if __name__ == "__main__":
    try:
        gui = RedditVideoMakerGUI()
        gui.run()
    except Exception as e:
        print(f"Error starting GUI: {e}")
        import tkinter.messagebox as messagebox
        messagebox.showerror("Startup Error", f"Failed to start GUI: {e}")

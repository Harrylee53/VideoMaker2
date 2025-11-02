"""
Piper TTS GUI Addon
Provides GUI widgets for downloading and managing Piper TTS voices.
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import subprocess
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

try:
    from piper_voice_manager import PiperVoiceManager
except ImportError:
    PiperVoiceManager = None


class PiperTTSManager:
    """Manages Piper TTS installation and voice downloads through GUI."""
    
    def __init__(self, parent_frame, log_callback=None):
        """
        Initialize the Piper TTS Manager widget.
        
        Args:
            parent_frame: The parent tkinter frame to add widgets to
            log_callback: Optional callback function for logging messages
        """
        self.parent_frame = parent_frame
        self.log = log_callback or print
        self.voice_manager = PiperVoiceManager() if PiperVoiceManager else None
        self.download_thread = None
        
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup the Piper TTS management UI."""
        # Main container
        container = ttk.LabelFrame(self.parent_frame, text="Piper TTS Setup & Management", padding=10)
        container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Status section
        status_frame = ttk.Frame(container)
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(status_frame, text="Status:", font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=(0, 5))
        self.status_label = ttk.Label(status_frame, text="Checking...", foreground="gray")
        self.status_label.pack(side=tk.LEFT)
        
        ttk.Button(status_frame, text="Refresh Status", command=self.check_piper_status).pack(side=tk.RIGHT)
        
        # Installation section
        install_frame = ttk.LabelFrame(container, text="Installation", padding=10)
        install_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(install_frame, text="Install Piper TTS executable:", 
                 font=("Arial", 9)).pack(anchor='w', pady=(0, 5))
        
        btn_frame = ttk.Frame(install_frame)
        btn_frame.pack(fill=tk.X)
        
        ttk.Button(btn_frame, text="Install via pip", 
                  command=self.install_piper_pip).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Open GitHub Releases", 
                  command=self.open_piper_github).pack(side=tk.LEFT, padx=(0, 5))
        
        # Voice management section
        voice_frame = ttk.LabelFrame(container, text="Voice Model Management", padding=10)
        voice_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Voice selection
        select_frame = ttk.Frame(voice_frame)
        select_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(select_frame, text="Language:").pack(side=tk.LEFT, padx=(0, 5))
        self.language_var = tk.StringVar(value="en_US")
        lang_combo = ttk.Combobox(select_frame, textvariable=self.language_var, 
                                  values=["en_US", "en_GB", "es_ES", "fr_FR", "de_DE", "it_IT", "pt_BR"],
                                  width=10, state="readonly")
        lang_combo.pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Label(select_frame, text="Quality:").pack(side=tk.LEFT, padx=(0, 5))
        self.quality_var = tk.StringVar(value="medium")
        quality_combo = ttk.Combobox(select_frame, textvariable=self.quality_var,
                                     values=["x_low", "low", "medium", "high"],
                                     width=10, state="readonly")
        quality_combo.pack(side=tk.LEFT)
        
        # Voice list
        list_frame = ttk.Frame(voice_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 5))
        
        ttk.Label(list_frame, text="Available Voices:", 
                 font=("Arial", 9, "bold")).pack(anchor='w', pady=(0, 5))
        
        # Scrollable voice list
        list_container = ttk.Frame(list_frame)
        list_container.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_container, orient=tk.VERTICAL)
        self.voice_listbox = tk.Listbox(list_container, height=8, 
                                        yscrollcommand=scrollbar.set,
                                        selectmode=tk.SINGLE)
        scrollbar.config(command=self.voice_listbox.yview)
        
        self.voice_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Voice action buttons
        voice_btn_frame = ttk.Frame(voice_frame)
        voice_btn_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(voice_btn_frame, text="List Voices", 
                  command=self.list_voices).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(voice_btn_frame, text="Download Selected", 
                  command=self.download_selected_voice).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(voice_btn_frame, text="Download Recommended", 
                  command=self.download_recommended).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(voice_btn_frame, text="Check Installed", 
                  command=self.check_installed_voices).pack(side=tk.LEFT, padx=(0, 5))
        
        # Progress section
        progress_frame = ttk.Frame(container)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.progress_bar = ttk.Progressbar(progress_frame, mode='indeterminate')
        self.progress_bar.pack(fill=tk.X, pady=(0, 5))
        
        self.progress_label = ttk.Label(progress_frame, text="")
        self.progress_label.pack(anchor='w')
        
        # Log output
        log_frame = ttk.LabelFrame(container, text="Output Log", padding=5)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.output_text = scrolledtext.ScrolledText(log_frame, height=8, wrap=tk.WORD)
        self.output_text.pack(fill=tk.BOTH, expand=True)
        
        # Configure text tags for colored output
        self.output_text.tag_configure("error", foreground="red")
        self.output_text.tag_configure("success", foreground="green")
        self.output_text.tag_configure("info", foreground="blue")
        self.output_text.tag_configure("warning", foreground="orange")
        
        # Initial status check
        self.check_piper_status()
    
    def log_message(self, message, level="info"):
        """Log a message to the output text widget."""
        self.output_text.insert(tk.END, f"{message}\n", level)
        self.output_text.see(tk.END)
        self.log(message, level=level)
    
    def check_piper_status(self):
        """Check if Piper TTS is installed and available."""
        def check():
            try:
                # Check for piper executable
                result = subprocess.run(["piper", "--version"], 
                                      capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    self.status_label.config(text="✓ Piper installed", foreground="green")
                    self.log_message("Piper TTS is installed and available", "success")
                else:
                    self.status_label.config(text="✗ Piper not found", foreground="red")
                    self.log_message("Piper TTS executable not found", "warning")
            except FileNotFoundError:
                self.status_label.config(text="✗ Piper not installed", foreground="red")
                self.log_message("Piper TTS is not installed. Use 'Install via pip' or download from GitHub.", "warning")
            except Exception as e:
                self.status_label.config(text="✗ Check failed", foreground="red")
                self.log_message(f"Error checking Piper status: {e}", "error")
        
        threading.Thread(target=check, daemon=True).start()
    
    def install_piper_pip(self):
        """Install Piper TTS via pip."""
        def install():
            self.progress_bar.start()
            self.progress_label.config(text="Installing Piper TTS...")
            self.log_message("Starting Piper TTS installation via pip...", "info")
            
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "piper-tts"],
                    capture_output=True, text=True, timeout=300
                )
                
                if result.returncode == 0:
                    self.log_message("✓ Piper TTS installed successfully!", "success")
                    self.progress_label.config(text="Installation complete!")
                    self.check_piper_status()
                    messagebox.showinfo("Success", "Piper TTS installed successfully!")
                else:
                    self.log_message(f"Installation failed:\n{result.stderr}", "error")
                    self.progress_label.config(text="Installation failed")
                    messagebox.showerror("Error", f"Failed to install Piper TTS:\n{result.stderr}")
            except Exception as e:
                self.log_message(f"Error during installation: {e}", "error")
                self.progress_label.config(text="Installation error")
                messagebox.showerror("Error", f"Error installing Piper TTS:\n{e}")
            finally:
                self.progress_bar.stop()
        
        threading.Thread(target=install, daemon=True).start()
    
    def open_piper_github(self):
        """Open Piper TTS GitHub releases page."""
        import webbrowser
        webbrowser.open("https://github.com/rhasspy/piper/releases")
        self.log_message("Opened Piper GitHub releases in browser", "info")
    
    def list_voices(self):
        """List available voices for the selected language and quality."""
        if not self.voice_manager:
            messagebox.showerror("Error", "Voice manager not available")
            return
        
        def list_task():
            self.progress_bar.start()
            self.progress_label.config(text="Fetching voice list...")
            self.voice_listbox.delete(0, tk.END)
            
            try:
                language = self.language_var.get()
                quality = self.quality_var.get() if self.quality_var.get() != "All" else None
                
                voices = self.voice_manager.list_available_voices(
                    language=language, 
                    quality=quality
                )
                
                if voices:
                    for voice in voices:
                        self.voice_listbox.insert(tk.END, voice['key'])
                    self.log_message(f"Found {len(voices)} voices for {language}", "success")
                    self.progress_label.config(text=f"Found {len(voices)} voices")
                else:
                    self.log_message("No voices found for selected criteria", "warning")
                    self.progress_label.config(text="No voices found")
                    
            except Exception as e:
                self.log_message(f"Error listing voices: {e}", "error")
                self.progress_label.config(text="Error listing voices")
            finally:
                self.progress_bar.stop()
        
        threading.Thread(target=list_task, daemon=True).start()
    
    def download_selected_voice(self):
        """Download the selected voice model."""
        if not self.voice_manager:
            messagebox.showerror("Error", "Voice manager not available")
            return
        
        selection = self.voice_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a voice to download")
            return
        
        voice_key = self.voice_listbox.get(selection[0])
        
        def download_task():
            self.progress_bar.start()
            self.progress_label.config(text=f"Downloading {voice_key}...")
            self.log_message(f"Starting download of {voice_key}...", "info")
            
            try:
                success = self.voice_manager.download_voice(voice_key)
                
                if success:
                    self.log_message(f"✓ Successfully downloaded {voice_key}!", "success")
                    self.progress_label.config(text="Download complete!")
                    messagebox.showinfo("Success", f"Downloaded {voice_key} successfully!")
                else:
                    self.log_message(f"Failed to download {voice_key}", "error")
                    self.progress_label.config(text="Download failed")
                    messagebox.showerror("Error", f"Failed to download {voice_key}")
            except Exception as e:
                self.log_message(f"Error downloading voice: {e}", "error")
                self.progress_label.config(text="Download error")
                messagebox.showerror("Error", f"Error downloading voice:\n{e}")
            finally:
                self.progress_bar.stop()
        
        threading.Thread(target=download_task, daemon=True).start()
    
    def download_recommended(self):
        """Download the recommended human-like voice."""
        if not self.voice_manager:
            messagebox.showerror("Error", "Voice manager not available")
            return
        
        recommended = "en_US-lessac-medium"
        
        response = messagebox.askyesno(
            "Download Recommended Voice",
            f"Download recommended voice: {recommended}\n\n"
            "This is the most human-like female voice for US English."
        )
        
        if not response:
            return
        
        def download_task():
            self.progress_bar.start()
            self.progress_label.config(text=f"Downloading {recommended}...")
            self.log_message(f"Downloading recommended voice: {recommended}...", "info")
            
            try:
                success = self.voice_manager.download_voice(recommended)
                
                if success:
                    self.log_message(f"✓ Successfully downloaded {recommended}!", "success")
                    self.progress_label.config(text="Download complete!")
                    messagebox.showinfo("Success", 
                                      f"Downloaded {recommended} successfully!\n\n"
                                      "Set your config.toml:\n"
                                      "voice_choice = \"pipertts\"\n"
                                      f"piper_model = \"models/{recommended}.onnx\"")
                else:
                    self.log_message(f"Failed to download {recommended}", "error")
                    self.progress_label.config(text="Download failed")
                    messagebox.showerror("Error", f"Failed to download {recommended}")
            except Exception as e:
                self.log_message(f"Error downloading voice: {e}", "error")
                self.progress_label.config(text="Download error")
                messagebox.showerror("Error", f"Error downloading voice:\n{e}")
            finally:
                self.progress_bar.stop()
        
        threading.Thread(target=download_task, daemon=True).start()
    
    def check_installed_voices(self):
        """Check which voices are installed."""
        if not self.voice_manager:
            messagebox.showerror("Error", "Voice manager not available")
            return
        
        def check_task():
            self.progress_bar.start()
            self.progress_label.config(text="Checking installed voices...")
            
            try:
                installed = self.voice_manager.list_installed_voices()
                
                if installed:
                    self.log_message(f"Installed voices ({len(installed)}):", "success")
                    for voice in installed:
                        self.log_message(f"  - {voice}", "info")
                    self.progress_label.config(text=f"{len(installed)} voices installed")
                    messagebox.showinfo("Installed Voices", 
                                      f"Found {len(installed)} installed voice(s):\n\n" +
                                      "\n".join(installed[:5]) +
                                      ("\n..." if len(installed) > 5 else ""))
                else:
                    self.log_message("No voices installed", "warning")
                    self.progress_label.config(text="No voices installed")
                    messagebox.showinfo("No Voices", 
                                      "No Piper voice models found.\n\n"
                                      "Use 'Download Recommended' to get started!")
            except Exception as e:
                self.log_message(f"Error checking installed voices: {e}", "error")
                self.progress_label.config(text="Error checking voices")
            finally:
                self.progress_bar.stop()
        
        threading.Thread(target=check_task, daemon=True).start()


def add_piper_section_to_diagnostics(diagnostics_frame, log_callback=None):
    """
    Add Piper TTS management section to the diagnostics tab.
    
    Args:
        diagnostics_frame: The diagnostics tab frame
        log_callback: Optional callback for logging
    
    Returns:
        PiperTTSManager instance
    """
    return PiperTTSManager(diagnostics_frame, log_callback)


if __name__ == "__main__":
    # Test the GUI addon standalone
    root = tk.Tk()
    root.title("Piper TTS Manager - Test")
    root.geometry("800x700")
    
    manager = PiperTTSManager(root)
    
    root.mainloop()

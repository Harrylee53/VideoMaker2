#!/usr/bin/env python3
"""
Test script to verify the Configuration tab layout fix.
This creates a minimal version of the Configuration tab to test the layout.
"""

import tkinter as tk
from tkinter import ttk

def test_configuration_layout():
    """Test the Configuration tab layout with the fix applied."""
    
    # Create main window
    root = tk.Tk()
    root.title("Configuration Tab Layout Test")
    root.geometry("800x600")
    
    # Create notebook
    notebook = ttk.Notebook(root)
    notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
    
    # Create Configuration tab
    config_frame = ttk.Frame(notebook)
    notebook.add(config_frame, text="Configuration")
    
    # Configure grid layout - THIS IS THE KEY FIX
    # Row 0: buttons (fixed height)
    # Row 1: credential status (fixed height) 
    # Row 2: scrollable content (expands to fill remaining space)
    config_frame.grid_rowconfigure(2, weight=1)  # Only row 2 gets expansion weight
    config_frame.grid_columnconfigure(0, weight=1)
    
    # Control buttons - row 0
    btn_frame = ttk.Frame(config_frame)
    btn_frame.grid(row=0, column=0, sticky="ew", padx=5, pady=(5, 0))
    
    buttons = ["Reload Config", "Save Config", "Import Config", "Export Config", "Save Profile", "Load Profile"]
    for text in buttons:
        ttk.Button(btn_frame, text=text).pack(side=tk.LEFT, padx=5)
    
    # Credential status badges - row 1 (between buttons and content)
    creds_frame = ttk.Frame(config_frame)
    creds_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=(6, 0))
    
    ttk.Label(creds_frame, text="TikTok: Unknown", foreground="#666").pack(side=tk.LEFT, padx=5)
    ttk.Label(creds_frame, text="ElevenLabs: Unknown", foreground="#666").pack(side=tk.LEFT, padx=12)
    
    # Create scrollable container - row 2 (expands to fill remaining space)
    container = ttk.Frame(config_frame)
    container.grid(row=2, column=0, sticky="nsew", padx=5, pady=(5, 0))
    
    canvas = tk.Canvas(container)
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
    scrollable_frame = ttk.Frame(canvas)
    
    scrollable_frame.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    
    canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    
    # Add some test content to the scrollable frame
    for i in range(50):
        ttk.Label(scrollable_frame, text=f"Configuration Option {i+1}").pack(anchor="w", padx=10, pady=5)
        ttk.Entry(scrollable_frame, width=40).pack(anchor="w", padx=10, pady=(0, 10))
    
    # Add instructions
    instructions = tk.Label(root, text="Resize the window to test the layout. The scrollable area should expand to fill remaining space.", 
                           wraplength=780, justify="center", font=("Arial", 10))
    instructions.pack(pady=5)
    
    # Status label to show current behavior
    status_label = tk.Label(root, text="Layout Test: Scrollable area should expand when window is resized", 
                           font=("Arial", 9, "italic"))
    status_label.pack(pady=(0, 5))
    
    root.mainloop()

if __name__ == "__main__":
    test_configuration_layout()

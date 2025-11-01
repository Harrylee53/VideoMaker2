#!/usr/bin/env python3
"""
Fix script for GUInew_optimized.py - removes incorrect class redefinition
"""

import re

def fix_gui_file():
    """Fix the GUI file by removing incorrect class redefinition."""
    with open('/home/engine/project/GUInew_optimized.py', 'r') as f:
        content = f.read()
    
    # Find the problematic section and fix it
    # Remove the incorrect class redefinition
    pattern = r'(    def _on_cancel\(self\):\s*""".*Handle Cancel button click."""\s*self\.dialog\.destroy\(\)\s*)(\s*# Restore main class context\s*class OptimizedRedditVideoMakerGUI:\s*pass.*?)(\s*# ==================== MAIN APPLICATION METHODS ====================)'
    
    replacement = r'\1\3'
    
    fixed_content = re.sub(pattern, replacement, content, flags=re.DOTALL)
    
    # Write back the fixed content
    with open('/home/engine/project/GUInew_optimized.py', 'w') as f:
        f.write(fixed_content)
    
    print("GUI file fixed successfully!")

if __name__ == "__main__":
    fix_gui_file()
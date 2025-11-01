"""
Test script for Piper TTS integration
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_piper_integration():
    print("Testing Piper TTS Integration...")
    
    # Test 1: Check if piper_tts module can be imported
    try:
        from piper_tts import PiperTTS, get_voices
        print("[OK] Successfully imported piper_tts module")
        
        # Test voice listing
        voices = get_voices()
        print(f"[INFO] Available voices: {voices}")
    except ImportError as e:
        print(f"[ERROR] Failed to import piper_tts: {e}")
        return False
    
    # Test 2: Try to initialize PiperTTS with default config
    try:
        piper = PiperTTS()
        print(f"[OK] Successfully initialized PiperTTS - Available: {piper.is_available}")
    except Exception as e:
        print(f"[ERROR] Failed to initialize PiperTTS: {e}")
        return False
    
    # Test 3: Check if TTS/piper.py exists and can be imported
    try:
        from TTS.piper import Piper
        piper_engine = Piper()
        print("[OK] Successfully imported and instantiated Piper TTS engine")
    except ImportError as e:
        print(f"[ERROR] Failed to import TTS.piper: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] Failed to instantiate Piper engine: {e}")
        return False
    
    # Test 4: Check if engine_wrapper can handle Piper
    try:
        from TTS.engine_wrapper import get_tts_engine
        # Create a mock reddit object
        mock_reddit_obj = {
            "thread_id": "test_thread",
            "thread_title": "Test Thread",
            "comments": [{"comment_body": "Test comment"}],
            "thread_post": ["Test post"]
        }
        
        # Test if we can get a Piper engine
        engine = get_tts_engine("piper", mock_reddit_obj)
        print("[OK] Successfully created Piper TTS engine via engine wrapper")
    except Exception as e:
        print(f"[ERROR] Failed to create Piper engine via wrapper: {e}")
        return False
    
    print("\nAll integration tests passed! Piper TTS is properly integrated.")
    return True

if __name__ == "__main__":
    result = test_piper_integration()
    sys.exit(0 if result else 1)
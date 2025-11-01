"""
Test script for parallel Google TTS functionality
"""

import os
import sys
import tempfile
import shutil
import types
from pathlib import Path
from unittest import mock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Provide stub modules for gtts and mutagen if they are not available
if "gtts" not in sys.modules:
    fake_gtts = types.ModuleType("gtts")

    class _DummyGTTS:
        def __init__(self, *args, **kwargs):
            pass

        def save(self, filepath):
            Path(filepath).write_bytes(b"dummy")

    fake_gtts.gTTS = _DummyGTTS
    sys.modules["gtts"] = fake_gtts

if "mutagen" not in sys.modules or "mutagen.mp3" not in sys.modules:
    fake_mutagen = types.ModuleType("mutagen")
    fake_mutagen_mp3 = types.ModuleType("mutagen.mp3")

    class _DummyMP3:
        def __init__(self, filepath):
            self.info = types.SimpleNamespace(length=1.0)

    fake_mutagen_mp3.MP3 = _DummyMP3
    fake_mutagen.mp3 = fake_mutagen_mp3
    sys.modules.setdefault("mutagen", fake_mutagen)
    sys.modules["mutagen.mp3"] = fake_mutagen_mp3

if "toml" not in sys.modules:
    fake_toml = types.ModuleType("toml")

    class _DummyTomlError(Exception):
        pass

    def _dummy_load(_):
        return {}

    def _dummy_dump(data, file_obj):
        if hasattr(file_obj, "write"):
            file_obj.write("# dummy toml\n")

    fake_toml.load = _dummy_load
    fake_toml.dump = _dummy_dump
    fake_toml.TomlDecodeError = _DummyTomlError
    sys.modules["toml"] = fake_toml

def test_parallel_tts():
    print("Testing Parallel TTS Synthesis...")
    
    # Test 1: Check if GTTS has supports_parallel flag
    try:
        from TTS.GTTS import GoogleTranslate
        
        # Check class-level attribute
        assert hasattr(GoogleTranslate, 'supports_parallel'), "GoogleTranslate should have supports_parallel attribute"
        assert GoogleTranslate.supports_parallel is True, "supports_parallel should be True"
        
        print("[OK] GoogleTranslate.supports_parallel = True")
    except ImportError as e:
        print(f"[ERROR] Failed to import GoogleTranslate: {e}")
        return False
    except AssertionError as e:
        print(f"[ERROR] {e}")
        return False
    
    # Test 2: Check if settings have parallel fields
    try:
        from utils import settings
        
        # Create temp config to test settings loading
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "test_config.toml"
            template_path = Path(__file__).parent / "utils" / ".config.template.toml"
            
            # Create minimal config
            config_path.write_text("""
[settings]
[settings.tts]
voice_choice = "googletranslate"

[reddit]
[reddit.thread]
subreddit = "test"
            """)
            
            # Load config
            config = settings.check_toml(str(template_path), str(config_path))
            
            if not config:
                print("[ERROR] Failed to load config")
                return False
            
            # Check that defaults were applied
            assert "settings" in config, "Config should have settings"
            assert "tts" in config["settings"], "Settings should have tts"
            
            tts_config = config["settings"]["tts"]
            assert "parallel_synthesis" in tts_config, "TTS config should have parallel_synthesis"
            assert "max_workers" in tts_config, "TTS config should have max_workers"
            assert "retry_attempts" in tts_config, "TTS config should have retry_attempts"
            
            print(f"[OK] Settings loaded with defaults:")
            print(f"     parallel_synthesis = {tts_config.get('parallel_synthesis')}")
            print(f"     max_workers = {tts_config.get('max_workers')}")
            print(f"     retry_attempts = {tts_config.get('retry_attempts')}")
            
    except Exception as e:
        print(f"[ERROR] Settings test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Test parallel execution with mocked gTTS
    try:
        from TTS.engine_wrapper import TTSEngine
        from TTS.GTTS import GoogleTranslate
        
        # Create mock reddit object
        mock_reddit_obj = {
            "thread_id": "test_123",
            "thread_title": "Test Title",
            "comments": [
                {"comment_body": "Comment 1"},
                {"comment_body": "Comment 2"},
                {"comment_body": "Comment 3"},
            ],
            "thread_post": []
        }
        
        # Create temp directory for outputs
        with tempfile.TemporaryDirectory() as tmpdir:
            test_path = Path(tmpdir) / "test_output"
            test_path.mkdir(parents=True)
            
            # Mock the gTTS to avoid actual API calls
            with mock.patch('TTS.GTTS.gTTS') as mock_gtts, \
                 mock.patch('TTS.GTTS.MP3') as mock_mp3, \
                 mock.patch('moviepy.editor.AudioFileClip') as mock_audio_clip, \
                 mock.patch('TTS.engine_wrapper.settings') as mock_settings_module:
                
                # Configure mock settings
                mock_settings_module.config = {
                    "settings": {
                        "tts": {
                            "voice_choice": "googletranslate",
                            "parallel_synthesis": True,
                            "max_workers": 2,
                            "retry_attempts": 2,
                            "random_voice": False,
                            "no_emojis": False,
                            "silence_duration": 0,
                        },
                        "storymode": False,
                    },
                    "reddit": {
                        "thread": {
                            "post_lang": "en"
                        }
                    }
                }
                
                # Mock gTTS save method
                def mock_save(filepath):
                    # Create empty mp3 file
                    Path(filepath).write_bytes(b"fake mp3 data")
                
                mock_gtts_instance = mock.MagicMock()
                mock_gtts_instance.save = mock_save
                mock_gtts.return_value = mock_gtts_instance
                
                # Mock MP3 info
                mock_mp3_instance = mock.MagicMock()
                mock_mp3_instance.info.length = 2.5
                mock_mp3.return_value = mock_mp3_instance
                
                # Mock AudioFileClip
                mock_clip = mock.MagicMock()
                mock_clip.duration = 2.5
                mock_clip.close = mock.MagicMock()
                mock_audio_clip.return_value = mock_clip
                
                # Create TTS engine
                tts_module = GoogleTranslate(mock_reddit_obj)
                engine = TTSEngine(
                    tts_module=tts_module,
                    reddit_object=mock_reddit_obj,
                    path=str(test_path) + "/"
                )
                
                # Run TTS synthesis
                length, count = engine.run()
                
                # Verify results
                assert length > 0, "Total length should be greater than 0"
                assert count == 3, f"Should have processed 3 comments, got {count}"
                
                # Verify files were created
                mp3_dir = test_path / "test_123" / "mp3"
                assert mp3_dir.exists(), "MP3 directory should exist"
                
                title_mp3 = mp3_dir / "title.mp3"
                assert title_mp3.exists(), "Title MP3 should exist"
                
                for i in range(3):
                    comment_mp3 = mp3_dir / f"comment_{i}.mp3"
                    assert comment_mp3.exists(), f"Comment {i} MP3 should exist"
                
                print(f"[OK] Parallel TTS execution successful")
                print(f"     Total length: {length:.2f}s")
                print(f"     Comments processed: {count}")
                print(f"     Files created: {len(list(mp3_dir.glob('*.mp3')))}")
                
    except Exception as e:
        print(f"[ERROR] Parallel execution test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 4: Test sequential fallback
    try:
        from TTS.engine_wrapper import TTSEngine
        from TTS.GTTS import GoogleTranslate
        
        mock_reddit_obj = {
            "thread_id": "test_456",
            "thread_title": "Test Title Sequential",
            "comments": [
                {"comment_body": "Comment A"},
                {"comment_body": "Comment B"},
            ],
            "thread_post": []
        }
        
        with tempfile.TemporaryDirectory() as tmpdir:
            test_path = Path(tmpdir) / "test_output_seq"
            test_path.mkdir(parents=True)
            
            with mock.patch('TTS.GTTS.gTTS') as mock_gtts, \
                 mock.patch('TTS.GTTS.MP3') as mock_mp3, \
                 mock.patch('moviepy.editor.AudioFileClip') as mock_audio_clip, \
                 mock.patch('TTS.engine_wrapper.settings') as mock_settings_module:
                
                # Configure mock settings (parallel disabled)
                mock_settings_module.config = {
                    "settings": {
                        "tts": {
                            "voice_choice": "googletranslate",
                            "parallel_synthesis": False,  # Sequential mode
                            "max_workers": 4,
                            "retry_attempts": 3,
                            "random_voice": False,
                            "no_emojis": False,
                            "silence_duration": 0,
                        },
                        "storymode": False,
                    },
                    "reddit": {
                        "thread": {
                            "post_lang": "en"
                        }
                    }
                }
                
                def mock_save(filepath):
                    Path(filepath).write_bytes(b"fake mp3 data")
                
                mock_gtts_instance = mock.MagicMock()
                mock_gtts_instance.save = mock_save
                mock_gtts.return_value = mock_gtts_instance
                
                mock_mp3_instance = mock.MagicMock()
                mock_mp3_instance.info.length = 1.5
                mock_mp3.return_value = mock_mp3_instance
                
                mock_clip = mock.MagicMock()
                mock_clip.duration = 1.5
                mock_clip.close = mock.MagicMock()
                mock_audio_clip.return_value = mock_clip
                
                tts_module = GoogleTranslate(mock_reddit_obj)
                engine = TTSEngine(
                    tts_module=tts_module,
                    reddit_object=mock_reddit_obj,
                    path=str(test_path) + "/"
                )
                
                length, count = engine.run()
                
                assert length > 0, "Total length should be greater than 0"
                assert count == 2, f"Should have processed 2 comments, got {count}"
                
                print(f"[OK] Sequential TTS execution successful")
                print(f"     Total length: {length:.2f}s")
                print(f"     Comments processed: {count}")
                
    except Exception as e:
        print(f"[ERROR] Sequential execution test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print("\nAll tests passed! Parallel TTS is properly implemented.")
    return True

if __name__ == "__main__":
    result = test_parallel_tts()
    sys.exit(0 if result else 1)

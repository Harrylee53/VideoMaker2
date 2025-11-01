#!/usr/bin/env python3
"""
Test script for video validator functionality
Used to verify video integrity and repair capabilities
"""

import os
import logging
from pathlib import Path
from video_validator import VideoValidator, repair_corrupted_backgrounds, validate_background_video_set

# Set up logging
logging.basicConfig(level=logging.INFO)

def test_background_videos():
    """Test validation of background videos"""
    print("Testing background video validation...")

    validator = VideoValidator()

    # Test basic validation
    results = validator.validate_background_videos("assets/backgrounds/video/")
    print(f"Validated {len(results)} background videos")

    # Count valid/invalid videos
    valid_count = sum(1 for r in results.values() if r.get("valid", False))
    invalid_count = len(results) - valid_count

    print(f"Valid videos: {valid_count}/{len(results)}")
    print(f"Invalid videos: {invalid_count}/{len(results)}")

    # Report any invalid videos
    for video_name, validation in results.items():
        if not validation.get("valid", False):
            print(f"  INVALID: {video_name}")
            for error in validation.get("errors", []):
                print(f"    - {error}")

    return results

def test_compilation_videos():
    """Test validation of generated compilation videos"""
    print("\nTesting compilation video validation...")

    validator = VideoValidator()

    results = validator.validate_compilation_videos("compilations/")
    print(f"Validated {len(results)} compilation videos")

    # Count valid/invalid videos
    valid_count = sum(1 for r in results.values() if r.get("valid", False))
    invalid_count = len(results) - valid_count

    print(f"Valid compilation videos: {valid_count}/{len(results)}")
    print(f"Invalid compilation videos: {invalid_count}/{len(results)}")

    # Report any invalid videos
    for video_name, validation in results.items():
        if not validation.get("valid", False):
            print(f"  INVALID: {video_name}")
            for error in validation.get("errors", []):
                print(f"    - {error}")

    return results

def test_individual_video():
    """Test validation of a specific video file"""
    print("\nTesting individual video validation...")

    # Find a background video to test
    background_dir = Path("assets/backgrounds/video/")
    mp4_files = list(background_dir.glob("*.mp4"))

    if mp4_files:
        test_video = mp4_files[0]
        print(f"Testing video: {test_video.name}")

        validator = VideoValidator()
        result = validator.validate_video_file(str(test_video))

        print(f"Video valid: {result.get('valid', False)}")
        print(f"Duration: {result.get('duration', 'N/A')}")
        print(f"Codec: {result.get('codec', 'N/A')}")
        print(f"Resolution: {result.get('resolution', 'N/A')}")

        if not result.get("valid", False):
            print("Errors:")
            for error in result.get("errors", []):
                print(f"  - {error}")

        return result
    else:
        print("No background videos found to test")
        return None

def test_repair_functionality():
    """Test repair functionality on corrupted videos"""
    print("\nTesting repair functionality...")

    repair_results = repair_corrupted_backgrounds(auto_repair=False)  # Don't auto-repair, just report
    print(f"Corrupted videos found: {len(repair_results['corrupted_videos'])}")
    print(f"Total videos: {repair_results['total_videos']}")

    for video_name, errors in repair_results['corrupted_videos']:
        print(f"  {video_name}: {errors}")

def main():
    """Main test function"""
    print("Reddit Video Maker Bot - Video Validator Tests")
    print("=" * 50)

    try:
        # Test background video validation
        bg_results = test_background_videos()

        # Test compilation video validation
        comp_results = test_compilation_videos()

        # Test individual video
        individual_result = test_individual_video()

        # Test repair functionality
        test_repair_functionality()

        print("\n" + "=" * 50)
        print("Video validator tests completed successfully!")

        # Overall summary
        total_valid = 0
        total_invalid = 0

        if bg_results:
            bg_valid = sum(1 for r in bg_results.values() if r.get("valid", False))
            bg_invalid = len(bg_results) - bg_valid
            total_valid += bg_valid
            total_invalid += bg_invalid

        if comp_results:
            comp_valid = sum(1 for r in comp_results.values() if r.get("valid", False))
            comp_invalid = len(comp_results) - comp_valid
            total_valid += comp_valid
            total_invalid += comp_invalid

        print(f"\nOverall Summary:")
        print(f"  Valid videos: {total_valid}")
        print(f"  Invalid videos: {total_invalid}")
        print(f"  Total videos: {total_valid + total_invalid}")

    except Exception as e:
        print(f"Error during testing: {e}")
        import traceback
        traceback.print_exc()
        return False

    return True

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Test for Module 02 - Audio Processor
"""

import sys
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

def test_module02():
    """Test Audio Processor module using existing session."""

    print("🧪 Testing Module 02: Audio Processor")

    try:
        from modules import AudioProcessor
        from utils.json_handler import SessionDataHandler

        # Look for existing test session from Module 01
        test_sessions_dir = Path("output/test_sessions")
        if not test_sessions_dir.exists():
            print("❌ No test sessions found. Run test_module01.py first.")
            return False

        # Find the most recent test session
        test_session = None
        for session_dir in test_sessions_dir.iterdir():
            if session_dir.is_dir() and (session_dir / "session_data.json").exists():
                test_session = session_dir
                break

        if not test_session:
            print("❌ No valid test session found. Run test_module01.py first.")
            return False

        print(f"📂 Using test session: {test_session.name}")

        json_path = test_session / "session_data.json"

        # Load session data and check if video was downloaded
        session_data = SessionDataHandler(str(json_path))
        youtube_data = session_data.get_section("youtube")
        video_path = youtube_data.get("downloaded_path")

        if not video_path or not Path(video_path).exists():
            print("❌ No video file found in session. Run test_module01.py first.")
            return False

        print(f"🎥 Input video: {Path(video_path).name}")

        # Create and run audio processor
        processor = AudioProcessor(str(json_path), str(test_session))

        print("\n🚀 Starting audio processing test...")
        success = processor.execute()

        if success:
            print("✅ Module 02 test PASSED!")

            # Reload session data to get latest updates
            session_data = SessionDataHandler(str(json_path))
            audio_data = session_data.get_section("audio")
            stats = audio_data.get("processing_stats", {})

            print(f"🎵 Raw audio: {Path(audio_data.get('raw_wav_path', '')).name}")
            print(f"🎤 Voice isolated: {Path(audio_data.get('voice_isolated_path', '')).name}")
            print(f"🔧 Compressed: {Path(audio_data.get('compressed_path', '')).name}")
            print(f"📏 Normalized: {Path(audio_data.get('normalized_path', '')).name}")
            print(f"🎯 Final audio: {Path(audio_data.get('final_processed_path', '')).name}")

            # Show statistics
            duration = stats.get('duration_seconds', 0)
            file_size = stats.get('file_size_mb', 0)
            silence_removed = stats.get('silence_removed', 0)

            print(f"📊 Duration: {duration/60:.1f}m")
            print(f"📊 File size: {file_size:.1f}MB")
            print(f"📊 Silence removed: {silence_removed:.1f}s")

            # Verify final file exists
            final_path = audio_data.get('final_processed_path', '')
            if final_path and Path(final_path).exists():
                print(f"✅ Final audio file verified on disk")
                return True
            else:
                print(f"⚠️  Final audio file not found: {final_path}")
                return False

        else:
            print("❌ Module 02 test FAILED!")
            return False

    except Exception as e:
        print(f"❌ Test error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_module02()
    sys.exit(0 if success else 1)
#!/usr/bin/env python3
"""
Simple test for Module 01 - YouTube Downloader
"""

import sys
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

def test_module01():
    """Test YouTube Downloader module."""

    # Use a short, safe test video (let's find a recent sermon from the church)
    # For now, let's use a generic test URL
    test_url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"  # Short "Me at the zoo" video

    print("🧪 Testing Module 01: YouTube Downloader")
    print(f"📺 Test URL: {test_url}")

    try:
        from modules import YouTubeDownloader
        from utils.json_handler import SessionDataHandler

        # Create test session
        session_dir = Path("output/test_sessions/test_module01")
        session_dir.mkdir(parents=True, exist_ok=True)

        json_path = session_dir / "session_data.json"

        # Initialize session data with test URL
        session_data = SessionDataHandler(str(json_path))
        session_data.update_section("youtube", {"url": test_url})

        # Create and run module
        downloader = YouTubeDownloader(str(json_path), str(session_dir))

        print("\n🚀 Starting download test...")
        success = downloader.execute()

        if success:
            print("✅ Module 01 test PASSED!")

            # Reload session data to get latest updates
            session_data = SessionDataHandler(str(json_path))
            youtube_data = session_data.get_section("youtube")
            print(f"📹 Title: {youtube_data.get('title', 'Unknown')}")
            print(f"⏱️  Duration: {youtube_data.get('duration', 0)} seconds")
            print(f"📁 Downloaded to: {youtube_data.get('downloaded_path', 'Unknown')}")

            # Verify file actually exists
            downloaded_path = youtube_data.get('downloaded_path', '')
            if downloaded_path and Path(downloaded_path).exists():
                file_size = Path(downloaded_path).stat().st_size
                print(f"📊 File size: {file_size / 1024:.1f} KB")
                print(f"✅ File verified on disk")
            else:
                print(f"⚠️  Downloaded file not found at: {downloaded_path}")

            return True
        else:
            print("❌ Module 01 test FAILED!")
            return False

    except Exception as e:
        print(f"❌ Test error: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_module01()
    sys.exit(0 if success else 1)
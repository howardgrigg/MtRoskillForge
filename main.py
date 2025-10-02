#!/usr/bin/env python3
"""
YouTube Podcast Processor - Main Coordinating Script

Processes YouTube sermon videos into professional podcasts and social media clips.
"""

import sys
import argparse
from datetime import datetime
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

from config import settings
from utils.logger import setup_logger, log_system_info
from utils.json_handler import SessionDataHandler

# Import modules (we'll add these as we implement them)
from modules import YouTubeDownloader, AudioProcessor, Transcriber, QuoteExtractor, QuoteMatcher, SubtitleGenerator, ReelCreator, ContentSuggester, UserInputHandler, FinalPodcastCreator

class PipelineManager:
    """Manages the complete YouTube-to-podcast processing pipeline."""

    def __init__(self, youtube_url: str, session_id: str = None):
        """
        Initialize pipeline manager.

        Args:
            youtube_url: YouTube video URL to process
            session_id: Optional custom session ID
        """
        self.youtube_url = youtube_url

        # Create session directory
        if session_id:
            self.session_id = session_id
        else:
            self.session_id = datetime.now().strftime(settings.SESSION_ID_FORMAT)

        self.session_dir = settings.SESSIONS_DIR / self.session_id
        self.session_dir.mkdir(parents=True, exist_ok=True)

        self.json_path = self.session_dir / "session_data.json"

        # Set up logging
        self.logger = setup_logger("PipelineManager", self.session_dir)

        # Initialize session data
        self.session_data = SessionDataHandler(str(self.json_path))

        # Set the YouTube URL in session data
        self.session_data.update_section("youtube", {"url": youtube_url})

    def run_pipeline(self, start_from_module: int = 1) -> bool:
        """
        Execute the complete processing pipeline.

        Args:
            start_from_module: Module number to start from (1-10)

        Returns:
            True if pipeline completed successfully
        """
        self.logger.info("🚀 Starting YouTube Podcast Processing Pipeline")
        self.logger.info(f"📁 Session: {self.session_id}")
        self.logger.info(f"🔗 YouTube URL: {self.youtube_url}")

        log_system_info(self.logger)

        # Define modules in execution order
        modules = [
            (1, "YouTube Downloader", YouTubeDownloader),
            (2, "Audio Processor", AudioProcessor),
            (3, "Transcriber", Transcriber),
            (4, "Quote Extractor", QuoteExtractor),
            (5, "Quote Matcher", QuoteMatcher),
            (6, "Subtitle Generator", SubtitleGenerator),
            (7, "Reel Creator", ReelCreator),
            (8, "Content Suggester", ContentSuggester),
            (9, "User Input Handler", UserInputHandler),
            (10, "Final Podcast Creator", FinalPodcastCreator),
        ]

        # Filter modules to start from specified module
        modules_to_run = [m for m in modules if m[0] >= start_from_module]

        total_modules = len(modules_to_run)
        completed_modules = 0

        for module_num, module_name, module_class in modules_to_run:
            self.logger.info(f"\n{'='*50}")
            self.logger.info(f"📦 Module {module_num}: {module_name}")
            self.logger.info(f"{'='*50}")

            try:
                # Create and run module
                module = module_class(str(self.json_path), str(self.session_dir))
                success = module.execute()

                if success:
                    completed_modules += 1
                    self.logger.info(f"✅ Module {module_num} completed successfully")
                    self._log_pipeline_progress(completed_modules, total_modules)
                else:
                    self.logger.error(f"❌ Module {module_num} failed")
                    self._log_failure_summary(module_num, module_name)
                    return False

            except Exception as e:
                self.logger.error(f"❌ Unexpected error in Module {module_num}: {str(e)}", exc_info=True)
                self._log_failure_summary(module_num, module_name)
                return False

        # Pipeline completed successfully
        self._log_success_summary(completed_modules)
        return True

    def run_single_module(self, module_num: int) -> bool:
        """
        Run a single module for testing or debugging.

        Args:
            module_num: Module number to run (1-10)

        Returns:
            True if module completed successfully
        """
        module_map = {
            1: ("YouTube Downloader", YouTubeDownloader),
            2: ("Audio Processor", AudioProcessor),
            3: ("Transcriber", Transcriber),
            4: ("Quote Extractor", QuoteExtractor),
            5: ("Quote Matcher", QuoteMatcher),
            6: ("Subtitle Generator", SubtitleGenerator),
            7: ("Reel Creator", ReelCreator),
            8: ("Content Suggester", ContentSuggester),
            9: ("User Input Handler", UserInputHandler),
            10: ("Final Podcast Creator", FinalPodcastCreator),
        }

        if module_num not in module_map:
            self.logger.error(f"Module {module_num} not implemented yet")
            return False

        module_name, module_class = module_map[module_num]

        self.logger.info(f"🔧 Running single module: {module_num} - {module_name}")

        try:
            module = module_class(str(self.json_path), str(self.session_dir))
            success = module.execute()

            if success:
                self.logger.info(f"✅ Module {module_num} completed successfully")
            else:
                self.logger.error(f"❌ Module {module_num} failed")

            return success

        except Exception as e:
            self.logger.error(f"❌ Error running module {module_num}: {str(e)}", exc_info=True)
            return False

    def get_status(self) -> dict:
        """Get current pipeline status."""
        return self.session_data.get_processing_stats()

    def _log_pipeline_progress(self, completed: int, total: int):
        """Log overall pipeline progress."""
        percentage = (completed / total) * 100
        self.logger.info(f"🎯 Pipeline Progress: {completed}/{total} modules ({percentage:.1f}%)")

    def _log_success_summary(self, completed_modules: int):
        """Log success summary."""
        stats = self.session_data.get_processing_stats()

        self.logger.info(f"\n{'='*50}")
        self.logger.info("🎉 PIPELINE COMPLETED SUCCESSFULLY!")
        self.logger.info(f"{'='*50}")
        self.logger.info(f"📊 Session: {stats['session_id']}")
        self.logger.info(f"✅ Completed modules: {completed_modules}")
        self.logger.info(f"📁 Output directory: {self.session_dir}")

        # Log key output files
        youtube_data = self.session_data.get_section("youtube")
        if youtube_data.get("downloaded_path"):
            self.logger.info(f"🎥 Video: {Path(youtube_data['downloaded_path']).name}")

        self.logger.info(f"📄 Session data: {self.json_path.name}")

    def _log_failure_summary(self, failed_module: int, module_name: str):
        """Log failure summary."""
        self.logger.error(f"\n{'='*50}")
        self.logger.error("❌ PIPELINE FAILED")
        self.logger.error(f"{'='*50}")
        self.logger.error(f"💥 Failed at Module {failed_module}: {module_name}")
        self.logger.error(f"📁 Session directory: {self.session_dir}")
        self.logger.error(f"📄 Check logs in: {self.json_path}")

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="YouTube Podcast Processor - Convert YouTube videos to podcasts and social clips"
    )

    parser.add_argument(
        "youtube_url",
        nargs='?',  # Make optional for list-sessions and status commands
        help="YouTube video URL to process"
    )

    parser.add_argument(
        "--session-id",
        help="Custom session ID (default: auto-generated timestamp)"
    )

    parser.add_argument(
        "--start-from",
        type=int,
        choices=range(1, 11),
        default=1,
        help="Module number to start from (1-10)"
    )

    parser.add_argument(
        "--single-module",
        type=int,
        choices=range(1, 11),
        help="Run only a single module (1-10)"
    )

    parser.add_argument(
        "--status",
        action="store_true",
        help="Show status of existing session (requires --session-id)"
    )

    parser.add_argument(
        "--list-sessions",
        action="store_true",
        help="List all available sessions"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Handle list sessions
    if args.list_sessions:
        print("📁 Available sessions:")
        if settings.SESSIONS_DIR.exists():
            sessions = sorted([d.name for d in settings.SESSIONS_DIR.iterdir() if d.is_dir()])
            if sessions:
                for session in sessions:
                    print(f"   {session}")
            else:
                print("   No sessions found")
        else:
            print("   Sessions directory does not exist")
        return 0

    # Validate YouTube URL (unless using list-sessions or existing session)
    if not args.list_sessions and not args.youtube_url and not args.session_id:
        print("❌ Error: YouTube URL is required (unless using existing session with --session-id)")
        return 1

    if args.youtube_url and not args.youtube_url.startswith(("https://www.youtube.com/", "https://youtu.be/")):
        print("❌ Error: Please provide a valid YouTube URL")
        return 1

    try:
        # Create pipeline manager
        # If no URL provided but session_id exists, use a placeholder URL
        youtube_url = args.youtube_url or "existing_session"
        pipeline = PipelineManager(youtube_url, args.session_id)

        # Handle status request
        if args.status:
            status = pipeline.get_status()
            print(f"📊 Session Status: {status['session_id']}")
            print(f"📅 Created: {status.get('created_at', 'Unknown')}")
            print(f"✅ Completed modules: {', '.join(status['completed_modules'])}")
            print(f"📝 Log entries: {status['total_log_entries']}")
            return 0

        # Run pipeline
        if args.single_module:
            success = pipeline.run_single_module(args.single_module)
        else:
            success = pipeline.run_pipeline(args.start_from)

        return 0 if success else 1

    except KeyboardInterrupt:
        print("\n⏹️  Pipeline interrupted by user")
        return 1
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
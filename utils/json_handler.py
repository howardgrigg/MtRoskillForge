"""
JSON session data handler for YouTube Podcast Processor
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class SessionDataHandler:
    """Handles loading, saving, and updating session JSON data."""

    def __init__(self, json_path: str):
        self.json_path = Path(json_path)
        self.data = self._load_or_create()

    def _load_or_create(self) -> Dict[str, Any]:
        """Load existing JSON or create new session data structure."""
        if self.json_path.exists():
            try:
                with open(self.json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                logger.info(f"Loaded existing session data from {self.json_path}")
                return data
            except Exception as e:
                logger.error(f"Error loading session data: {e}")
                return self._create_new_session()
        else:
            return self._create_new_session()

    def _create_new_session(self) -> Dict[str, Any]:
        """Create new session data structure."""
        session_id = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

        data = {
            "session_id": session_id,
            "created_at": datetime.now().isoformat(),
            "youtube": {
                "url": "",
                "video_id": "",
                "title": "",
                "downloaded_path": "",
                "duration": 0,
                "thumbnail_url": "",
                "upload_date": "",
                "description": ""
            },
            "audio": {
                "final_processed_path": "",
                "processing_stats": {
                    "duration_seconds": 0,
                    "silence_removed": 0.0,
                    "original_lufs": 0.0,
                    "target_lufs": -16.0,
                    "processing_time": 0.0,
                    "file_size_bytes": 0,
                    "file_size_mb": 0.0,
                    "compression_enabled": True,
                    "normalization_enabled": True,
                    "eq_enabled": False
                }
            },
            "transcription": {
                "full_transcript": "",
                "word_level_data": [],
                "transcript_file_path": "",
                "language": "en",
                "confidence_score": 0.0,
                "word_count": 0,
                "processing_stats": {
                    "model_used": "",
                    "total_words": 0,
                    "duration_seconds": 0,
                    "characters": 0,
                    "processing_method": ""
                }
            },
            "quotes": {
                "extracted_quotes": [],
                "matched_quotes": []
            },
            "subtitles": {
                "subtitle_files": []
            },
            "reels": {
                "created_reels": []
            },
            "content_suggestions": {
                "sermon_titles": [],
                "youtube_descriptions": []
            },
            "user_input": {
                "selected_title": "",
                "preacher_name": "",
                "series_name": "",
                "date": "",
                "additional_metadata": {}
            },
            "final_podcast": {
                "mp3_path": "",
                "duration": 0,
                "file_size": 0
            },
            "processing_log": []
        }

        logger.info(f"Created new session data structure: {session_id}")
        return data

    def save(self) -> bool:
        """Save current data to JSON file."""
        try:
            # Create directory if it doesn't exist
            self.json_path.parent.mkdir(parents=True, exist_ok=True)

            # Save with pretty formatting
            with open(self.json_path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)

            logger.debug(f"Session data saved to {self.json_path}")
            return True

        except Exception as e:
            logger.error(f"Error saving session data: {e}")
            return False

    def update_section(self, section: str, data: Dict[str, Any]) -> bool:
        """Update a specific section of the session data."""
        try:
            if section not in self.data:
                logger.warning(f"Section '{section}' not found in session data")
                self.data[section] = {}

            self.data[section].update(data)
            return self.save()

        except Exception as e:
            logger.error(f"Error updating section '{section}': {e}")
            return False

    def get_section(self, section: str) -> Dict[str, Any]:
        """Get a specific section of the session data."""
        return self.data.get(section, {})

    def log_progress(self, module: str, message: str, level: str = "INFO") -> None:
        """Add a progress message to the processing log."""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "module": module,
            "level": level,
            "message": message
        }

        if "processing_log" not in self.data:
            self.data["processing_log"] = []

        self.data["processing_log"].append(log_entry)
        self.save()

        # Also log to Python logger
        getattr(logger, level.lower(), logger.info)(f"[{module}] {message}")

    def get_session_id(self) -> str:
        """Get the session ID."""
        return self.data.get("session_id", "unknown")

    def get_session_dir(self) -> Path:
        """Get the session directory path."""
        return self.json_path.parent

    def file_exists(self, section: str, key: str) -> bool:
        """Check if a file path exists in the session data."""
        try:
            file_path = self.data.get(section, {}).get(key, "")
            if file_path:
                return Path(file_path).exists()
            return False
        except:
            return False

    def get_file_path(self, section: str, key: str) -> Optional[str]:
        """Get a file path from the session data."""
        return self.data.get(section, {}).get(key)

    def set_file_path(self, section: str, key: str, file_path: str) -> bool:
        """Set a file path in the session data."""
        if section not in self.data:
            self.data[section] = {}

        self.data[section][key] = str(file_path)
        return self.save()

    def get_processing_stats(self) -> Dict[str, Any]:
        """Get processing statistics summary."""
        stats = {
            "session_id": self.get_session_id(),
            "created_at": self.data.get("created_at"),
            "total_log_entries": len(self.data.get("processing_log", [])),
            "completed_modules": []
        }

        # Check which modules have completed
        if self.data.get("youtube", {}).get("downloaded_path"):
            stats["completed_modules"].append("youtube_downloader")

        if self.data.get("audio", {}).get("final_processed_path"):
            stats["completed_modules"].append("audio_processor")

        if self.data.get("transcription", {}).get("full_transcript"):
            stats["completed_modules"].append("transcriber")

        if self.data.get("quotes", {}).get("extracted_quotes"):
            stats["completed_modules"].append("quote_extractor")

        if self.data.get("quotes", {}).get("matched_quotes"):
            stats["completed_modules"].append("quote_matcher")

        if self.data.get("subtitles", {}).get("subtitle_files"):
            stats["completed_modules"].append("subtitle_generator")

        if self.data.get("reels", {}).get("created_reels"):
            stats["completed_modules"].append("reel_creator")

        if self.data.get("content_suggestions", {}).get("sermon_titles"):
            stats["completed_modules"].append("content_suggester")

        if self.data.get("user_input", {}).get("selected_title"):
            stats["completed_modules"].append("user_input_handler")

        if self.data.get("final_podcast", {}).get("mp3_path"):
            stats["completed_modules"].append("final_podcast_creator")

        return stats
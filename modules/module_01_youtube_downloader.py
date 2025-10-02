"""
Module 01: YouTube Downloader

Downloads video from YouTube and extracts metadata using yt-dlp.
"""

import subprocess
import re
import json
from pathlib import Path
from typing import Dict, Any, Optional

from .base_module import BaseModule
from config import settings

class YouTubeDownloader(BaseModule):
    """Downloads YouTube videos and extracts metadata."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)

    def check_prerequisites(self) -> bool:
        """Check if yt-dlp is available."""
        try:
            subprocess.run(['yt-dlp', '--version'],
                         capture_output=True, check=True, timeout=10)
            return True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            self.logger.error("yt-dlp not found. Please install with: pip install yt-dlp")
            return False

    def run(self) -> bool:
        """
        Download YouTube video and extract metadata.

        Returns:
            True if download successful
        """
        # Get YouTube URL from command line or use latest from channel
        youtube_data = self.get_session_data("youtube")
        url = youtube_data.get("url")

        if not url:
            self.logger.error("No YouTube URL provided")
            return False

        try:
            # Extract video metadata first
            metadata = self._extract_metadata(url)
            if not metadata:
                return False

            # Download the video
            downloaded_path = self._download_video(url, metadata)
            if not downloaded_path:
                return False

            # Update session data with all information
            youtube_update = {
                "url": url,
                "video_id": metadata.get("id", ""),
                "title": metadata.get("title", ""),
                "downloaded_path": str(downloaded_path),
                "duration": metadata.get("duration", 0),
                "thumbnail_url": metadata.get("thumbnail", ""),
                "upload_date": metadata.get("upload_date", ""),
                "description": metadata.get("description", "")[:500]  # Truncate long descriptions
            }

            return self.update_session_data("youtube", youtube_update)

        except Exception as e:
            self.logger.error(f"Error in YouTube download: {str(e)}")
            return False

    def _extract_metadata(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Extract video metadata without downloading.

        Args:
            url: YouTube URL

        Returns:
            Metadata dictionary or None if failed
        """
        self.log_progress("Extracting video metadata...")

        try:
            cmd = [
                'yt-dlp',
                '--dump-json',
                '--no-download',
                url
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=settings.DOWNLOAD_TIMEOUT
            )

            if result.returncode != 0:
                self.logger.error(f"Metadata extraction failed: {result.stderr}")
                return None

            metadata = json.loads(result.stdout)

            # Log key information
            title = metadata.get("title", "Unknown")
            duration = metadata.get("duration", 0)
            uploader = metadata.get("uploader", "Unknown")

            self.logger.info(f"📹 Title: {title}")
            self.logger.info(f"🎭 Channel: {uploader}")
            self.logger.info(f"⏱️  Duration: {self._format_duration(duration)}")

            return metadata

        except subprocess.TimeoutExpired:
            self.logger.error("Metadata extraction timed out")
            return None
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse metadata JSON: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Error extracting metadata: {e}")
            return None

    def _download_video(self, url: str, metadata: Dict[str, Any]) -> Optional[Path]:
        """
        Download the video file.

        Args:
            url: YouTube URL
            metadata: Video metadata

        Returns:
            Path to downloaded file or None if failed
        """
        video_id = metadata.get("id", "unknown")
        title = metadata.get("title", "video")

        # Check if this video already exists in a prior session
        existing_file = self._find_existing_download(video_id)
        if existing_file:
            self.logger.info(f"♻️  Found existing download from prior session")
            self.logger.info(f"📁 Source: {existing_file.parent.name}/{existing_file.name}")

            # Copy to current session
            safe_title = self._sanitize_filename(title)
            dest_path = self.session_dir / f"{safe_title}_{video_id}{existing_file.suffix}"

            try:
                import shutil
                shutil.copy2(existing_file, dest_path)
                self.logger.info(f"✅ Copied to current session: {dest_path.name}")

                # Also copy associated files if they exist (thumbnail, info.json)
                self._copy_associated_files(existing_file, dest_path)

                return dest_path
            except Exception as e:
                self.logger.warning(f"Failed to copy existing file: {e}")
                self.logger.info("Falling back to fresh download...")

        # Sanitize filename
        safe_title = self._sanitize_filename(title)
        output_filename = f"{safe_title}_{video_id}.%(ext)s"
        output_path = self.session_dir / output_filename

        self.log_progress(f"Downloading video: {title[:50]}...")

        try:
            cmd = [
                'yt-dlp',
                '--format', settings.YOUTUBE_QUALITY,
                '--output', str(output_path),
                '--no-playlist',
                '--write-thumbnail',
                '--write-info-json',
                url
            ]

            # Run download with progress
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )

            # Monitor download progress
            while True:
                output = process.stdout.readline()
                if output == '' and process.poll() is not None:
                    break
                if output:
                    self._parse_download_progress(output.strip())

            return_code = process.poll()

            if return_code == 0:
                # Find the actual downloaded file
                downloaded_file = self._find_downloaded_file(safe_title, video_id)
                if downloaded_file:
                    self.logger.info(f"✅ Downloaded: {downloaded_file.name}")
                    self.log_progress(f"Download completed: {downloaded_file.name}")
                    return downloaded_file
                else:
                    self.logger.error("Downloaded file not found")
                    return None
            else:
                self.logger.error(f"Download failed with return code: {return_code}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("Download timed out")
            return None
        except Exception as e:
            self.logger.error(f"Error downloading video: {e}")
            return None

    def _find_downloaded_file(self, title: str, video_id: str) -> Optional[Path]:
        """Find the downloaded video file."""
        possible_patterns = [
            f"{title}_{video_id}.mp4",
            f"{title}_{video_id}.mkv",
            f"{title}_{video_id}.webm"
        ]

        for pattern in possible_patterns:
            file_path = self.session_dir / pattern
            if file_path.exists():
                return file_path

        # Fallback: find any video file with the video_id
        for ext in settings.VIDEO_EXTENSIONS:
            for file_path in self.session_dir.glob(f"*{video_id}*{ext}"):
                if file_path.is_file():
                    return file_path

        return None

    def _sanitize_filename(self, filename: str) -> str:
        """
        Sanitize filename for filesystem compatibility.

        Args:
            filename: Original filename

        Returns:
            Sanitized filename
        """
        # Remove/replace problematic characters
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        filename = re.sub(r'\s+', '_', filename)
        filename = filename[:100]  # Limit length
        return filename

    def _format_duration(self, seconds: int) -> str:
        """Format duration in seconds to HH:MM:SS."""
        if not seconds:
            return "Unknown"

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes:02d}:{secs:02d}"

    def _find_existing_download(self, video_id: str) -> Optional[Path]:
        """
        Search prior sessions for an existing download of this video ID.

        Args:
            video_id: YouTube video ID

        Returns:
            Path to existing video file or None if not found
        """
        sessions_dir = settings.SESSIONS_DIR
        if not sessions_dir.exists():
            return None

        # Search all session directories except the current one
        for session_dir in sessions_dir.iterdir():
            if not session_dir.is_dir():
                continue
            if session_dir == self.session_dir:
                continue  # Skip current session

            # Look for video files with this video_id
            for ext in settings.VIDEO_EXTENSIONS:
                for video_file in session_dir.glob(f"*{video_id}*{ext}"):
                    if video_file.is_file() and video_file.stat().st_size > 0:
                        return video_file

        return None

    def _copy_associated_files(self, source_video: Path, dest_video: Path):
        """
        Copy associated files (thumbnail, info.json) from source to destination.

        Args:
            source_video: Source video file path
            dest_video: Destination video file path
        """
        import shutil

        source_base = source_video.stem
        dest_base = dest_video.stem

        # Copy thumbnail if it exists
        for thumb_ext in ['.jpg', '.png', '.webp']:
            source_thumb = source_video.parent / f"{source_base}{thumb_ext}"
            if source_thumb.exists():
                dest_thumb = dest_video.parent / f"{dest_base}{thumb_ext}"
                try:
                    shutil.copy2(source_thumb, dest_thumb)
                    self.logger.debug(f"Copied thumbnail: {dest_thumb.name}")
                except Exception as e:
                    self.logger.debug(f"Could not copy thumbnail: {e}")

        # Copy info.json if it exists
        source_info = source_video.parent / f"{source_base}.info.json"
        if source_info.exists():
            dest_info = dest_video.parent / f"{dest_base}.info.json"
            try:
                shutil.copy2(source_info, dest_info)
                self.logger.debug(f"Copied info.json: {dest_info.name}")
            except Exception as e:
                self.logger.debug(f"Could not copy info.json: {e}")

    def _parse_download_progress(self, line: str):
        """Parse and log download progress from yt-dlp output."""
        # Look for download progress pattern
        progress_match = re.search(r'(\d+(?:\.\d+)?)%', line)
        if progress_match:
            percentage = float(progress_match.group(1))
            if percentage % 10 == 0 or percentage > 95:  # Log every 10% or near completion
                self.logger.info(f"📥 Download progress: {percentage:.1f}%")

        # Look for download speed and ETA
        speed_match = re.search(r'at\s+([0-9.]+\w+/s)', line)
        eta_match = re.search(r'ETA\s+([0-9:]+)', line)

        if speed_match and eta_match:
            speed = speed_match.group(1)
            eta = eta_match.group(1)
            self.logger.debug(f"Speed: {speed}, ETA: {eta}")

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        youtube_data = self.get_session_data("youtube")
        url = youtube_data.get("url", "Not provided")

        return {
            "youtube_url": url,
            "target_quality": settings.YOUTUBE_QUALITY
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        youtube_data = self.get_session_data("youtube")

        return {
            "title": youtube_data.get("title", ""),
            "video_id": youtube_data.get("video_id", ""),
            "duration": self._format_duration(youtube_data.get("duration", 0)),
            "file_path": youtube_data.get("downloaded_path", "")
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> YouTubeDownloader:
    """Create YouTube Downloader module instance."""
    return YouTubeDownloader(json_path, session_dir)
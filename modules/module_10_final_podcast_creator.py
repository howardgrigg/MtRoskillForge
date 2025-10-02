"""
Module 10: Final Podcast Creator

Creates the final podcast MP3 file with ID3 tags using user-provided metadata.
Combines processed audio with metadata for distribution-ready podcast episode.
"""

import shutil
from pathlib import Path
from typing import Dict, Any, Optional
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, TIT2, TPE1, TALB, TDRC, COMM, APIC, TPE2, TCON

from .base_module import BaseModule
from config import settings


class FinalPodcastCreator(BaseModule):
    """Creates final podcast MP3 with ID3 tags."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)

    def check_prerequisites(self) -> bool:
        """Check if processed audio and user input are available."""
        # Check for processed audio
        audio_data = self.get_session_data("audio")
        if not audio_data.get("final_processed_path"):
            self.logger.error("No processed audio file found")
            return False

        # Check for user input
        user_data = self.get_session_data("user_input")
        if not user_data:
            self.logger.error("No user input metadata found")
            return False

        return True

    def run(self) -> bool:
        """
        Create final podcast MP3 with ID3 tags.

        Returns:
            True if podcast created successfully
        """
        try:
            # Get data from session
            audio_data = self.get_session_data("audio")
            user_data = self.get_session_data("user_input")
            youtube_data = self.get_session_data("youtube")

            processed_audio = Path(audio_data["final_processed_path"])

            if not processed_audio.exists():
                self.logger.error(f"Processed audio file not found: {processed_audio}")
                return False

            # Create final podcast filename
            sermon_date = user_data.get("sermon_date", "")
            title = user_data.get("selected_title", "podcast")

            # Sanitize filename
            safe_title = self._sanitize_filename(title)
            podcast_filename = f"{sermon_date}_{safe_title}.mp3"
            podcast_path = self.create_output_path(podcast_filename)

            self.log_progress(f"Creating final podcast: {podcast_filename}")

            # Convert WAV to MP3 if needed
            if processed_audio.suffix.lower() == '.wav':
                self.log_progress("Converting WAV to MP3...")
                success = self._convert_to_mp3(processed_audio, podcast_path)
                if not success:
                    self.logger.error("Failed to convert audio to MP3")
                    return False
            else:
                # Copy if already MP3
                shutil.copy2(processed_audio, podcast_path)

            self.log_progress("Adding ID3 tags...")

            # Add ID3 tags
            success = self._add_id3_tags(podcast_path, user_data, youtube_data)

            if not success:
                self.logger.error("Failed to add ID3 tags")
                return False

            self.logger.info(f"✅ Final podcast created: {podcast_path.name}")

            # Get file size
            file_size_mb = podcast_path.stat().st_size / (1024 * 1024)

            # Update session data
            podcast_data = {
                "podcast_path": str(podcast_path),
                "podcast_filename": podcast_filename,
                "file_size_mb": round(file_size_mb, 2),
                "metadata": {
                    "title": user_data.get("selected_title"),
                    "artist": user_data.get("preacher_name"),
                    "album": user_data.get("series_name") or settings.PODCAST_ALBUM_NAME,
                    "date": user_data.get("sermon_date"),
                    "comment": user_data.get("bible_reading"),
                    "description": user_data.get("selected_description")
                }
            }

            success = self.update_session_data("final_podcast", podcast_data)

            if not success:
                return False

            # Cleanup and organize session folder
            if settings.CLEANUP_SESSION_FOLDER:
                self.log_progress("Organizing session folder...")
                self._cleanup_session_folder(youtube_data)

            return True

        except Exception as e:
            self.logger.error(f"Error creating final podcast: {str(e)}")
            return False

    def _convert_to_mp3(self, input_path: Path, output_path: Path) -> bool:
        """Convert WAV to MP3 using FFmpeg."""
        try:
            import subprocess

            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-codec:a', 'libmp3lame',
                '-b:a', settings.FINAL_MP3_BITRATE,
                '-q:a', str(settings.FINAL_MP3_QUALITY),
                '-y',  # Overwrite output file
                str(output_path)
            ]

            self.logger.debug(f"Running FFmpeg command: {' '.join(cmd)}")

            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            if result.returncode != 0:
                self.logger.error(f"FFmpeg error: {result.stderr}")
                return False

            self.logger.info(f"✅ Converted to MP3: {output_path.name}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to convert to MP3: {e}")
            return False

    def _add_id3_tags(self, audio_path: Path, user_data: Dict, youtube_data: Dict) -> bool:
        """Add ID3 tags to MP3 file."""
        try:
            # Load or create ID3 tags
            try:
                audio = MP3(str(audio_path), ID3=ID3)
            except:
                audio = MP3(str(audio_path))
                audio.add_tags()

            # Clear existing tags
            audio.delete()
            audio = MP3(str(audio_path))
            audio.add_tags()

            # Title (TIT2)
            audio.tags.add(TIT2(encoding=3, text=user_data.get("selected_title", "")))

            # Artist/Preacher (TPE1)
            audio.tags.add(TPE1(encoding=3, text=user_data.get("preacher_name", "")))

            # Album Artist (TPE2) - Church name
            audio.tags.add(TPE2(encoding=3, text=settings.PODCAST_ALBUM_ARTIST))

            # Album/Series (TALB)
            album_name = user_data.get("series_name") or settings.PODCAST_ALBUM_NAME
            audio.tags.add(TALB(encoding=3, text=album_name))

            # Date (TDRC)
            if user_data.get("sermon_date"):
                audio.tags.add(TDRC(encoding=3, text=user_data["sermon_date"]))

            # Genre (TCON)
            audio.tags.add(TCON(encoding=3, text=settings.PODCAST_GENRE))

            # Comment - Bible Reading (COMM)
            bible_reading = user_data.get("bible_reading", "")
            if bible_reading:
                audio.tags.add(
                    COMM(encoding=3, lang='eng', desc='Bible Reading', text=bible_reading)
                )

            # Description (COMM)
            description = user_data.get("selected_description", "")
            if description:
                audio.tags.add(
                    COMM(encoding=3, lang='eng', desc='Description', text=description)
                )

            # Album Art (APIC)
            album_art_path = user_data.get("album_art_path")
            if album_art_path and Path(album_art_path).exists():
                with open(album_art_path, 'rb') as img_file:
                    image_data = img_file.read()

                    # Determine image type
                    mime_type = 'image/jpeg'
                    if album_art_path.lower().endswith('.png'):
                        mime_type = 'image/png'

                    audio.tags.add(
                        APIC(
                            encoding=3,
                            mime=mime_type,
                            type=3,  # Cover (front)
                            desc='Cover',
                            data=image_data
                        )
                    )
                    self.logger.info("✅ Album art embedded")
            else:
                # Try to use YouTube thumbnail
                thumbnail_path = youtube_data.get("thumbnail_path")
                if thumbnail_path and Path(thumbnail_path).exists():
                    with open(thumbnail_path, 'rb') as img_file:
                        image_data = img_file.read()
                        audio.tags.add(
                            APIC(
                                encoding=3,
                                mime='image/jpeg',
                                type=3,
                                desc='Cover',
                                data=image_data
                            )
                        )
                        self.logger.info("✅ YouTube thumbnail used as album art")

            # Save tags
            audio.save()
            self.logger.info("✅ ID3 tags added successfully")

            return True

        except Exception as e:
            self.logger.error(f"Failed to add ID3 tags: {e}")
            return False

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename by removing invalid characters."""
        # Remove invalid filename characters
        invalid_chars = '<>:"/\\|?*'
        for char in invalid_chars:
            filename = filename.replace(char, '')

        # Replace spaces with underscores
        filename = filename.replace(' ', '_')

        # Limit length
        if len(filename) > 100:
            filename = filename[:100]

        return filename

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        audio_data = self.get_session_data("audio")
        user_data = self.get_session_data("user_input")

        return {
            "source_audio": Path(audio_data.get("final_processed_path", "")).name,
            "title": user_data.get("selected_title", "Not set"),
            "preacher": user_data.get("preacher_name", "Not set")
        }

    def _cleanup_session_folder(self, youtube_data: Dict) -> None:
        """Move processing files to logs folder, keep only final outputs."""
        try:
            # Create logs directory
            logs_dir = self.session_dir / "logs"
            logs_dir.mkdir(exist_ok=True)

            self.logger.info("🗂️  Organizing session folder...")

            # Define what to keep in root directory
            # - reels/ folder (contains all vertical videos)
            # - Final podcast MP3
            # - logs/ folder (where we're moving things)

            moved_count = 0
            for item in self.session_dir.iterdir():
                should_move = True

                # Never move the logs folder or reels folder
                if item.name in ["logs", "reels"]:
                    should_move = False

                # Keep final podcast MP3 (has the sermon date in filename)
                elif item.suffix.lower() == '.mp3':
                    should_move = False  # Final podcast MP3

                # Move everything else (video files, wav files, json files, etc.)
                if should_move:
                    try:
                        dest = logs_dir / item.name
                        # If destination exists, remove it first
                        if dest.exists():
                            if dest.is_dir():
                                shutil.rmtree(dest)
                            else:
                                dest.unlink()
                        shutil.move(str(item), str(dest))
                        moved_count += 1
                        self.logger.debug(f"   Moved: {item.name}")
                    except Exception as e:
                        self.logger.warning(f"Could not move {item.name}: {e}")

            self.logger.info(f"✅ Moved {moved_count} processing files to logs/")

            # Log what's left in root
            remaining = [f.name for f in self.session_dir.iterdir() if f.name != "logs"]
            if remaining:
                self.logger.info(f"📁 Final outputs in session root: {', '.join(remaining)}")

        except Exception as e:
            self.logger.warning(f"Error during cleanup: {e}")
            # Don't fail the module if cleanup fails

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        podcast_data = self.get_session_data("final_podcast")

        return {
            "podcast_file": Path(podcast_data.get("podcast_path", "")).name,
            "file_size_mb": podcast_data.get("file_size_mb", 0),
            "has_album_art": bool(podcast_data.get("metadata", {}).get("title"))
        }


# Module factory function
def create_module(json_path: str, session_dir: str) -> FinalPodcastCreator:
    """Create Final Podcast Creator module instance."""
    return FinalPodcastCreator(json_path, session_dir)

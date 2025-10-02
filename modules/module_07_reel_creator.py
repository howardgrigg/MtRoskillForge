"""
Module 07: Reel Creator

Creates vertical video clips (reels) with burned-in subtitles for social media.
Outputs 1080x1920 MP4 files suitable for Instagram/TikTok/YouTube Shorts.
"""

import subprocess
import time
import json
import re
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional, List

from .base_module import BaseModule
from .module_02_audio_processor import AudioProcessor
from config import settings

class ReelCreator(BaseModule):
    """Creates vertical video reels with subtitles."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)
        # Create an AudioProcessor instance to reuse its methods
        self.audio_processor = AudioProcessor(json_path, session_dir)

    def check_prerequisites(self) -> bool:
        """Check if ffmpeg is available."""
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True, timeout=10)
            return True
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            self.logger.error("ffmpeg not found. Please install ffmpeg")
            return False

    def run(self) -> bool:
        """
        Create vertical video reels for all matched quotes.

        Returns:
            True if reel creation successful
        """
        # Get required data from session
        youtube_data = self.get_session_data("youtube")
        quotes_data = self.get_session_data("quotes")
        subtitles_data = self.get_session_data("subtitles")
        audio_data = self.get_session_data("audio")

        video_path = youtube_data.get("downloaded_path")
        matched_quotes = quotes_data.get("matched_quotes", [])
        subtitle_files = subtitles_data.get("subtitle_files", [])

        # Get silence offset - transcript timestamps are relative to processed audio
        # but we need to extract from original video
        silence_removed = audio_data.get("processing_stats", {}).get("silence_removed", 0)
        self.logger.info(f"⏱️  Silence offset: {silence_removed:.2f}s (will be added to all timestamps)")

        if not video_path or not self.validate_file_exists(video_path, "source video"):
            self.logger.error("Source video not found")
            return False

        if not matched_quotes:
            self.logger.error("No matched quotes found")
            return False

        if not subtitle_files:
            self.logger.error("No subtitle files found")
            return False

        try:
            self.log_progress(f"Creating {len(matched_quotes)} vertical reels...")

            created_reels = []
            successful_count = 0

            # Create reels directory
            reels_dir = self.session_dir / "reels"
            reels_dir.mkdir(exist_ok=True)

            for quote in matched_quotes:
                quote_id = quote.get("quote_id", 0)
                start_time = quote.get("start_time", 0)
                end_time = quote.get("end_time", 0)

                # Add silence offset to get correct position in original video
                adjusted_start = start_time + silence_removed
                adjusted_end = end_time + silence_removed

                # Find matching subtitle file
                subtitle_file = self._find_subtitle_file(subtitle_files, quote_id)
                if not subtitle_file:
                    self.logger.warning(f"No subtitle file found for quote {quote_id}")
                    continue

                self.logger.info(f"🎬 Creating reel {quote_id}...")
                self.logger.debug(f"   Original times: {start_time:.2f}s - {end_time:.2f}s")
                self.logger.debug(f"   Adjusted times: {adjusted_start:.2f}s - {adjusted_end:.2f}s")

                # Create the reel
                reel_path = self._create_vertical_reel(
                    video_path,
                    adjusted_start,
                    adjusted_end,
                    subtitle_file,
                    quote_id,
                    reels_dir
                )

                if reel_path:
                    reel_info = {
                        "quote_id": quote_id,
                        "reel_path": str(reel_path),
                        "duration": end_time - start_time,
                        "resolution": f"{settings.REEL_WIDTH}x{settings.REEL_HEIGHT}",
                        "file_size_mb": reel_path.stat().st_size / (1024 * 1024)
                    }
                    created_reels.append(reel_info)
                    successful_count += 1
                    self.logger.info(f"✅ Created {reel_path.name} ({reel_info['file_size_mb']:.1f}MB)")

            if successful_count == 0:
                self.logger.error("No reels were created")
                return False

            self.logger.info(f"✅ Successfully created {successful_count}/{len(matched_quotes)} reels")

            # Update session data
            reels_update = {
                "created_reels": created_reels,
                "reels_directory": str(reels_dir),
                "creation_stats": {
                    "total_quotes": len(matched_quotes),
                    "successful_reels": successful_count,
                    "failed_reels": len(matched_quotes) - successful_count,
                    "total_size_mb": sum(r.get("file_size_mb", 0) for r in created_reels)
                }
            }

            return self.update_session_data("reels", reels_update)

        except Exception as e:
            self.logger.error(f"Error in reel creation: {str(e)}")
            return False

    def _find_subtitle_file(self, subtitle_files: List[Dict], quote_id: int) -> Optional[str]:
        """Find subtitle file for a specific quote."""
        for sub_file in subtitle_files:
            if sub_file.get("quote_id") == quote_id:
                subtitle_path = sub_file.get("subtitle_file")
                if subtitle_path and Path(subtitle_path).exists():
                    return subtitle_path
        return None

    def _create_vertical_reel(self, video_path: str, start_time: float, end_time: float,
                             subtitle_path: str, quote_id: int, output_dir: Path) -> Optional[Path]:
        """Create a vertical video reel with subtitles and processed audio."""
        try:
            output_filename = f"reel_{quote_id:02d}.mp4"
            output_path = output_dir / output_filename

            # Verify subtitle file exists (should be ASS format from Module 6)
            if not Path(subtitle_path).exists():
                self.logger.error(f"Subtitle file not found: {subtitle_path}")
                return None

            # Create temporary directory for audio processing
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)

                # Step 1: Extract audio segment from video
                self.logger.debug(f"   Extracting audio segment...")
                raw_audio_path = temp_path / f"raw_audio_{quote_id}.wav"

                extract_cmd = [
                    'ffmpeg',
                    '-ss', str(start_time),
                    '-i', str(video_path),
                    '-t', str(end_time - start_time),
                    '-vn',  # No video
                    '-acodec', 'pcm_s16le',
                    '-ar', str(settings.AUDIO_SAMPLE_RATE),
                    '-ac', '2',  # Stereo
                    '-y',
                    str(raw_audio_path)
                ]

                result = subprocess.run(extract_cmd, capture_output=True, text=True)
                if result.returncode != 0 or not raw_audio_path.exists():
                    self.logger.error(f"Failed to extract audio: {result.stderr}")
                    return None

                # Step 2: Process audio using AudioProcessor methods
                self.logger.debug(f"   Processing audio (voice isolation & normalization)...")
                current_audio = str(raw_audio_path)

                # Apply voice isolation
                current_audio = self.audio_processor._apply_voice_isolation(current_audio, temp_path)
                if not current_audio:
                    self.logger.warning("Voice isolation failed, using raw audio")
                    current_audio = str(raw_audio_path)

                # Apply compression if enabled
                if settings.COMPRESSION_ENABLED:
                    compressed_audio = self.audio_processor._apply_compression(current_audio, temp_path)
                    if compressed_audio:
                        current_audio = compressed_audio

                # Apply normalization if enabled
                if settings.NORMALIZATION_ENABLED:
                    normalized_audio = self.audio_processor._apply_normalization(current_audio, temp_path)
                    if normalized_audio:
                        current_audio = normalized_audio

                processed_audio_path = current_audio
                self.logger.debug(f"   Audio processing complete: {Path(processed_audio_path).name}")

                # Step 3: Create video with processed audio
                # First create video-only clip with subtitles
                video_only_path = temp_path / f"video_only_{quote_id}.mp4"

                # Build video filter for vertical crop and scaling
                video_filters = []

                # Smart crop to center on speaker (or simple center crop)
                if settings.SMART_CROP_ENABLED:
                    crop_params = self._detect_speaker_position(video_path, start_time, end_time)
                    if crop_params:
                        self.logger.debug(f"   Using smart crop: {crop_params}")
                        video_filters.append(crop_params)
                    else:
                        self.logger.debug("   Smart crop failed, using center crop")
                        video_filters.append(f"crop=ih*9/16:ih")
                else:
                    video_filters.append(f"crop=ih*9/16:ih")

                # Scale to target resolution
                video_filters.append(f"scale={settings.REEL_WIDTH}:{settings.REEL_HEIGHT}")

                # Add subtitles using ASS file
                escaped_ass_path = str(Path(subtitle_path).absolute()).replace('\\', '/').replace(':', r'\:')
                subtitle_filter = f"ass={escaped_ass_path}"
                video_filters.append(subtitle_filter)

                # Combine all filters
                filter_string = ",".join(video_filters)

                # Create video-only clip
                video_cmd = [
                    'ffmpeg',
                    '-ss', str(start_time),
                    '-i', str(video_path),
                    '-t', str(end_time - start_time),
                    '-vf', filter_string,
                    '-c:v', settings.REEL_CODEC,
                    '-crf', str(settings.REEL_CRF),
                    '-preset', settings.REEL_PRESET,
                    '-an',  # No audio in this pass
                    '-y',
                    str(video_only_path)
                ]

                result = subprocess.run(video_cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
                if result.returncode != 0:
                    self.logger.error(f"Video creation failed: {result.stderr}")
                    return None

                # Step 4: Combine processed audio with video
                self.logger.debug(f"   Combining processed audio with video...")
                combine_cmd = [
                    'ffmpeg',
                    '-i', str(video_only_path),
                    '-i', str(processed_audio_path),
                    '-c:v', 'copy',  # Copy video stream
                    '-c:a', 'aac',
                    '-b:a', '128k',
                    '-shortest',  # Match shortest stream
                    '-movflags', '+faststart',
                    '-y',
                    str(output_path)
                ]

                start = time.time()
                result = subprocess.run(combine_cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
                elapsed = time.time() - start

                if result.returncode == 0:
                    self.logger.info(f"  Processed in {elapsed:.1f}s")
                    return output_path
                else:
                    self.logger.error(f"FFmpeg combine error: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("Video processing timed out")
            return None
        except Exception as e:
            self.logger.error(f"Error creating reel: {e}")
            return None

    def _detect_speaker_position(self, video_path: str, start_time: float, end_time: float) -> Optional[str]:
        """
        Detect speaker position using face detection to center crop on the speaker's face.
        Falls back to center crop if face detection fails.
        """
        try:
            import tempfile
            import cv2
            import numpy as np

            # Get video dimensions
            probe_cmd = [
                'ffprobe',
                '-v', 'error',
                '-select_streams', 'v:0',
                '-show_entries', 'stream=width,height',
                '-of', 'json',
                video_path
            ]

            probe_result = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=10)
            if probe_result.returncode != 0:
                return None

            probe_data = json.loads(probe_result.stdout)
            video_width = probe_data['streams'][0]['width']
            video_height = probe_data['streams'][0]['height']

            # Calculate 9:16 crop dimensions
            crop_height = video_height
            crop_width = int(crop_height * 9 / 16)
            crop_y = 0

            self.logger.debug(f"Video: {video_width}x{video_height}, Crop: {crop_width}x{crop_height}")

            # Sample frames for face detection
            duration = end_time - start_time
            sample_percentages = [0.3, 0.5, 0.7]  # Sample at 30%, 50%, 70%

            detected_face_centers = []

            with tempfile.TemporaryDirectory() as temp_dir:
                for i, pct in enumerate(sample_percentages):
                    sample_time = start_time + (duration * pct)
                    frame_path = f"{temp_dir}/frame_{i}.jpg"

                    # Extract frame using FFmpeg
                    extract_cmd = [
                        'ffmpeg',
                        '-ss', str(sample_time),
                        '-i', str(video_path),
                        '-frames:v', '1',
                        '-q:v', '2',
                        '-y',
                        frame_path
                    ]

                    result = subprocess.run(extract_cmd, capture_output=True, timeout=10)

                    if result.returncode != 0:
                        continue

                    # Detect faces in the frame using OpenCV
                    face_x = self._detect_face_in_image(frame_path)
                    if face_x is not None:
                        detected_face_centers.append(face_x)
                        self.logger.debug(f"Face detected at x={face_x} in sample {i+1}")

            # If we detected faces, use the median position
            if detected_face_centers:
                # Use median to avoid outliers
                face_center_x = int(np.median(detected_face_centers))

                # Calculate crop position centered on face
                crop_x = int(face_center_x - (crop_width / 2))

                # Ensure crop stays within bounds
                crop_x = max(0, min(crop_x, video_width - crop_width))

                self.logger.info(f"   Face-centered crop at x={crop_x} (face at {face_center_x})")
                return f"crop={crop_width}:{crop_height}:{crop_x}:{crop_y}"

            # No faces detected
            self.logger.debug("No faces detected in samples")
            return None

        except ImportError:
            self.logger.warning("OpenCV (cv2) not installed - face detection unavailable")
            self.logger.info("Install with: pip install opencv-python")
            return None
        except Exception as e:
            self.logger.debug(f"Face detection error: {e}")
            return None

    def _detect_face_in_image(self, image_path: str) -> Optional[float]:
        """
        Detect face in an image and return the X coordinate of face center.
        Returns None if no face detected.
        """
        try:
            import cv2

            # Load the image
            img = cv2.imread(image_path)
            if img is None:
                return None

            # Convert to grayscale for face detection
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # Load OpenCV's pre-trained face detector (Haar Cascade)
            face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

            # Detect faces
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))

            if len(faces) > 0:
                # If multiple faces, use the largest one (likely the main speaker)
                largest_face = max(faces, key=lambda f: f[2] * f[3])  # width * height
                x, y, w, h = largest_face

                # Return center X coordinate of the face
                face_center_x = x + (w / 2)
                return face_center_x

            return None

        except Exception as e:
            self.logger.debug(f"Error detecting face in image: {e}")
            return None

    def _build_subtitle_style(self) -> str:
        """Build FFmpeg subtitle style string from settings."""
        styles = []

        # Font and size
        styles.append(f"FontName={settings.SUBTITLE_FONT}")
        styles.append(f"FontSize={settings.SUBTITLE_FONT_SIZE}")

        # Bold
        if settings.SUBTITLE_BOLD:
            styles.append("Bold=1")

        # Colors (FFmpeg uses &HBBGGRR& format for ASS subtitles)
        # Convert color names to hex
        primary_color = self._color_to_ass(settings.SUBTITLE_FONT_COLOR)
        outline_color = self._color_to_ass(settings.SUBTITLE_OUTLINE_COLOR)

        styles.append(f"PrimaryColour={primary_color}")
        styles.append(f"OutlineColour={outline_color}")
        styles.append(f"Outline={settings.SUBTITLE_OUTLINE_WIDTH}")

        # Background box
        if settings.SUBTITLE_BACKGROUND_ENABLED:
            back_color = self._color_to_ass(settings.SUBTITLE_BACKGROUND_COLOR)
            # ASS uses alpha in hex (00=opaque, FF=transparent)
            alpha = int((1 - settings.SUBTITLE_BACKGROUND_OPACITY) * 255)
            styles.append(f"BackColour={back_color}")
            styles.append("BorderStyle=4")  # Box background
        else:
            styles.append("BorderStyle=1")  # Outline only

        # Alignment
        styles.append(f"Alignment={settings.SUBTITLE_ALIGNMENT}")

        # Position
        styles.append(f"MarginV={settings.SUBTITLE_MARGIN_V}")

        return ",".join(styles)

    def _color_to_ass(self, color: str) -> str:
        """Convert color name or hex to ASS subtitle format (&HBBGGRR&)."""
        color_map = {
            'white': '&HFFFFFF&',
            'black': '&H000000&',
            'red': '&H0000FF&',
            'green': '&H00FF00&',
            'blue': '&HFF0000&',
            'yellow': '&H00FFFF&',
            'cyan': '&HFFFF00&',
            'magenta': '&HFF00FF&',
        }

        # Check if it's a named color
        color_lower = color.lower()
        if color_lower in color_map:
            return color_map[color_lower]

        # If it starts with #, convert hex
        if color.startswith('#'):
            # Remove #
            hex_color = color[1:]
            # If it's RGB format (#RRGGBB), convert to BGR for ASS
            if len(hex_color) == 6:
                r = hex_color[0:2]
                g = hex_color[2:4]
                b = hex_color[4:6]
                return f"&H{b}{g}{r}&"

        # Default to white if unknown
        return '&HFFFFFF&'

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        youtube_data = self.get_session_data("youtube")
        quotes_data = self.get_session_data("quotes")

        return {
            "source_video": Path(youtube_data.get("downloaded_path", "")).name,
            "matched_quotes": len(quotes_data.get("matched_quotes", [])),
            "resolution": f"{settings.REEL_WIDTH}x{settings.REEL_HEIGHT}",
            "subtitle_style": f"{settings.SUBTITLE_FONT} {settings.SUBTITLE_FONT_SIZE}pt"
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        reels_data = self.get_session_data("reels")
        created_reels = reels_data.get("created_reels", [])
        stats = reels_data.get("creation_stats", {})

        return {
            "reels_created": stats.get("successful_reels", 0),
            "total_size": f"{stats.get('total_size_mb', 0):.1f}MB",
            "reels_directory": Path(reels_data.get("reels_directory", "")).name if reels_data.get("reels_directory") else ""
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> ReelCreator:
    """Create Reel Creator module instance."""
    return ReelCreator(json_path, session_dir)

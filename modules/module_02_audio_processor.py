"""
Module 02: Audio Processor

Extracts audio from video and applies professional processing pipeline:
1. Extract WAV from video file
2. Apply voice isolation using Swift script
3. Dynamic compression
4. Two-pass loudness normalization
5. Leading silence removal (optional)
"""

import subprocess
import time
import json
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List

from .base_module import BaseModule
from config import settings

class AudioProcessor(BaseModule):
    """Processes audio with professional quality pipeline."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)
        self.silence_adjustment = 0.0  # Track time removed for timestamp adjustment
        self.temp_files = []  # Track temporary files for cleanup

    def check_prerequisites(self) -> bool:
        """Check if required tools are available."""
        # Check ffmpeg
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True, timeout=10)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            self.logger.error("ffmpeg not found. Please install ffmpeg")
            return False

        # Check Swift script exists
        if not settings.VOICE_ISOLATION_SCRIPT.exists():
            self.logger.warning(f"Voice isolation script not found: {settings.VOICE_ISOLATION_SCRIPT}")
            self.logger.warning("Voice isolation will be skipped")

        return True

    def run(self) -> bool:
        """
        Run the audio processing pipeline.

        Returns:
            True if processing successful
        """
        # Get input video file from session data
        youtube_data = self.get_session_data("youtube")
        video_path = youtube_data.get("downloaded_path")

        if not video_path or not self.validate_file_exists(video_path, "video file"):
            self.logger.error("No video file found in session data")
            return False

        try:
            # Create temporary directory for intermediate files
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)

                # Step 1: Extract WAV audio from video
                self.log_progress("Step 1: Extracting WAV audio from video...")
                current_audio = self._extract_audio_from_video(video_path, temp_path)
                if not current_audio:
                    return False

                # Step 2: Apply voice isolation
                self.log_progress("Step 2: Applying voice isolation...")
                current_audio = self._apply_voice_isolation(current_audio, temp_path)
                if not current_audio:
                    return False

                # Step 3: Apply dynamic compression (if enabled)
                if settings.COMPRESSION_ENABLED:
                    self.log_progress("Step 3: Applying dynamic compression...")
                    current_audio = self._apply_compression(current_audio, temp_path)
                    if not current_audio:
                        return False
                else:
                    self.log_progress("Step 3: Skipping compression (disabled)")

                # Step 4: Apply loudness normalization (if enabled)
                if settings.NORMALIZATION_ENABLED:
                    self.log_progress("Step 4: Normalizing loudness...")
                    current_audio = self._apply_normalization(current_audio, temp_path)
                    if not current_audio:
                        return False
                else:
                    self.log_progress("Step 4: Skipping normalization (disabled)")

                # Step 5: Remove leading silence (optional)
                if settings.REMOVE_LEADING_SILENCE:
                    self.log_progress("Step 5: Removing leading silence...")
                    current_audio, time_removed = self._remove_leading_silence(current_audio, temp_path)
                    if not current_audio:
                        return False
                    self.silence_adjustment = time_removed
                else:
                    self.log_progress("Step 5: Skipping silence removal")

                # Step 6: Save final processed audio to session directory
                final_audio_name = f"{Path(video_path).stem}_processed_audio.wav"
                final_path = self.create_output_path(final_audio_name)

                # Copy final result to session directory
                subprocess.run(['cp', str(current_audio), str(final_path)], check=True)

                self.logger.info(f"✅ Final audio saved: {final_path.name}")

            # Calculate processing stats
            processing_stats = self._get_processing_stats(str(final_path))

            # Update session data with only the final file
            audio_update = {
                "final_processed_path": str(final_path),
                "processing_stats": processing_stats
            }

            # If debugging is enabled, also save intermediate file paths
            if settings.KEEP_INTERMEDIATE_AUDIO:
                audio_update.update({
                    "raw_wav_path": "temp (cleaned up)",
                    "voice_isolated_path": "temp (cleaned up)",
                    "compressed_path": "temp (cleaned up)",
                    "normalized_path": "temp (cleaned up)"
                })

            return self.update_session_data("audio", audio_update)

        except Exception as e:
            self.logger.error(f"Error in audio processing pipeline: {str(e)}")
            return False

    def _extract_audio_from_video(self, video_path: str, temp_dir: Path) -> Optional[str]:
        """Extract WAV audio from video file to temporary directory."""
        try:
            video_file = Path(video_path)
            output_path = temp_dir / f"{video_file.stem}_raw_audio.wav"

            self.logger.info(f"🎵 Extracting audio from: {video_file.name}")

            cmd = [
                'ffmpeg',
                '-i', str(video_path),
                '-vn',  # No video
                '-acodec', 'pcm_s16le',  # 16-bit PCM
                '-ar', str(settings.AUDIO_SAMPLE_RATE),  # Sample rate
                '-ac', '2',  # Stereo
                '-y',  # Overwrite output
                str(output_path)
            ]

            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode == 0:
                self.logger.info(f"✅ Audio extracted in {elapsed:.1f}s")
                return str(output_path)
            else:
                self.logger.error(f"Audio extraction failed: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("Audio extraction timed out")
            return None
        except Exception as e:
            self.logger.error(f"Error extracting audio: {e}")
            return None

    def _apply_voice_isolation(self, input_path: str, temp_dir: Path) -> Optional[str]:
        """Apply voice isolation using Swift script."""
        try:
            input_file = Path(input_path)
            output_path = temp_dir / f"{input_file.stem}_isolated.wav"

            # Check if Swift script exists
            if not settings.VOICE_ISOLATION_SCRIPT.exists():
                self.logger.warning("Swift voice isolation script not found, skipping isolation")
                return str(input_path)  # Return input path unchanged

            self.logger.info(f"🎤 Applying voice isolation...")

            # Build Swift command
            cmd = ['swift', str(settings.VOICE_ISOLATION_SCRIPT), str(input_path), str(output_path)]

            # Add mono flag if configured
            if settings.VOICE_ISOLATION_MONO:
                cmd.append('--mono')

            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode == 0:
                # Parse processing speed from output if available
                duration = self._get_audio_duration(str(input_path))
                if duration > 0:
                    speed_factor = duration / elapsed
                    self.logger.info(f"✅ Voice isolation completed in {elapsed:.1f}s ({speed_factor:.1f}x realtime)")
                else:
                    self.logger.info(f"✅ Voice isolation completed in {elapsed:.1f}s")

                return str(output_path)
            else:
                self.logger.error(f"Voice isolation failed: {result.stderr}")
                # Fallback: return input path
                self.logger.warning("Using fallback: skipping voice isolation")
                return str(input_path)

        except subprocess.TimeoutExpired:
            self.logger.error("Voice isolation timed out")
            return str(input_path)  # Fallback to input
        except Exception as e:
            self.logger.error(f"Error in voice isolation: {e}")
            return str(input_path)  # Fallback to input

    def _apply_compression(self, input_path: str, temp_dir: Path) -> Optional[str]:
        """Apply dynamic compression using configurable settings."""
        try:
            input_file = Path(input_path)
            output_path = temp_dir / f"{input_file.stem}_compressed.wav"

            self.logger.info(f"🔧 Applying compression...")

            # Build compression filter from config settings
            compression_filter = self._build_compression_filter()

            # Add optional EQ if enabled
            audio_filters = [compression_filter]
            if settings.EQ_ENABLED:
                eq_filter = self._build_eq_filter()
                audio_filters.append(eq_filter)

            filter_chain = ','.join(audio_filters)

            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-af', filter_chain,
                '-y',
                str(output_path)
            ]

            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode == 0:
                self.logger.info(f"✅ Compression applied in {elapsed:.1f}s ({settings.COMPRESSION_RATIO})")
                if settings.EQ_ENABLED:
                    self.logger.info(f"   EQ: High-pass {settings.HIGH_PASS_FREQUENCY}Hz, Low-pass {settings.LOW_PASS_FREQUENCY}Hz")
                return str(output_path)
            else:
                self.logger.error(f"Compression failed: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("Compression timed out")
            return None
        except Exception as e:
            self.logger.error(f"Error in compression: {e}")
            return None

    def _build_compression_filter(self) -> str:
        """Build FFmpeg compand filter from config settings."""
        # Extract ratio numbers for compand filter
        ratio_parts = settings.COMPRESSION_RATIO.split(':')
        if len(ratio_parts) == 2:
            ratio_num = float(ratio_parts[0])
            ratio_den = float(ratio_parts[1])
            # For compand, we need the slope which is (ratio-1)/ratio
            # But we'll use the points format which is more flexible

        # Build compand points - this creates the compression curve
        threshold = settings.COMPRESSION_THRESHOLD
        knee = settings.COMPRESSION_KNEE

        # Create compression points: input_level/output_level
        points = [
            f"{threshold-knee-20}/{threshold-knee-20}",  # Below threshold - no compression
            f"{threshold-knee}/{threshold-knee}",        # Knee start
            f"{threshold}/{threshold}",                  # Threshold point
            f"{threshold+20}/{threshold + (20/float(ratio_parts[0]))}",  # Compressed region
            f"0/0"  # Maximum level
        ]

        compand_filter = (
            f"compand="
            f"attacks={settings.COMPRESSION_ATTACK}:"
            f"decays={settings.COMPRESSION_DECAY}:"
            f"points={'|'.join(points)}:"
            f"soft-knee={settings.COMPRESSION_KNEE}:"
            f"gain={settings.COMPRESSION_MAKEUP_GAIN}:"
            f"volume=0:"
            f"delay={settings.COMPRESSION_DELAY}"
        )

        return compand_filter

    def _build_eq_filter(self) -> str:
        """Build EQ filter from config settings."""
        eq_filters = []

        # High-pass filter to remove low rumble
        if settings.HIGH_PASS_FREQUENCY > 0:
            eq_filters.append(f"highpass=f={settings.HIGH_PASS_FREQUENCY}")

        # Low-pass filter to remove high noise
        if settings.LOW_PASS_FREQUENCY < 20000:
            eq_filters.append(f"lowpass=f={settings.LOW_PASS_FREQUENCY}")

        return ','.join(eq_filters) if eq_filters else ""

    def _apply_normalization(self, input_path: str, temp_dir: Path) -> Optional[str]:
        """Apply loudness normalization using configurable settings."""
        try:
            input_file = Path(input_path)
            output_path = temp_dir / f"{input_file.stem}_normalized.wav"

            # Choose normalization method from config
            if settings.NORMALIZATION_METHOD == "two_pass":
                return self._apply_two_pass_normalization(input_path, output_path)
            else:
                return self._apply_single_pass_normalization(input_path, output_path)

        except Exception as e:
            self.logger.error(f"Error in normalization: {e}")
            return None

    def _apply_two_pass_normalization(self, input_path: str, output_path: Path) -> Optional[str]:
        """Apply two-pass loudness normalization with config settings."""
        try:
            self.logger.info("📏 Pass 1: Analyzing audio loudness...")

            # First pass: Measure loudness
            measure_cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-af', f'loudnorm=I={settings.TARGET_LUFS}:LRA={settings.LOUDNESS_RANGE}:TP={settings.TRUE_PEAK}:print_format=json',
                '-f', 'null',
                '-'
            ]

            measure_result = subprocess.run(measure_cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)

            if measure_result.returncode != 0:
                self.logger.warning("Two-pass measurement failed, falling back to single-pass")
                return self._apply_single_pass_normalization(input_path, output_path)

            # Parse measurements from stderr
            measurements = self._parse_loudness_measurements(measure_result.stderr)
            if not measurements:
                self.logger.warning("Could not parse measurements, falling back to single-pass")
                return self._apply_single_pass_normalization(input_path, output_path)

            self.logger.info("📏 Pass 2: Applying precise loudness correction...")

            # Build second pass command with config settings
            linear_param = "true" if settings.NORMALIZATION_LINEAR else "false"
            normalize_cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-af', f'loudnorm=I={settings.TARGET_LUFS}:LRA={settings.LOUDNESS_RANGE}:TP={settings.TRUE_PEAK}:'
                       f'measured_I={measurements["input_i"]}:'
                       f'measured_LRA={measurements["input_lra"]}:'
                       f'measured_TP={measurements["input_tp"]}:'
                       f'measured_thresh={measurements["input_thresh"]}:'
                       f'offset={measurements["target_offset"]}:'
                       f'linear={linear_param}',
                '-y',
                str(output_path)
            ]

            start_time = time.time()
            result = subprocess.run(normalize_cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode == 0:
                input_lufs = float(measurements['input_i'])
                self.logger.info(f"✅ Two-pass normalization completed in {elapsed:.1f}s")
                self.logger.info(f"   Input: {input_lufs:.1f} LUFS → Target: {settings.TARGET_LUFS} LUFS")
                self.logger.info(f"   LRA: {settings.LOUDNESS_RANGE}, True Peak: {settings.TRUE_PEAK} dB")
                return str(output_path)
            else:
                self.logger.error(f"Two-pass normalization failed: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("Two-pass normalization timed out")
            return None
        except Exception as e:
            self.logger.error(f"Error in two-pass normalization: {e}")
            return None

    def _parse_loudness_measurements(self, stderr_output: str) -> Optional[Dict]:
        """Parse loudness measurements from ffmpeg stderr."""
        try:
            import re

            # Find JSON in stderr
            json_match = re.search(r'\{[^{}]*"input_i"[^{}]*\}', stderr_output)
            if not json_match:
                return None

            measurements = json.loads(json_match.group(0))

            # Validate required keys
            required = ['input_i', 'input_lra', 'input_tp', 'input_thresh', 'target_offset']
            if all(key in measurements for key in required):
                return measurements

            return None

        except (json.JSONDecodeError, AttributeError):
            return None

    def _apply_single_pass_normalization(self, input_path: str, output_path: Path) -> Optional[str]:
        """Single-pass normalization with config settings."""
        try:
            self.logger.info("📏 Applying single-pass loudness normalization...")

            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-af', f'loudnorm=I={settings.TARGET_LUFS}:LRA={settings.LOUDNESS_RANGE}:TP={settings.TRUE_PEAK}',
                '-y',
                str(output_path)
            ]

            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode == 0:
                self.logger.info(f"✅ Single-pass normalization completed in {elapsed:.1f}s")
                self.logger.info(f"   Target: {settings.TARGET_LUFS} LUFS, LRA: {settings.LOUDNESS_RANGE}, TP: {settings.TRUE_PEAK} dB")
                return str(output_path)
            else:
                self.logger.error(f"Single-pass normalization failed: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("Single-pass normalization timed out")
            return None
        except Exception as e:
            self.logger.error(f"Error in single-pass normalization: {e}")
            return None

    def _remove_leading_silence(self, input_path: str, temp_dir: Path) -> Tuple[Optional[str], float]:
        """Remove leading silence and return time adjustment."""
        try:
            input_file = Path(input_path)
            output_path = temp_dir / f"{input_file.stem}_final.wav"

            self.logger.info("🔇 Removing leading silence...")

            # Get original duration
            original_duration = self._get_audio_duration(str(input_path))
            if original_duration <= 0:
                self.logger.warning("Could not determine audio duration")
                return str(input_path), 0.0

            # Apply silence removal - only leading silence
            cmd = [
                'ffmpeg',
                '-i', str(input_path),
                '-af', (
                    f'silenceremove='
                    f'start_periods=1:'
                    f'start_duration={settings.SILENCE_MIN_DURATION}:'
                    f'start_threshold={settings.SILENCE_THRESHOLD}:'
                    f'detection=rms'
                ),
                '-y',
                str(output_path)
            ]

            start_time = time.time()
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.PROCESSING_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode == 0:
                new_duration = self._get_audio_duration(str(output_path))
                time_removed = original_duration - new_duration

                self.logger.info(f"✅ Silence removal completed in {elapsed:.1f}s")
                self.logger.info(f"   Original: {original_duration/60:.2f}m → Final: {new_duration/60:.2f}m")

                if time_removed > 0.1:
                    self.logger.info(f"   Removed: {time_removed:.2f}s of leading silence")
                else:
                    self.logger.info(f"   No significant silence found")

                return str(output_path), time_removed
            else:
                self.logger.error(f"Silence removal failed: {result.stderr}")
                return str(input_path), 0.0

        except subprocess.TimeoutExpired:
            self.logger.error("Silence removal timed out")
            return str(input_path), 0.0
        except Exception as e:
            self.logger.error(f"Error in silence removal: {e}")
            return str(input_path), 0.0

    def _get_audio_duration(self, audio_path: str) -> float:
        """Get audio duration in seconds."""
        try:
            cmd = ['ffprobe', '-v', 'quiet', '-show_entries', 'format=duration',
                   '-of', 'csv=p=0', audio_path]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return float(result.stdout.strip())
        except:
            return 0.0

    def _get_processing_stats(self, final_audio_path: str) -> Dict[str, Any]:
        """Get processing statistics."""
        try:
            duration = self._get_audio_duration(final_audio_path)
            file_size = Path(final_audio_path).stat().st_size

            return {
                "duration_seconds": duration,
                "silence_removed": self.silence_adjustment,
                "original_lufs": 0.0,  # Would need to measure original
                "target_lufs": settings.TARGET_LUFS,
                "processing_time": (getattr(self, 'end_time', 0) or 0) - (getattr(self, 'start_time', 0) or 0),
                "file_size_bytes": file_size,
                "file_size_mb": file_size / (1024 * 1024),
                "compression_enabled": settings.COMPRESSION_ENABLED,
                "normalization_enabled": settings.NORMALIZATION_ENABLED,
                "eq_enabled": settings.EQ_ENABLED,
                "normalization_method": settings.NORMALIZATION_METHOD if settings.NORMALIZATION_ENABLED else "disabled"
            }
        except Exception as e:
            self.logger.error(f"Error getting processing stats: {e}")
            return {
                "duration_seconds": 0,
                "silence_removed": self.silence_adjustment,
                "target_lufs": settings.TARGET_LUFS,
                "compression_enabled": settings.COMPRESSION_ENABLED,
                "normalization_enabled": settings.NORMALIZATION_ENABLED,
                "eq_enabled": settings.EQ_ENABLED
            }

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        youtube_data = self.get_session_data("youtube")
        video_path = youtube_data.get("downloaded_path", "Unknown")

        return {
            "video_file": Path(video_path).name if video_path else "Unknown",
            "compression_enabled": settings.COMPRESSION_ENABLED,
            "compression_ratio": settings.COMPRESSION_RATIO if settings.COMPRESSION_ENABLED else "Disabled",
            "normalization_method": settings.NORMALIZATION_METHOD if settings.NORMALIZATION_ENABLED else "Disabled",
            "target_lufs": settings.TARGET_LUFS,
            "eq_enabled": settings.EQ_ENABLED,
            "remove_silence": settings.REMOVE_LEADING_SILENCE
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        audio_data = self.get_session_data("audio")
        final_path = audio_data.get("final_processed_path", "")
        stats = audio_data.get("processing_stats", {})

        return {
            "final_audio_file": Path(final_path).name if final_path else "Unknown",
            "duration": f"{stats.get('duration_seconds', 0)/60:.1f}m",
            "file_size": f"{stats.get('file_size_mb', 0):.1f}MB",
            "silence_removed": f"{stats.get('silence_removed', 0):.1f}s"
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> AudioProcessor:
    """Create Audio Processor module instance."""
    return AudioProcessor(json_path, session_dir)
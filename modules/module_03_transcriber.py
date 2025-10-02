"""
Module 03: Transcriber

Generates word-level transcript with timestamps using whisper.cpp.
Based on your existing transcription approach with whisper.cpp and Metal acceleration.
"""

import subprocess
import json
import time
import re
from pathlib import Path
from typing import Dict, Any, Optional, List

from .base_module import BaseModule
from config import settings

class Transcriber(BaseModule):
    """Transcribes audio using whisper.cpp with word-level timestamps."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)

    def check_prerequisites(self) -> bool:
        """Check if whisper.cpp is available."""
        # Check for whisper-cli command
        try:
            subprocess.run(['whisper-cli', '--help'], capture_output=True, check=True, timeout=10)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
            self.logger.error("whisper-cli not found. Please install whisper.cpp with: brew install whisper-cpp")
            return False

        # Check for model file
        model_path = self._find_whisper_model()
        if not model_path:
            self.logger.error(f"Whisper model '{settings.WHISPER_MODEL}' not found in standard locations")
            self.logger.error(f"Please download model with: whisper-cpp download-ggml-model {settings.WHISPER_MODEL}")
            return False

        return True

    def run(self) -> bool:
        """
        Run transcription on processed audio.

        Returns:
            True if transcription successful
        """
        # Get processed audio file from session data
        audio_data = self.get_session_data("audio")
        audio_path = audio_data.get("final_processed_path")

        if not audio_path or not self.validate_file_exists(audio_path, "processed audio file"):
            self.logger.error("No processed audio file found in session data")
            return False

        try:
            # Run transcription
            self.log_progress("Starting transcription with whisper...")
            transcript = self._transcribe_audio(audio_path)

            if not transcript:
                return False

            # Save transcript file
            transcript_file = self._save_transcript(transcript)
            if not transcript_file:
                return False

            # Update session data
            transcription_update = {
                "full_transcript": transcript["text"],
                "word_level_data": transcript["word_timestamps"],
                "transcript_file_path": str(transcript_file),
                "language": transcript.get("language", settings.WHISPER_LANGUAGE),
                "confidence_score": 0.0,  # whisper.cpp doesn't provide confidence scores
                "word_count": transcript.get("word_count", 0),
                "processing_stats": {
                    "model_used": settings.WHISPER_MODEL,
                    "total_words": len(transcript["word_timestamps"]),
                    "duration_seconds": audio_data.get("processing_stats", {}).get("duration_seconds", 0),
                    "characters": len(transcript["text"]),
                    "processing_method": "whisper.cpp"
                }
            }

            return self.update_session_data("transcription", transcription_update)

        except Exception as e:
            self.logger.error(f"Error in transcription pipeline: {str(e)}")
            return False

    def _transcribe_audio(self, audio_path: str) -> Optional[Dict]:
        """Transcribe audio using whisper.cpp."""
        try:
            # Get audio duration for progress tracking
            duration = self._get_audio_duration(audio_path)

            # Find model path
            model_path = self._find_whisper_model()
            if not model_path:
                self.logger.error("Whisper model not found")
                return None

            # Use whisper.cpp
            return self._transcribe_with_whisper_cpp(audio_path, model_path, duration)

        except Exception as e:
            self.logger.error(f"Transcription error: {e}")
            return None

    def _transcribe_with_whisper_cpp(self, audio_path: str, model_path: Path, duration: float) -> Optional[Dict]:
        """Transcribe using whisper.cpp with your exact approach."""
        try:
            self.logger.info(f"🚀 Using whisper.cpp with Metal GPU acceleration ('{settings.WHISPER_MODEL}' model)...")

            # Prepare temporary JSON output file
            temp_json = self.create_output_path(f"temp_whisper_{int(time.time())}.json")

            # Build whisper.cpp command with your parameters
            cmd = [
                'whisper-cli',
                '-m', str(model_path),
                '-oj',  # JSON output
                '-ojf',  # JSON full output (includes token-level data)
                '-sow',  # Split on word rather than token
                '-ml', '1',  # Maximum segment length = 1 for word-level timestamps
                '-of', str(temp_json).replace('.json', ''),  # Output file prefix
                '-l', settings.WHISPER_LANGUAGE,  # Language
                '-t', '4',  # Threads
                '-pp',  # Print progress
                audio_path  # Audio file path at the end
            ]

            # Add conservative settings for better quality
            cmd.extend([
                '-et', '2.5',  # Entropy threshold (more restrictive to prevent hallucinations)
                '-tp', '0.0',  # Temperature (deterministic output)
                '-bs', '7'     # Beam size (better quality with beam search)
            ])

            self.logger.info(f"⏱️ Audio duration: {duration:.1f}s")

            start_time = time.time()

            # Run whisper.cpp
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.TRANSCRIPTION_TIMEOUT)
            elapsed = time.time() - start_time

            if result.returncode != 0:
                self.logger.error(f"whisper.cpp failed: {result.stderr}")
                # Try to clean up temp file
                if temp_json.exists():
                    temp_json.unlink()
                return None

            # Log completion with speed
            if duration > 0:
                speed_factor = duration / elapsed
                self.logger.info(f"✅ whisper.cpp completed in {elapsed:.1f}s ({speed_factor:.1f}x realtime)")
            else:
                self.logger.info(f"✅ whisper.cpp completed in {elapsed:.1f}s")

            # Read and process the generated JSON file
            if not temp_json.exists():
                self.logger.error(f"Output JSON not found: {temp_json}")
                return None

            whisper_result = self._read_json_with_encoding_fallback(str(temp_json))
            if not whisper_result:
                self.logger.error("Failed to read whisper.cpp output")
                temp_json.unlink(missing_ok=True)
                return None

            # Extract simple transcript format using your method
            simple_result = self._extract_simple_transcript(whisper_result)

            # Clean up temp file
            temp_json.unlink(missing_ok=True)

            # Clean up any extra files that might be created
            txt_file = str(temp_json).replace('.json', '.txt')
            Path(txt_file).unlink(missing_ok=True)

            return simple_result

        except Exception as e:
            self.logger.error(f"whisper.cpp transcription error: {e}")
            return None

    def _extract_simple_transcript(self, whisper_cpp_result: Dict) -> Dict:
        """Extract simple transcript format from whisper.cpp output (your approach)."""
        if 'transcription' not in whisper_cpp_result:
            return whisper_cpp_result

        transcription = whisper_cpp_result['transcription']

        # Extract all text segments with proper spacing
        text_parts = []
        word_timestamps = []

        for segment in transcription:
            segment_text = segment.get('text', '').strip()
            if segment_text and segment_text not in ['[', ']', '>>', 'MUSIC']:
                # Clean escaped quotes from segment text
                clean_segment_text = segment_text.replace('\\"', '"').replace("\\'", "'")
                clean_segment_text = clean_segment_text.replace('\\n', ' ').replace('\\t', ' ').replace('\\r', ' ')

                text_parts.append(clean_segment_text)

                # Use segment-level offsets for word timing
                if 'offsets' in segment:
                    start_ms = segment['offsets'].get('from', 0)
                    end_ms = segment['offsets'].get('to', 0)

                    # Split cleaned segment text into words for word-level timestamps
                    words = clean_segment_text.split()
                    if words:
                        word_duration = (end_ms - start_ms) / len(words)
                        for i, word in enumerate(words):
                            word_start = start_ms + (i * word_duration)
                            word_end = word_start + word_duration

                            word_timestamps.append({
                                'word': word,
                                'start': int(word_start),
                                'end': int(word_end)
                            })

        # Join all text with proper spacing
        full_text = ' '.join(text_parts)

        # Fix common spacing issues
        full_text = self._fix_text_spacing(full_text)

        # Simple output format
        result = {
            'text': full_text,
            'word_timestamps': word_timestamps,
            'language': whisper_cpp_result.get('result', {}).get('language', settings.WHISPER_LANGUAGE),
            'word_count': len(word_timestamps)
        }

        self.logger.info(f"📊 Extracted transcript: {len(full_text):,} characters, {len(word_timestamps):,} word timestamps")

        return result


    def _fix_text_spacing(self, text: str) -> str:
        """Fix common spacing issues in transcribed text (your approach)."""
        # Fix escaped quotes and other escape sequences
        text = text.replace('\\"', '"')
        text = text.replace("\\'", "'")
        text = text.replace('\\n', ' ')
        text = text.replace('\\t', ' ')
        text = text.replace('\\r', ' ')

        # Fix spacing around punctuation
        text = re.sub(r'\s+([,.!?;:])', r'\1', text)  # Remove space before punctuation
        text = re.sub(r'([,.!?;:])\s*', r'\1 ', text)  # Add space after punctuation

        # Fix multiple spaces
        text = re.sub(r'\s+', ' ', text)

        return text.strip()

    def _save_transcript(self, transcript: Dict) -> Optional[Path]:
        """Save transcript to JSON file."""
        try:
            transcript_file = self.create_output_path("transcript.json")

            with open(transcript_file, 'w', encoding='utf-8') as f:
                json.dump(transcript, f, indent=2, ensure_ascii=False)

            self.logger.info(f"📋 Transcript saved: {transcript_file.name}")
            return transcript_file

        except Exception as e:
            self.logger.error(f"Failed to save transcript: {e}")
            return None

    def _find_whisper_model(self) -> Optional[Path]:
        """Find whisper model file in standard locations."""
        model_locations = [
            settings.PROJECT_ROOT.parent / f"ggml-{settings.WHISPER_MODEL}.bin",  # Main project directory
            settings.PROJECT_ROOT / f"ggml-{settings.WHISPER_MODEL}.bin",  # youtube_podcast_processor directory
            Path("models") / f"ggml-{settings.WHISPER_MODEL}.bin",  # Local models directory
            Path.home() / ".cache" / "whisper" / f"ggml-{settings.WHISPER_MODEL}.bin",  # Cache directory
            Path("/opt/homebrew/share/whisper-cpp") / f"ggml-{settings.WHISPER_MODEL}.bin"  # Homebrew location
        ]

        for location in model_locations:
            if location.exists():
                self.logger.debug(f"Found model: {location}")
                return location

        return None


    def _get_audio_duration(self, audio_path: str) -> float:
        """Get audio duration in seconds."""
        try:
            cmd = ['ffprobe', '-v', 'quiet', '-show_entries', 'format=duration',
                   '-of', 'csv=p=0', audio_path]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return float(result.stdout.strip())
        except:
            return 0.0

    def _read_json_with_encoding_fallback(self, json_file: str) -> Optional[Dict]:
        """Read JSON file with multiple encoding fallbacks (your approach)."""
        for encoding in ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']:
            try:
                with open(json_file, 'r', encoding=encoding, errors='replace') as f:
                    return json.load(f)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
        return None

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        audio_data = self.get_session_data("audio")
        final_path = audio_data.get("final_processed_path", "Unknown")
        stats = audio_data.get("processing_stats", {})

        return {
            "audio_file": Path(final_path).name if final_path else "Unknown",
            "audio_duration": f"{stats.get('duration_seconds', 0):.1f}s",
            "whisper_model": settings.WHISPER_MODEL,
            "language": settings.WHISPER_LANGUAGE,
            "word_timestamps": settings.WORD_TIMESTAMPS
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        transcription_data = self.get_session_data("transcription")

        return {
            "transcript_length": f"{len(transcription_data.get('full_transcript', '')):,} chars",
            "word_count": f"{transcription_data.get('word_count', 0):,} words",
            "language": transcription_data.get("language", "Unknown"),
            "transcript_file": Path(transcription_data.get("transcript_file_path", "")).name or "Unknown"
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> Transcriber:
    """Create Transcriber module instance."""
    return Transcriber(json_path, session_dir)
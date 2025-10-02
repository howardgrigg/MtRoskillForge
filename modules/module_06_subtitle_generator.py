"""
Module 06: Subtitle Generator

Generates .ass subtitle files for each matched quote using word-level timing data.
Uses Anthropic API to intelligently break quotes into readable subtitle phrases.
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, List
from anthropic import Anthropic

from .base_module import BaseModule
from config import settings

class SubtitleGenerator(BaseModule):
    """Generates subtitle files for matched quotes with precise timing."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)
        self.client = None

    def check_prerequisites(self) -> bool:
        """Check if Anthropic API key is available."""
        if not settings.ANTHROPIC_API_KEY:
            self.logger.error("ANTHROPIC_API_KEY not found in environment variables")
            return False

        try:
            self.client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize Anthropic client: {e}")
            return False

    def run(self) -> bool:
        """
        Generate subtitle files for all matched quotes.

        Returns:
            True if subtitle generation successful
        """
        # Get matched quotes and transcript data
        quotes_data = self.get_session_data("quotes")
        transcription_data = self.get_session_data("transcription")

        matched_quotes = quotes_data.get("matched_quotes", [])
        word_timestamps = transcription_data.get("word_level_data", [])

        if not matched_quotes:
            self.logger.error("No matched quotes found in session data")
            return False

        if not word_timestamps:
            self.logger.error("No word-level timestamp data found")
            return False

        try:
            self.log_progress(f"Generating subtitles for {len(matched_quotes)} quotes...")

            subtitle_files = []
            successful_count = 0

            for quote in matched_quotes:
                quote_id = quote.get("quote_id", 0)
                quote_text = quote.get("text", "")
                start_time_sec = quote.get("start_time", 0)
                end_time_sec = quote.get("end_time", 0)

                if not quote_text:
                    continue

                # Convert to milliseconds for consistency
                start_time_ms = int(start_time_sec * 1000)
                end_time_ms = int(end_time_sec * 1000)

                self.logger.info(f"📝 Generating subtitles for quote {quote_id}...")

                # Extract words with timing for this quote segment
                segment_words = self._extract_segment_words(
                    word_timestamps, start_time_ms, end_time_ms
                )

                if not segment_words:
                    self.logger.warning(f"No words found for quote {quote_id}")
                    continue

                # Get LLM-generated phrases with precise timing
                phrases = self._get_llm_phrases_with_timing(quote_text, segment_words)

                if not phrases:
                    self.logger.warning(f"No phrases generated for quote {quote_id}")
                    continue

                # Create ASS file directly with styling
                ass_file = self._create_ass_file(phrases, quote_id)

                if ass_file:
                    subtitle_files.append({
                        "quote_id": quote_id,
                        "subtitle_file": str(ass_file),
                        "phrase_count": len(phrases)
                    })
                    successful_count += 1
                    self.logger.info(f"✅ Created {ass_file.name} with {len(phrases)} phrases")

            if successful_count == 0:
                self.logger.error("No subtitle files were created")
                return False

            self.logger.info(f"✅ Successfully created {successful_count}/{len(matched_quotes)} subtitle files")

            # Update session data
            subtitles_update = {
                "subtitle_files": subtitle_files,
                "generation_stats": {
                    "total_quotes": len(matched_quotes),
                    "successful_subtitles": successful_count,
                    "failed_subtitles": len(matched_quotes) - successful_count
                }
            }

            return self.update_session_data("subtitles", subtitles_update)

        except Exception as e:
            self.logger.error(f"Error in subtitle generation: {str(e)}")
            return False

    def _extract_segment_words(self, word_timestamps: List[Dict],
                               start_ms: int, end_ms: int) -> List[Dict]:
        """Extract words with timing for a specific quote segment."""
        segment_words = []

        for word_info in word_timestamps:
            # Word timestamps are in milliseconds
            word_start = word_info.get('start', 0)
            word_end = word_info.get('end', 0)
            word_text = word_info.get('word', '').strip()

            # Include words that fall within the segment
            if word_start >= start_ms and word_end <= end_ms:
                # Make timing relative to segment start (offset to 0)
                relative_start = word_start - start_ms
                relative_end = word_end - start_ms

                segment_words.append({
                    'text': word_text,
                    'start_ms': int(relative_start),
                    'end_ms': int(relative_end)
                })

        return segment_words

    def _get_llm_phrases_with_timing(self, text: str,
                                     words_with_timing: List[Dict]) -> List[Dict]:
        """Use LLM to break text into phrases with precise timing."""
        try:
            # Format word timing data for the LLM
            word_timing_text = ""
            for i, word_data in enumerate(words_with_timing):
                start_ms = int(word_data['start_ms'])
                end_ms = int(word_data['end_ms'])
                word_timing_text += f"{i+1}. \"{word_data['text']}\" ({start_ms}ms-{end_ms}ms)\n"

            prompt = f"""You are creating subtitle phrases for a social media video. I will provide you with the exact transcript text and word-level timing data.

TRANSCRIPT TEXT:
{text}

WORD-LEVEL TIMING DATA:
{word_timing_text}

TASK: Break the transcript into short, readable subtitle phrases suitable for social media videos (Instagram/TikTok/YouTube Shorts). For each phrase you create, provide the exact start and end timecode based on the word timing data.

REQUIREMENTS:
- Use the EXACT same words from the transcript - do not change, add, or remove any words
- Each phrase should be around 10 words long (can be 1 word if that's all said, or up to 15 words for complete thoughts)
- Create complete thoughts when possible - break at natural pauses
- Add proper punctuation and capitalization
- Determine the start time from the first word in the phrase and end time from the last word in the phrase
- Return in this exact JSON format:

{{
  "phrases": [
    {{"text": "First phrase here.", "start_ms": 0, "end_ms": 1500}},
    {{"text": "Second phrase here.", "start_ms": 1500, "end_ms": 3200}}
  ]
}}

IMPORTANT: The start_ms and end_ms must be based on the actual word timing data provided above. Look up the timings for the first and last word of each phrase."""

            # Call Claude API
            self.logger.debug("Calling Claude API for phrase timing...")

            response = self.client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text.strip()
            self.logger.debug(f"LLM response: {response_text[:200]}...")

            # Parse JSON response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if not json_match:
                self.logger.error("No JSON found in LLM response")
                return []

            json_str = json_match.group()
            response_data = json.loads(json_str)

            if 'phrases' not in response_data:
                self.logger.error("No 'phrases' key found in LLM response")
                return []

            phrases = response_data['phrases']

            # Validate timing data
            validated_phrases = []
            for phrase in phrases:
                if all(key in phrase for key in ['text', 'start_ms', 'end_ms']):
                    # Ensure timings are integers
                    phrase['start_ms'] = int(phrase['start_ms'])
                    phrase['end_ms'] = int(phrase['end_ms'])
                    validated_phrases.append(phrase)
                else:
                    self.logger.warning(f"Invalid phrase format: {phrase}")

            return validated_phrases

        except Exception as e:
            self.logger.error(f"Error calling LLM for phrases with timing: {e}")
            return []

    def _create_ass_file(self, phrases: List[Dict], quote_id: int) -> Optional[Path]:
        """Create ASS subtitle file with custom styling from phrases."""
        try:
            ass_filename = f"quote_{quote_id:02d}.ass"
            ass_file = self.create_output_path(ass_filename)

            # Convert colors to ASS format
            primary_color = self._color_to_ass(settings.SUBTITLE_FONT_COLOR)
            outline_color = self._color_to_ass(settings.SUBTITLE_OUTLINE_COLOR)
            back_color = self._color_to_ass(settings.SUBTITLE_BACKGROUND_COLOR)

            # Determine vertical alignment and margin based on position
            if settings.SUBTITLE_POSITION == "top":
                alignment = 8  # Top center
                margin_v = settings.SUBTITLE_MARGIN_V
            elif settings.SUBTITLE_POSITION == "middle":
                alignment = 5  # Middle center
                margin_v = 0
            else:  # bottom
                alignment = 2  # Bottom center
                margin_v = settings.SUBTITLE_MARGIN_V

            # Create ASS header
            ass_content = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {settings.REEL_WIDTH}
PlayResY: {settings.REEL_HEIGHT}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{settings.SUBTITLE_FONT},{settings.SUBTITLE_FONT_SIZE},{primary_color},&H000000FF,{outline_color},{back_color},{1 if settings.SUBTITLE_BOLD else 0},0,0,0,100,100,0,0,{4 if settings.SUBTITLE_BACKGROUND_ENABLED else 1},{settings.SUBTITLE_OUTLINE_WIDTH},0,{alignment},10,10,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

            # Add dialogue lines
            dialogues = []
            for phrase in phrases:
                text = phrase['text'].replace('\n', '\\N')  # ASS uses \N for line breaks
                start_time = self._format_ass_timestamp(phrase['start_ms'])
                end_time = self._format_ass_timestamp(phrase['end_ms'])
                dialogues.append(f"Dialogue: 0,{start_time},{end_time},Default,,0,0,0,,{text}")

            ass_content += '\n'.join(dialogues)

            # Write to file
            with open(ass_file, 'w', encoding='utf-8') as f:
                f.write(ass_content)

            return ass_file

        except Exception as e:
            self.logger.error(f"Error creating ASS file: {e}")
            return None

    def _format_ass_timestamp(self, milliseconds: int) -> str:
        """Format milliseconds as ASS timestamp (H:MM:SS.cc)."""
        hours = milliseconds // 3600000
        milliseconds %= 3600000
        minutes = milliseconds // 60000
        milliseconds %= 60000
        seconds = milliseconds // 1000
        centiseconds = (milliseconds % 1000) // 10

        return f"{hours}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"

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
        quotes_data = self.get_session_data("quotes")
        matched_quotes = quotes_data.get("matched_quotes", [])

        return {
            "matched_quotes": len(matched_quotes),
            "model_used": settings.ANTHROPIC_MODEL
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        subtitles_data = self.get_session_data("subtitles")
        subtitle_files = subtitles_data.get("subtitle_files", [])
        stats = subtitles_data.get("generation_stats", {})

        return {
            "subtitle_files_created": stats.get("successful_subtitles", 0),
            "total_phrases": sum(s.get("phrase_count", 0) for s in subtitle_files)
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> SubtitleGenerator:
    """Create Subtitle Generator module instance."""
    return SubtitleGenerator(json_path, session_dir)

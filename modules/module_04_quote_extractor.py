"""
Module 04: Quote Extractor

Extracts social media suitable quotes from sermon transcript using Anthropic API.
"""

import json
from typing import Dict, Any, Optional, List
from anthropic import Anthropic

from .base_module import BaseModule
from config import settings

class QuoteExtractor(BaseModule):
    """Extracts engaging quotes for social media from transcript."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)
        self.client = None

    def check_prerequisites(self) -> bool:
        """Check if Anthropic API key is available."""
        if not settings.ANTHROPIC_API_KEY:
            self.logger.error("ANTHROPIC_API_KEY not found in environment variables")
            self.logger.error("Please set: export ANTHROPIC_API_KEY='your-api-key'")
            return False

        try:
            self.client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize Anthropic client: {e}")
            return False

    def run(self) -> bool:
        """
        Extract quotes from transcript.

        Returns:
            True if extraction successful
        """
        # Get transcript from session data
        transcription_data = self.get_session_data("transcription")
        full_transcript = transcription_data.get("full_transcript", "")

        if not full_transcript or len(full_transcript) < 100:
            self.logger.error("No valid transcript found in session data")
            return False

        try:
            # Extract quotes using Claude
            self.log_progress("Extracting social media quotes using Claude...")
            quotes = self._extract_quotes(full_transcript)

            if not quotes:
                self.logger.error("No quotes extracted")
                return False

            # Validate quotes
            valid_quotes = self._validate_quotes(quotes)
            if not valid_quotes:
                self.logger.error("No valid quotes after validation")
                return False

            self.logger.info(f"✅ Extracted {len(valid_quotes)} valid quotes")

            # Save quotes to file
            quotes_file = self._save_quotes(valid_quotes)

            # Update session data
            quotes_update = {
                "extracted_quotes": valid_quotes,
                "quotes_file_path": str(quotes_file) if quotes_file else "",
                "extraction_stats": {
                    "total_quotes": len(valid_quotes),
                    "model_used": settings.ANTHROPIC_MODEL,
                    "transcript_length": len(full_transcript)
                }
            }

            return self.update_session_data("quotes", quotes_update)

        except Exception as e:
            self.logger.error(f"Error in quote extraction: {str(e)}")
            return False

    def _extract_quotes(self, transcript: str) -> List[Dict[str, Any]]:
        """Extract quotes using Anthropic API."""
        try:
            prompt = self._build_extraction_prompt(transcript)

            self.logger.info(f"🤖 Calling Claude API ({settings.ANTHROPIC_MODEL})...")

            response = self.client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=settings.MAX_TOKENS,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            # Parse response
            response_text = response.content[0].text

            # Extract JSON from response
            quotes = self._parse_quotes_response(response_text)

            self.logger.info(f"📝 Claude returned {len(quotes)} quotes")

            return quotes

        except Exception as e:
            self.logger.error(f"API call failed: {e}")
            return []

    def _build_extraction_prompt(self, transcript: str) -> str:
        """Build the prompt for quote extraction."""
        return f"""Analyze this sermon transcript and extract exactly {settings.NUM_QUOTES} SOCIAL CLIPS for Instagram/TikTok/YouTube Shorts.

CRITICAL REQUIREMENTS FOR EACH CLIP:
✅ Each clip must be a CONTINUOUS, UNINTERRUPTED segment from the transcript
✅ NO SKIPPING or combining separate parts - select one flowing passage per clip
✅ The sections should be exact copies of consecutive transcript text
✅ Copy the text EXACTLY as it appears consecutively in the transcript - don't skip sentences or paragraphs in the middle

CONTENT CRITERIA:
- Use social media knowledge to select the most compelling continuous segments
- Similar themes to the topic being preached
- Focus should be on God and Jesus, not the church or the preacher
- 15-30 seconds when spoken (roughly 50-100 words in one continuous block)
- Self-contained thoughts that make sense alone within that continuous segment
- Inspiring, challenging, or thought-provoking complete thoughts
- Good mix of biblical truth and practical application
- Avoid inside references or context-dependent statements

EXAMPLE OF CORRECT CONTINUOUS CLIP:
✅ GOOD: "Unity isn't something that we need to manufacture. Unity is not a human achievement. Unity is actually a gift. Something that the Spirit has already given and created amongst us through Jesus. But that unity, it takes effort to keep."

❌ BAD: "Unity isn't something that we need to manufacture... Unity is actually a gift... But that unity, it takes effort to keep." (This skips text in between - NOT ALLOWED)

Return your response as a JSON array with this exact format:
[
  {{
    "quote_number": 1,
    "text": "The exact continuous quote text from the sermon - word for word, no skipping",
    "estimated_duration_seconds": 20,
    "reason": "Brief explanation of why this continuous segment works for social media"
  }}
]

IMPORTANT: Return ONLY the JSON array, no other text or explanation.

Transcript:
{transcript}"""

    def _parse_quotes_response(self, response_text: str) -> List[Dict[str, Any]]:
        """Parse quotes from Claude's response."""
        try:
            # Try to extract JSON from response
            import re

            # Look for JSON array in the response
            json_match = re.search(r'\[\s*\{.*?\}\s*\]', response_text, re.DOTALL)

            if json_match:
                quotes_json = json_match.group(0)
                quotes = json.loads(quotes_json)
                return quotes
            else:
                # Fallback: try parsing entire response as JSON
                quotes = json.loads(response_text)
                return quotes

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse JSON response: {e}")
            self.logger.debug(f"Response was: {response_text[:500]}")
            return []

    def _validate_quotes(self, quotes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validate and filter quotes."""
        valid_quotes = []

        for quote in quotes:
            # Check required fields
            if not isinstance(quote, dict):
                continue

            text = quote.get("text", "").strip()
            if not text:
                continue

            # Estimate word count and duration
            word_count = len(text.split())
            estimated_duration = quote.get("estimated_duration_seconds", word_count / 4)  # ~4 words/sec

            # Validate duration
            if estimated_duration < settings.QUOTE_MIN_LENGTH or estimated_duration > settings.QUOTE_MAX_LENGTH:
                self.logger.debug(f"Quote duration {estimated_duration}s outside range, skipping")
                continue

            # Normalize quote structure
            normalized_quote = {
                "quote_number": quote.get("quote_number", len(valid_quotes) + 1),
                "text": text,
                "estimated_duration_seconds": estimated_duration,
                "word_count": word_count,
                "reason": quote.get("reason", "")
            }

            valid_quotes.append(normalized_quote)

        return valid_quotes

    def _save_quotes(self, quotes: List[Dict[str, Any]]) -> Optional[Any]:
        """Save quotes to JSON file."""
        try:
            quotes_file = self.create_output_path("extracted_quotes.json")

            with open(quotes_file, 'w', encoding='utf-8') as f:
                json.dump(quotes, f, indent=2, ensure_ascii=False)

            self.logger.info(f"💾 Quotes saved: {quotes_file.name}")
            return quotes_file

        except Exception as e:
            self.logger.error(f"Failed to save quotes: {e}")
            return None

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        transcription_data = self.get_session_data("transcription")
        transcript = transcription_data.get("full_transcript", "")

        return {
            "transcript_length": f"{len(transcript):,} chars",
            "word_count": f"{transcription_data.get('word_count', 0):,} words",
            "num_quotes_requested": settings.NUM_QUOTES,
            "duration_range": f"{settings.QUOTE_MIN_LENGTH}-{settings.QUOTE_MAX_LENGTH}s"
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        quotes_data = self.get_session_data("quotes")
        extracted_quotes = quotes_data.get("extracted_quotes", [])

        if extracted_quotes:
            avg_duration = sum(q.get("estimated_duration_seconds", 0) for q in extracted_quotes) / len(extracted_quotes)
            return {
                "total_quotes": len(extracted_quotes),
                "avg_duration": f"{avg_duration:.1f}s",
                "model_used": quotes_data.get("extraction_stats", {}).get("model_used", "Unknown")
            }
        else:
            return {"total_quotes": 0}

# Module factory function
def create_module(json_path: str, session_dir: str) -> QuoteExtractor:
    """Create Quote Extractor module instance."""
    return QuoteExtractor(json_path, session_dir)

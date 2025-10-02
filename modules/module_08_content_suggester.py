"""
Module 08: Content Suggester

Generates sermon titles and YouTube descriptions using Anthropic API.
Analyzes transcript to create compelling, SEO-friendly content for uploads.
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, Optional, List
from anthropic import Anthropic

from .base_module import BaseModule
from config import settings

class ContentSuggester(BaseModule):
    """Generates content suggestions for sermon uploads."""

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
        Generate content suggestions from transcript.

        Returns:
            True if generation successful
        """
        # Get transcript from session data
        transcription_data = self.get_session_data("transcription")
        youtube_data = self.get_session_data("youtube")

        full_transcript = transcription_data.get("full_transcript", "")
        video_title = youtube_data.get("title", "")
        video_description = youtube_data.get("description", "")
        upload_date = youtube_data.get("upload_date", "")

        if not full_transcript or len(full_transcript) < 100:
            self.logger.error("No valid transcript found in session data")
            return False

        try:
            # Extract metadata from YouTube info
            self.log_progress("Extracting metadata from YouTube info...")
            metadata = self._extract_metadata(video_title, video_description, upload_date, full_transcript)

            if metadata:
                self.logger.info(f"✅ Extracted metadata - Preacher: {metadata.get('preacher', 'Unknown')}, "
                               f"Date: {metadata.get('date', 'Unknown')}, "
                               f"Bible Reading: {metadata.get('bible_reading', 'Unknown')}")

            self.log_progress("Generating sermon titles using Claude...")

            # Generate sermon titles
            titles = self._generate_sermon_titles(full_transcript, video_title)
            if not titles:
                self.logger.error("Failed to generate sermon titles")
                return False

            self.logger.info(f"✅ Generated {len(titles)} sermon title suggestions")

            self.log_progress("Generating YouTube descriptions using Claude...")

            # Generate YouTube descriptions
            descriptions = self._generate_youtube_descriptions(full_transcript, video_title)
            if not descriptions:
                self.logger.error("Failed to generate descriptions")
                return False

            self.logger.info(f"✅ Generated {len(descriptions)} description options")

            # Save suggestions to file
            suggestions_file = self._save_suggestions(titles, descriptions, metadata)

            # Update session data
            content_update = {
                "sermon_titles": titles,
                "youtube_descriptions": descriptions,
                "extracted_metadata": metadata or {},
                "suggestions_file": str(suggestions_file) if suggestions_file else "",
                "generation_stats": {
                    "titles_generated": len(titles),
                    "descriptions_generated": len(descriptions),
                    "metadata_extracted": bool(metadata),
                    "model_used": settings.ANTHROPIC_MODEL
                }
            }

            return self.update_session_data("content_suggestions", content_update)

        except Exception as e:
            self.logger.error(f"Error in content suggestion: {str(e)}")
            return False

    def _extract_metadata(self, video_title: str, video_description: str, upload_date: str, transcript: str) -> Optional[Dict[str, str]]:
        """Extract preacher name, date, and bible reading from YouTube metadata."""
        try:
            prompt = f"""Analyze the YouTube video metadata and extract the following information about this sermon:

YOUTUBE VIDEO TITLE: {video_title}

YOUTUBE VIDEO DESCRIPTION:
{video_description}

UPLOAD DATE: {upload_date}

TRANSCRIPT EXCERPT (first 500 words):
{' '.join(transcript.split()[:500])}

Please extract:
1. PREACHER NAME: The name of the person preaching (first name and last name)
2. SERMON DATE: The date the sermon was given (format: YYYY-MM-DD)
3. BIBLE READING: The Bible passage(s) referenced (e.g., "1 Samuel 1-3", "Matthew 5:1-12")

If you cannot determine any field with confidence, use null for that field.

Return your response as a JSON object with this exact format:
{{
  "preacher": "First Last",
  "date": "YYYY-MM-DD",
  "bible_reading": "Book Chapter:Verse-Verse"
}}

IMPORTANT: Return ONLY the JSON object, no other text."""

            self.logger.debug("Calling Claude API for metadata extraction...")

            response = self.client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=1000,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text.strip()
            self.logger.debug(f"Claude metadata response: {response_text[:200]}...")

            # Parse JSON response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if not json_match:
                self.logger.warning("No JSON found in metadata extraction response")
                return None

            json_str = json_match.group()
            metadata = json.loads(json_str)

            # Clean up null values
            cleaned_metadata = {}
            if metadata.get("preacher") and metadata["preacher"] != "null":
                cleaned_metadata["preacher"] = metadata["preacher"]
            if metadata.get("date") and metadata["date"] != "null":
                cleaned_metadata["date"] = metadata["date"]
            if metadata.get("bible_reading") and metadata["bible_reading"] != "null":
                cleaned_metadata["bible_reading"] = metadata["bible_reading"]

            return cleaned_metadata if cleaned_metadata else None

        except Exception as e:
            self.logger.warning(f"Error extracting metadata: {e}")
            return None

    def _generate_sermon_titles(self, transcript: str, original_title: str = "") -> List[str]:
        """Generate sermon title suggestions using Claude."""
        try:
            prompt = f"""Analyze this sermon transcript and generate exactly 10 compelling sermon title suggestions.

TITLE REQUIREMENTS:
- Each should be 3 to 5 words long
- Capture the main theme/message from the transcript
- Focus should be on God and Jesus, not the church or the preacher
- Use similar themes as the topic being preached
- Mix of different styles (declarative, questions, biblical phrases)
- Make them engaging and SEO-friendly for YouTube

TRANSCRIPT:
{transcript}

{"ORIGINAL VIDEO TITLE (for reference): " + original_title if original_title else ""}

Return your response as a JSON object with this exact format:
{{
  "titles": [
    "First Title Here",
    "Second Title Here",
    "Third Title Here"
  ]
}}

IMPORTANT: Return ONLY the JSON object, no other text."""

            self.logger.debug("Calling Claude API for titles...")

            response = self.client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text.strip()
            self.logger.debug(f"Claude response: {response_text[:200]}...")

            # Parse JSON response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if not json_match:
                self.logger.error("No JSON found in response")
                return []

            json_str = json_match.group()
            response_data = json.loads(json_str)

            if 'titles' not in response_data:
                self.logger.error("No 'titles' key in response")
                return []

            titles = response_data['titles']
            return [t.strip() for t in titles if t.strip()]

        except Exception as e:
            self.logger.error(f"Error generating titles: {e}")
            return []

    def _generate_youtube_descriptions(self, transcript: str, video_title: str = "") -> List[str]:
        """Generate YouTube description suggestions using Claude."""
        try:
            prompt = f"""Based on this sermon transcript, generate exactly 3 different YouTube description options.

DESCRIPTION REQUIREMENTS:
- Be conversational and approachable in tone, try to use the same tone and language style as the person doing the sermon
- Frame theological concepts in question form when possible
- Use some theological terms if they appear in the sermon, but keep language mostly accessible
- Avoid assuming prior biblical knowledge
- Use language that invites curiosity rather than stating conclusions
- Be about 40-50 words
- Focus primarily on the biblical text while incorporating applications mentioned in the sermon (never invent applications)
- Use inclusive language (we, us, our) rather than directive language
- Avoid imperatives and commands to the viewer
- Present ideas as explorations rather than instructions
- Keep a Christ-centered focus reflecting reformed evangelical theology
- Include scripture references where appropriate
- Don't address people directly - just talk about the sermon
- If you refer to anyone, just use their first name and no title such as 'pastor'
- Only use theological positions and applications that are explicitly stated in the sermon transcript

TRANSCRIPT:
{transcript}

{"VIDEO TITLE (for reference): " + video_title if video_title else ""}

Return your response as a JSON object with this exact format:
{{
  "descriptions": [
    "First description here (40-50 words)...",
    "Second description here (40-50 words)...",
    "Third description here (40-50 words)..."
  ]
}}

IMPORTANT: Return ONLY the JSON object, no other text."""

            self.logger.debug("Calling Claude API for descriptions...")

            response = self.client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text.strip()
            self.logger.debug(f"Claude response: {response_text[:200]}...")

            # Parse JSON response
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if not json_match:
                self.logger.error("No JSON found in response")
                return []

            json_str = json_match.group()
            response_data = json.loads(json_str)

            if 'descriptions' not in response_data:
                self.logger.error("No 'descriptions' key in response")
                return []

            descriptions = response_data['descriptions']
            return [d.strip() for d in descriptions if d.strip()]

        except Exception as e:
            self.logger.error(f"Error generating descriptions: {e}")
            return []

    def _save_suggestions(self, titles: List[str], descriptions: List[str], metadata: Optional[Dict[str, str]] = None) -> Optional[Path]:
        """Save content suggestions to JSON file."""
        try:
            suggestions_file = self.create_output_path("content_suggestions.json")

            content = {
                "sermon_titles": titles,
                "youtube_descriptions": descriptions,
                "extracted_metadata": metadata or {},
                "generated_at": self.get_timestamp()
            }

            with open(suggestions_file, 'w', encoding='utf-8') as f:
                json.dump(content, f, indent=2, ensure_ascii=False)

            self.logger.info(f"💾 Content suggestions saved: {suggestions_file.name}")
            return suggestions_file

        except Exception as e:
            self.logger.error(f"Failed to save suggestions: {e}")
            return None

    def get_timestamp(self) -> str:
        """Get current timestamp as string."""
        from datetime import datetime
        return datetime.now().isoformat()

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        transcription_data = self.get_session_data("transcription")
        transcript = transcription_data.get("full_transcript", "")

        return {
            "transcript_length": f"{len(transcript):,} chars",
            "model_used": settings.ANTHROPIC_MODEL
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        content_data = self.get_session_data("content_suggestions")
        stats = content_data.get("generation_stats", {})

        return {
            "titles_generated": stats.get("titles_generated", 0),
            "descriptions_generated": stats.get("descriptions_generated", 0)
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> ContentSuggester:
    """Create Content Suggester module instance."""
    return ContentSuggester(json_path, session_dir)

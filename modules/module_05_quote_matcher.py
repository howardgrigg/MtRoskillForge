"""
Module 05: Quote Matcher

Finds exact timestamps for each extracted quote in the word-level transcript.
Adapted from the TimestampFinder module.
"""

import re
import json
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

from .base_module import BaseModule
from config import settings

class QuoteMatcher(BaseModule):
    """Matches extracted quotes to precise timestamps in transcript."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)
        self.debug_info = []

    def check_prerequisites(self) -> bool:
        """Check if required data is available."""
        return True

    def run(self) -> bool:
        """
        Match quotes to timestamps in transcript.

        Returns:
            True if matching successful
        """
        # Get quotes and transcript from session data
        quotes_data = self.get_session_data("quotes")
        transcription_data = self.get_session_data("transcription")

        extracted_quotes = quotes_data.get("extracted_quotes", [])
        word_timestamps = transcription_data.get("word_level_data", [])

        if not extracted_quotes:
            self.logger.error("No extracted quotes found in session data")
            return False

        if not word_timestamps:
            self.logger.error("No word-level timestamp data found in session data")
            return False

        try:
            self.log_progress(f"Matching {len(extracted_quotes)} quotes to timestamps...")

            matched_quotes = []
            successful_matches = 0

            for quote in extracted_quotes:
                quote_text = quote.get("text", "")
                quote_number = quote.get("quote_number", 0)

                if not quote_text:
                    continue

                self.logger.info(f"🔍 Matching quote {quote_number}: {quote_text[:50]}...")

                # Find timestamps for this quote
                match_result = self._match_quote_to_timestamps(
                    quote_text,
                    word_timestamps,
                    quote_number
                )

                if match_result:
                    matched_quote = {
                        "quote_id": quote_number,
                        "text": quote_text,
                        "start_time": match_result["start_time"] / 1000.0,  # Convert ms to seconds
                        "end_time": match_result["end_time"] / 1000.0,
                        "confidence": match_result["confidence"],
                        "match_method": match_result["match_method"],
                        "estimated_duration_seconds": quote.get("estimated_duration_seconds", 0),
                        "actual_duration_seconds": (match_result["end_time"] - match_result["start_time"]) / 1000.0
                    }
                    matched_quotes.append(matched_quote)
                    successful_matches += 1

                    self.logger.info(f"✅ Match found: {match_result['start_time']/1000:.1f}s - {match_result['end_time']/1000:.1f}s (confidence: {match_result['confidence']:.2f})")
                else:
                    self.logger.warning(f"⚠️  No match found for quote {quote_number}")

            if successful_matches == 0:
                self.logger.error("No quotes were successfully matched")
                return False

            self.logger.info(f"✅ Successfully matched {successful_matches}/{len(extracted_quotes)} quotes")

            # Save matched quotes
            matched_file = self._save_matched_quotes(matched_quotes)

            # Save debug info
            debug_file = self._save_debug_info()

            # Update session data
            quotes_update = {
                "matched_quotes": matched_quotes,
                "matched_quotes_file_path": str(matched_file) if matched_file else "",
                "matching_stats": {
                    "total_quotes": len(extracted_quotes),
                    "successful_matches": successful_matches,
                    "failed_matches": len(extracted_quotes) - successful_matches,
                    "debug_file": str(debug_file) if debug_file else ""
                }
            }

            return self.update_session_data("quotes", quotes_update)

        except Exception as e:
            self.logger.error(f"Error in quote matching: {str(e)}")
            return False

    def _match_quote_to_timestamps(self, quote_text: str, word_timestamps: List[Dict],
                                   quote_number: int) -> Optional[Dict]:
        """
        Match a single quote to timestamps using sliding window algorithm.

        Args:
            quote_text: The quote text to match
            word_timestamps: List of word timestamp dictionaries
            quote_number: Quote identifier for debugging

        Returns:
            Dictionary with start_time, end_time, confidence, and match_method
        """
        # Clean target phrase
        target_clean = self._clean_text_for_matching(quote_text)
        target_words = target_clean.split()

        if len(target_words) < 2:
            self.logger.debug(f"Quote {quote_number} too short (less than 2 words)")
            return None

        # Build cleaned word list with mapping
        cleaned_words = []
        word_map = []

        for i, word_info in enumerate(word_timestamps):
            word = self._clean_text_for_matching(word_info.get('word', ''))
            if word:
                cleaned_words.append(word)
                word_map.append(i)

        # First attempt: Exact sequence matching
        result = self._find_exact_sequence(word_timestamps, cleaned_words, word_map,
                                          target_words, quote_number)
        if result:
            return result

        # Fallback: Fuzzy matching
        result = self._find_fuzzy_match(word_timestamps, cleaned_words, word_map,
                                       target_words, quote_number)
        return result

    def _find_exact_sequence(self, word_timestamps: List[Dict], cleaned_words: List[str],
                            word_map: List[int], target_words: List[str],
                            quote_number: int, min_similarity: float = 0.7) -> Optional[Dict]:
        """Find exact word sequence in transcript."""
        best_match = None
        best_score = 0
        window_size = len(target_words)

        # Sliding window search
        for i in range(len(cleaned_words) - window_size + 1):
            window_words = cleaned_words[i:i + window_size]
            score = self._calculate_similarity(target_words, window_words)

            if score > best_score:
                best_score = score
                best_match = {
                    'start_index': word_map[i],
                    'end_index': word_map[min(i + window_size - 1, len(word_map) - 1)],
                    'score': score
                }

        if best_match and best_score >= min_similarity:
            start_time = word_timestamps[best_match['start_index']].get('start', 0)
            end_time = word_timestamps[best_match['end_index']].get('end', 0)

            debug_entry = {
                'quote_number': quote_number,
                'match_type': 'exact_sequence',
                'score': best_score,
                'start_index': best_match['start_index'],
                'end_index': best_match['end_index']
            }
            self.debug_info.append(debug_entry)

            return {
                'start_time': start_time,
                'end_time': end_time,
                'confidence': best_score,
                'match_method': 'exact_sequence'
            }

        return None

    def _find_fuzzy_match(self, word_timestamps: List[Dict], cleaned_words: List[str],
                         word_map: List[int], target_words: List[str],
                         quote_number: int, min_similarity: float = 0.4) -> Optional[Dict]:
        """Find fuzzy match with larger search window."""
        best_match = None
        best_score = 0

        # Use larger window for fuzzy matching
        max_window_size = min(len(target_words) * 3, 30)

        for window_size in range(len(target_words), max_window_size + 1):
            for i in range(len(cleaned_words) - window_size + 1):
                window_words = cleaned_words[i:i + window_size]
                score = self._calculate_fuzzy_similarity(target_words, window_words)

                if score > best_score:
                    best_score = score
                    # Use target phrase length for end position
                    end_pos = min(i + len(target_words) - 1, len(word_map) - 1)
                    best_match = {
                        'start_index': word_map[i],
                        'end_index': word_map[end_pos],
                        'window_size': window_size,
                        'score': score
                    }

        if best_match and best_score >= min_similarity:
            start_time = word_timestamps[best_match['start_index']].get('start', 0)
            end_time = word_timestamps[best_match['end_index']].get('end', 0)

            debug_entry = {
                'quote_number': quote_number,
                'match_type': 'fuzzy',
                'score': best_score,
                'start_index': best_match['start_index'],
                'end_index': best_match['end_index'],
                'window_size': best_match['window_size']
            }
            self.debug_info.append(debug_entry)

            return {
                'start_time': start_time,
                'end_time': end_time,
                'confidence': best_score,
                'match_method': 'fuzzy'
            }

        return None

    def _calculate_similarity(self, target_words: List[str], window_words: List[str]) -> float:
        """Calculate exact similarity score."""
        if len(target_words) != len(window_words):
            return 0.0

        matches = 0
        for i, target_word in enumerate(target_words):
            if i < len(window_words):
                if target_word == window_words[i]:
                    matches += 1
                elif target_word in window_words[i] or window_words[i] in target_word:
                    matches += 0.5

        return matches / len(target_words)

    def _calculate_fuzzy_similarity(self, target_words: List[str], window_words: List[str]) -> float:
        """Calculate fuzzy similarity score."""
        if not target_words or not window_words:
            return 0.0

        matches = 0
        window_text = ' '.join(window_words)

        for target_word in target_words:
            if target_word in window_text:
                matches += 1
            else:
                # Check for partial matches
                partial_matches = sum(1 for w in window_words if target_word in w or w in target_word)
                if partial_matches > 0:
                    matches += 0.5

        return matches / len(target_words)

    def _clean_text_for_matching(self, text: str) -> str:
        """Clean text for better matching."""
        if not text:
            return ""

        text = text.lower()
        text = re.sub(r'[^\w\s]', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _save_matched_quotes(self, matched_quotes: List[Dict]) -> Optional[Path]:
        """Save matched quotes to JSON file."""
        try:
            quotes_file = self.create_output_path("matched_quotes.json")

            with open(quotes_file, 'w', encoding='utf-8') as f:
                json.dump(matched_quotes, f, indent=2, ensure_ascii=False)

            self.logger.info(f"💾 Matched quotes saved: {quotes_file.name}")
            return quotes_file

        except Exception as e:
            self.logger.error(f"Failed to save matched quotes: {e}")
            return None

    def _save_debug_info(self) -> Optional[Path]:
        """Save debug information to JSON file."""
        try:
            debug_file = self.create_output_path("quote_matching_debug.json")

            with open(debug_file, 'w', encoding='utf-8') as f:
                json.dump(self.debug_info, f, indent=2, ensure_ascii=False)

            self.logger.debug(f"Debug info saved: {debug_file.name}")
            return debug_file

        except Exception as e:
            self.logger.error(f"Failed to save debug info: {e}")
            return None

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        quotes_data = self.get_session_data("quotes")
        transcription_data = self.get_session_data("transcription")

        return {
            "extracted_quotes": len(quotes_data.get("extracted_quotes", [])),
            "word_timestamps": len(transcription_data.get("word_level_data", []))
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        quotes_data = self.get_session_data("quotes")
        matched_quotes = quotes_data.get("matched_quotes", [])
        stats = quotes_data.get("matching_stats", {})

        if matched_quotes:
            avg_confidence = sum(q.get("confidence", 0) for q in matched_quotes) / len(matched_quotes)
            return {
                "matched_quotes": stats.get("successful_matches", 0),
                "failed_matches": stats.get("failed_matches", 0),
                "avg_confidence": f"{avg_confidence:.2f}"
            }
        else:
            return {"matched_quotes": 0}

# Module factory function
def create_module(json_path: str, session_dir: str) -> QuoteMatcher:
    """Create Quote Matcher module instance."""
    return QuoteMatcher(json_path, session_dir)

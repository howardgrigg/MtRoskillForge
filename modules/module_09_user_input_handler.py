"""
Module 09: User Input Handler

Interactive CLI interface for collecting user input and metadata.
Allows selection of titles/descriptions and entry of sermon details.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

from .base_module import BaseModule
from config import settings

class UserInputHandler(BaseModule):
    """Handles interactive user input for sermon metadata."""

    def __init__(self, json_path: str, session_dir: str):
        super().__init__(json_path, session_dir)

    def check_prerequisites(self) -> bool:
        """No prerequisites needed for user input."""
        return True

    def run(self) -> bool:
        """
        Collect user input interactively.

        Returns:
            True if input collected successfully
        """
        try:
            # Get content suggestions
            content_data = self.get_session_data("content_suggestions")
            suggested_titles = content_data.get("sermon_titles", [])
            suggested_descriptions = content_data.get("youtube_descriptions", [])
            extracted_metadata = content_data.get("extracted_metadata", {})

            self.log_progress("Starting interactive user input session...")

            print("\n" + "="*80)
            print("📝 SERMON METADATA COLLECTION")
            print("="*80 + "\n")

            # Show extracted metadata if available
            if extracted_metadata:
                print("ℹ️  The following information was extracted from YouTube metadata:")
                if extracted_metadata.get("preacher"):
                    print(f"   Preacher: {extracted_metadata['preacher']}")
                if extracted_metadata.get("date"):
                    print(f"   Date: {extracted_metadata['date']}")
                if extracted_metadata.get("bible_reading"):
                    print(f"   Bible Reading: {extracted_metadata['bible_reading']}")
                print("\n   (These will be used as defaults - press Enter to accept or type to override)\n")

            # Collect sermon title
            selected_title = self._select_title(suggested_titles)

            # Collect description
            selected_description = self._select_description(suggested_descriptions)

            # Collect sermon details with extracted metadata as defaults
            print("\n" + "-"*80)
            print("SERMON DETAILS")
            print("-"*80 + "\n")

            preacher_name = self._get_input(
                "Preacher name",
                required=True,
                default=extracted_metadata.get("preacher", "")
            )
            sermon_date = self._get_date_input(
                "Sermon date (YYYY-MM-DD)",
                required=True,
                default=extracted_metadata.get("date", "")
            )
            series_name = self._get_input("Series name (leave blank if not part of a series)", required=False)
            bible_reading = self._get_input(
                "Bible reading/passage (e.g., '1 Samuel 1-3')",
                required=True,
                default=extracted_metadata.get("bible_reading", "")
            )

            # Album art / thumbnail
            print("\n" + "-"*80)
            print("ALBUM ART / THUMBNAIL")
            print("-"*80 + "\n")

            album_art_path = self._get_album_art_path()

            # Summary and confirmation
            print("\n" + "="*80)
            print("📋 SUMMARY")
            print("="*80 + "\n")

            print(f"Title: {selected_title}")
            print(f"Description: {selected_description}")
            print(f"Preacher: {preacher_name}")
            print(f"Date: {sermon_date}")
            print(f"Series: {series_name if series_name else 'None'}")
            print(f"Bible Reading: {bible_reading}")
            print(f"Album Art: {album_art_path if album_art_path else 'None'}")

            print("\n" + "-"*80)
            confirm = input("Is this information correct? (yes/no): ").strip().lower()

            if confirm not in ['yes', 'y']:
                print("\n❌ Input cancelled. Please run module again to re-enter information.")
                return False

            # Save user input
            user_input_data = {
                "selected_title": selected_title,
                "selected_description": selected_description,
                "preacher_name": preacher_name,
                "sermon_date": sermon_date,
                "series_name": series_name,
                "bible_reading": bible_reading,
                "album_art_path": album_art_path,
                "collected_at": datetime.now().isoformat()
            }

            # Save to file
            input_file = self._save_user_input(user_input_data)

            print("\n✅ Metadata saved successfully!")

            # Update session data
            return self.update_session_data("user_input", user_input_data)

        except KeyboardInterrupt:
            print("\n\n⏹️  Input cancelled by user")
            return False
        except Exception as e:
            self.logger.error(f"Error collecting user input: {str(e)}")
            return False

    def _select_title(self, suggested_titles: List[str]) -> str:
        """Allow user to select or write a sermon title."""
        print("📌 SERMON TITLE")
        print("-" * 80)

        if suggested_titles:
            print("\nSuggested titles:")
            for i, title in enumerate(suggested_titles, 1):
                print(f"  {i}. {title}")
            print(f"  {len(suggested_titles) + 1}. Write my own title")

            while True:
                choice = input(f"\nSelect title (1-{len(suggested_titles) + 1}): ").strip()

                try:
                    choice_num = int(choice)
                    if 1 <= choice_num <= len(suggested_titles):
                        return suggested_titles[choice_num - 1]
                    elif choice_num == len(suggested_titles) + 1:
                        break
                    else:
                        print(f"❌ Please enter a number between 1 and {len(suggested_titles) + 1}")
                except ValueError:
                    print("❌ Please enter a valid number")

        # Custom title
        while True:
            custom_title = input("\nEnter sermon title: ").strip()
            if custom_title:
                return custom_title
            print("❌ Title cannot be empty")

    def _select_description(self, suggested_descriptions: List[str]) -> str:
        """Allow user to select or write a description."""
        print("\n📝 YOUTUBE DESCRIPTION")
        print("-" * 80)

        if suggested_descriptions:
            print("\nSuggested descriptions:")
            for i, desc in enumerate(suggested_descriptions, 1):
                print(f"\n  {i}. {desc}")
            print(f"\n  {len(suggested_descriptions) + 1}. Write my own description")

            while True:
                choice = input(f"\nSelect description (1-{len(suggested_descriptions) + 1}): ").strip()

                try:
                    choice_num = int(choice)
                    if 1 <= choice_num <= len(suggested_descriptions):
                        return suggested_descriptions[choice_num - 1]
                    elif choice_num == len(suggested_descriptions) + 1:
                        break
                    else:
                        print(f"❌ Please enter a number between 1 and {len(suggested_descriptions) + 1}")
                except ValueError:
                    print("❌ Please enter a valid number")

        # Custom description
        print("\nEnter description (press Enter twice to finish):")
        lines = []
        while True:
            line = input()
            if line == "" and lines:
                break
            lines.append(line)

        return " ".join(lines).strip()

    def _get_input(self, prompt: str, required: bool = True, default: str = "") -> str:
        """Get text input from user."""
        full_prompt = f"{prompt}"
        if default:
            full_prompt += f" [{default}]"
        if not required:
            full_prompt += " (optional)"
        full_prompt += ": "

        while True:
            value = input(full_prompt).strip()

            if value:
                return value
            elif default:
                return default
            elif not required:
                return ""
            else:
                print("❌ This field is required")

    def _get_date_input(self, prompt: str, required: bool = True, default: str = "") -> str:
        """Get date input from user with validation."""
        # Use extracted date as default, or today's date
        suggested_date = default if default else datetime.now().strftime("%Y-%m-%d")

        while True:
            date_str = input(f"{prompt} [{suggested_date}]: ").strip()

            if not date_str:
                date_str = suggested_date

            # Validate date format
            try:
                datetime.strptime(date_str, "%Y-%m-%d")
                return date_str
            except ValueError:
                print("❌ Invalid date format. Please use YYYY-MM-DD (e.g., 2025-10-02)")

    def _get_album_art_path(self) -> Optional[str]:
        """Get album art / thumbnail image path."""
        print("You can provide an image file for album art / thumbnail.")
        print("Supported formats: JPG, PNG")
        print("Leave blank to skip (will use default).\n")

        while True:
            path = input("Path to image file (or press Enter to skip): ").strip()

            if not path:
                return None

            # Expand user home directory
            path = Path(path).expanduser()

            if path.exists() and path.is_file():
                # Check if it's an image
                if path.suffix.lower() in ['.jpg', '.jpeg', '.png']:
                    # Copy to session directory
                    dest_path = self.session_dir / f"album_art{path.suffix}"
                    import shutil
                    shutil.copy2(path, dest_path)
                    print(f"✅ Image copied to session directory")
                    return str(dest_path)
                else:
                    print("❌ File must be JPG or PNG format")
            else:
                print("❌ File not found. Please enter a valid path or press Enter to skip.")

    def _save_user_input(self, user_input: Dict[str, Any]) -> Optional[Path]:
        """Save user input to JSON file."""
        try:
            input_file = self.create_output_path("user_input.json")

            with open(input_file, 'w', encoding='utf-8') as f:
                json.dump(user_input, f, indent=2, ensure_ascii=False)

            self.logger.info(f"💾 User input saved: {input_file.name}")
            return input_file

        except Exception as e:
            self.logger.error(f"Failed to save user input: {e}")
            return None

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """Get input summary for logging."""
        content_data = self.get_session_data("content_suggestions")

        return {
            "suggested_titles": len(content_data.get("sermon_titles", [])),
            "suggested_descriptions": len(content_data.get("youtube_descriptions", []))
        }

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """Get output summary for logging."""
        user_data = self.get_session_data("user_input")

        return {
            "title": user_data.get("selected_title", "Not set"),
            "preacher": user_data.get("preacher_name", "Not set"),
            "date": user_data.get("sermon_date", "Not set"),
            "bible_reading": user_data.get("bible_reading", "Not set")
        }

# Module factory function
def create_module(json_path: str, session_dir: str) -> UserInputHandler:
    """Create User Input Handler module instance."""
    return UserInputHandler(json_path, session_dir)

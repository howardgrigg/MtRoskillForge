"""
Base module class for YouTube Podcast Processor modules
"""

import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Any, Optional

from utils.json_handler import SessionDataHandler
from utils.logger import setup_logger, log_module_start, log_module_complete
from config import settings

class BaseModule(ABC):
    """Base class for all processing modules."""

    def __init__(self, json_path: str, session_dir: str):
        """
        Initialize base module.

        Args:
            json_path: Path to session JSON file
            session_dir: Session directory path
        """
        self.json_path = json_path
        self.session_dir = Path(session_dir)
        self.session_data = SessionDataHandler(json_path)

        # Set up module-specific logger
        module_name = self.__class__.__name__
        self.logger = setup_logger(module_name, self.session_dir)

        # Module metadata
        self.module_name = module_name
        self.start_time = None
        self.end_time = None

    @abstractmethod
    def run(self) -> bool:
        """
        Main execution method - must be implemented by each module.

        Returns:
            True if module execution succeeded, False otherwise
        """
        raise NotImplementedError(f"{self.module_name} must implement run() method")

    def execute(self) -> bool:
        """
        Execute the module with error handling and logging.

        Returns:
            True if module execution succeeded, False otherwise
        """
        try:
            self.start_time = time.time()
            self.log_start()

            # Check prerequisites
            if not self.check_prerequisites():
                self.logger.error("Prerequisites not met")
                return False

            # Run the actual module logic
            success = self.run()

            self.end_time = time.time()

            if success:
                self.log_completion()
                self.log_progress("Completed successfully")
            else:
                self.logger.error(f"{self.module_name} execution failed")
                self.log_progress("Execution failed", "ERROR")

            return success

        except Exception as e:
            self.end_time = time.time()
            self.logger.error(f"Error in {self.module_name}: {str(e)}", exc_info=True)
            self.log_progress(f"Error: {str(e)}", "ERROR")
            return False

    def check_prerequisites(self) -> bool:
        """
        Check if prerequisites are met for this module.
        Override in subclasses if needed.

        Returns:
            True if prerequisites are met
        """
        return True

    def log_start(self):
        """Log module start."""
        input_data = self.get_input_summary()
        log_module_start(self.logger, self.module_name, input_data)

    def log_completion(self):
        """Log module completion."""
        output_data = self.get_output_summary()
        log_module_complete(self.logger, self.module_name, output_data)

        if self.start_time and self.end_time:
            duration = self.end_time - self.start_time
            self.logger.info(f"⏱️  Processing time: {duration:.1f}s")

    def get_input_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get summary of input data for logging.
        Override in subclasses to provide meaningful input information.

        Returns:
            Dictionary of input data for logging
        """
        return None

    def get_output_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get summary of output data for logging.
        Override in subclasses to provide meaningful output information.

        Returns:
            Dictionary of output data for logging
        """
        return None

    def log_progress(self, message: str, level: str = "INFO"):
        """
        Log progress message to both logger and session data.

        Args:
            message: Progress message
            level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        """
        self.session_data.log_progress(self.module_name, message, level)

    def update_session_data(self, section: str, data: Dict[str, Any]) -> bool:
        """
        Update session data and log the update.

        Args:
            section: Section name in session data
            data: Data to update

        Returns:
            True if update successful
        """
        success = self.session_data.update_section(section, data)
        if success:
            self.logger.debug(f"Updated session data section: {section}")
        else:
            self.logger.error(f"Failed to update session data section: {section}")
        return success

    def get_session_data(self, section: str = None) -> Dict[str, Any]:
        """
        Get session data.

        Args:
            section: Optional specific section to retrieve

        Returns:
            Session data or specific section
        """
        if section:
            return self.session_data.get_section(section)
        return self.session_data.data

    def file_exists(self, section: str, key: str) -> bool:
        """Check if a file path exists in session data."""
        return self.session_data.file_exists(section, key)

    def get_file_path(self, section: str, key: str) -> Optional[str]:
        """Get file path from session data."""
        return self.session_data.get_file_path(section, key)

    def set_file_path(self, section: str, key: str, file_path: str) -> bool:
        """Set file path in session data."""
        return self.session_data.set_file_path(section, key, file_path)

    def create_output_path(self, filename: str, subfolder: str = None) -> Path:
        """
        Create standardized output file path within session directory.

        Args:
            filename: Output filename
            subfolder: Optional subfolder within session directory

        Returns:
            Full output file path
        """
        if subfolder:
            output_dir = self.session_dir / subfolder
            output_dir.mkdir(parents=True, exist_ok=True)
        else:
            output_dir = self.session_dir

        return output_dir / filename

    def validate_file_exists(self, file_path: str, file_type: str = "file") -> bool:
        """
        Validate that a file exists and log result.

        Args:
            file_path: Path to validate
            file_type: Description of file type for logging

        Returns:
            True if file exists
        """
        path = Path(file_path)
        if path.exists():
            self.logger.debug(f"✅ {file_type} exists: {path.name}")
            return True
        else:
            self.logger.error(f"❌ {file_type} not found: {file_path}")
            return False

    def get_processing_stats(self) -> Dict[str, Any]:
        """Get processing statistics for this module."""
        stats = {
            "module_name": self.module_name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration": None
        }

        if self.start_time and self.end_time:
            stats["duration"] = self.end_time - self.start_time

        return stats

    def cleanup_temp_files(self, temp_files: list):
        """
        Clean up temporary files with logging.

        Args:
            temp_files: List of temporary file paths to clean up
        """
        cleaned_count = 0
        for temp_file in temp_files:
            try:
                path = Path(temp_file)
                if path.exists():
                    path.unlink()
                    cleaned_count += 1
                    self.logger.debug(f"Cleaned up: {path.name}")
            except Exception as e:
                self.logger.warning(f"Could not clean up {temp_file}: {e}")

        if cleaned_count > 0:
            self.logger.info(f"🧹 Cleaned up {cleaned_count} temporary files")

    def retry_operation(self, operation, max_retries: int = None, delay: float = None):
        """
        Retry an operation with exponential backoff.

        Args:
            operation: Function to retry
            max_retries: Maximum retry attempts (uses config default if None)
            delay: Base delay between retries (uses config default if None)

        Returns:
            Result of operation if successful

        Raises:
            Last exception if all retries fail
        """
        max_retries = max_retries or settings.MAX_RETRIES
        delay = delay or settings.RETRY_DELAY

        last_exception = None

        for attempt in range(max_retries + 1):
            try:
                return operation()
            except Exception as e:
                last_exception = e
                if attempt < max_retries:
                    wait_time = delay * (2 ** attempt)  # Exponential backoff
                    self.logger.warning(f"Attempt {attempt + 1} failed, retrying in {wait_time}s: {str(e)}")
                    time.sleep(wait_time)
                else:
                    self.logger.error(f"All {max_retries + 1} attempts failed")

        raise last_exception
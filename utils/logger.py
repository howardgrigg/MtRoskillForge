"""
Logging utilities for YouTube Podcast Processor
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from config.settings import LOG_LEVEL, LOG_FORMAT

def setup_logger(name: str, session_dir: Path = None, level: str = None) -> logging.Logger:
    """
    Set up a logger with console and optional file output.

    Args:
        name: Logger name (usually module name)
        session_dir: Optional session directory for log file
        level: Log level override

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    # Don't add handlers if they already exist
    if logger.handlers:
        return logger

    # Set log level
    log_level = getattr(logging, (level or LOG_LEVEL).upper(), logging.INFO)
    logger.setLevel(log_level)

    # Create formatter
    formatter = logging.Formatter(LOG_FORMAT)

    # Console handler with colored output
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(ColoredFormatter(LOG_FORMAT))
    logger.addHandler(console_handler)

    # File handler (if session_dir provided)
    if session_dir:
        try:
            session_dir.mkdir(parents=True, exist_ok=True)
            log_file = session_dir / f"processing_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        except Exception as e:
            logger.warning(f"Could not create log file: {e}")

    return logger

class ColoredFormatter(logging.Formatter):
    """Colored formatter for console output."""

    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[41m',  # Red background
    }
    RESET = '\033[0m'

    def format(self, record):
        # Add color to levelname
        if record.levelname in self.COLORS:
            record.levelname = f"{self.COLORS[record.levelname]}{record.levelname}{self.RESET}"

        return super().format(record)

def log_progress_bar(logger: logging.Logger, current: int, total: int, prefix: str = "Progress"):
    """
    Log a progress bar.

    Args:
        logger: Logger instance
        current: Current progress value
        total: Total value
        prefix: Progress bar prefix text
    """
    if total == 0:
        return

    percent = (current / total) * 100
    bar_length = 30
    filled_length = int(bar_length * current // total)
    bar = '█' * filled_length + '░' * (bar_length - filled_length)

    logger.info(f"{prefix}: |{bar}| {current}/{total} ({percent:.1f}%)")

def log_file_operation(logger: logging.Logger, operation: str, file_path: str, success: bool = True):
    """
    Log file operations with standardized format.

    Args:
        logger: Logger instance
        operation: Operation description (e.g., "Downloaded", "Created", "Processed")
        file_path: File path
        success: Whether operation was successful
    """
    icon = "✅" if success else "❌"
    status = "successfully" if success else "failed"
    filename = Path(file_path).name

    logger.info(f"{icon} {operation} {filename} {status}")
    logger.debug(f"   Path: {file_path}")

def log_processing_time(logger: logging.Logger, operation: str, start_time: float, end_time: float):
    """
    Log processing time for operations.

    Args:
        logger: Logger instance
        operation: Operation description
        start_time: Start timestamp
        end_time: End timestamp
    """
    duration = end_time - start_time

    if duration > 60:
        duration_str = f"{duration/60:.1f}m"
    else:
        duration_str = f"{duration:.1f}s"

    logger.info(f"⏱️  {operation} completed in {duration_str}")

def log_system_info(logger: logging.Logger):
    """Log system information."""
    import platform
    import psutil

    logger.info("System Information:")
    logger.info(f"   OS: {platform.system()} {platform.release()}")
    logger.info(f"   Python: {platform.python_version()}")
    logger.info(f"   CPU: {psutil.cpu_count()} cores")
    logger.info(f"   Memory: {psutil.virtual_memory().total // (1024**3)}GB")

def log_module_start(logger: logging.Logger, module_name: str, input_data: dict = None):
    """Log module start with input information."""
    logger.info(f"🚀 Starting {module_name}")
    if input_data:
        for key, value in input_data.items():
            if isinstance(value, str) and len(value) > 100:
                value = f"{value[:100]}..."
            logger.debug(f"   {key}: {value}")

def log_module_complete(logger: logging.Logger, module_name: str, output_data: dict = None):
    """Log module completion with output information."""
    logger.info(f"✅ {module_name} completed successfully")
    if output_data:
        for key, value in output_data.items():
            if isinstance(value, str) and len(value) > 100:
                value = f"{value[:100]}..."
            logger.debug(f"   {key}: {value}")

# Create a default logger for the package
default_logger = setup_logger("youtube_podcast_processor")
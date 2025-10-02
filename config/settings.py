"""
Configuration settings for YouTube Podcast Processor
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent

# Load environment variables from .env file in the parent directory (RoskillForge)
env_path = PROJECT_ROOT.parent / '.env'
load_dotenv(dotenv_path=env_path)
OUTPUT_DIR = PROJECT_ROOT / "output"
SESSIONS_DIR = OUTPUT_DIR / "sessions"

# Church configuration
CHURCH_YOUTUBE_CHANNEL = "https://www.youtube.com/@mountroskillbaptistchurch7159"
CHURCH_NAME = "Mount Roskill Baptist Church"

# Podcast metadata settings
PODCAST_ALBUM_ARTIST = "Mount Roskill Baptist Church"
PODCAST_ALBUM_NAME = "Sunday Sermons"  # Default if not part of a series
PODCAST_GENRE = "Religion & Spirituality"

# YouTube download settings
YOUTUBE_QUALITY = "best[height<=1080]"  # Max 1080p to save space
YOUTUBE_FORMAT = "mp4"
EXTRACT_AUDIO = True

# Audio processing settings
AUDIO_FORMAT = "wav"
AUDIO_SAMPLE_RATE = 44100
AUDIO_BITRATE = "192k"

# Voice isolation settings (for Swift script)
VOICE_ISOLATION_SCRIPT = PROJECT_ROOT / "VoiceIsolation.swift"
VOICE_ISOLATION_MONO = False  # Keep stereo as per your script

# Audio processing pipeline settings
TARGET_LUFS = -16.0  # Professional podcast loudness standard
REMOVE_LEADING_SILENCE = True
SILENCE_THRESHOLD = "-70dB"
SILENCE_MIN_DURATION = 0.5  # seconds

# Dynamic compression settings
COMPRESSION_ENABLED = True
COMPRESSION_RATIO = "3:1"  # Compression ratio (e.g., "3:1", "4:1", "2:1")
COMPRESSION_ATTACK = 0.1   # Attack time in seconds
COMPRESSION_DECAY = 0.3    # Decay/release time in seconds
COMPRESSION_THRESHOLD = -20  # Threshold in dB
COMPRESSION_KNEE = 5       # Soft knee setting
COMPRESSION_MAKEUP_GAIN = 0  # Makeup gain in dB
COMPRESSION_DELAY = 0.05   # Look-ahead delay in seconds

# Loudness normalization settings
NORMALIZATION_ENABLED = True
NORMALIZATION_METHOD = "two_pass"  # "two_pass" or "single_pass"
LOUDNESS_RANGE = 7.0      # LRA (Loudness Range) target
TRUE_PEAK = -1.5          # True peak limit in dB
NORMALIZATION_LINEAR = True  # Use linear mode for two-pass

# EQ settings (optional)
EQ_ENABLED = False         # Disabled by default for professional podcast use
HIGH_PASS_FREQUENCY = 80   # Hz - remove low rumble
LOW_PASS_FREQUENCY = 15000 # Hz - remove high noise

# Transcription settings
WHISPER_MODEL = "small"  # base, small, medium, large
WHISPER_LANGUAGE = "en"
WORD_TIMESTAMPS = True

# Anthropic API settings
ANTHROPIC_MODEL = "claude-3-5-sonnet-20241022"
MAX_TOKENS = 4000

# Quote extraction settings
NUM_QUOTES = 10
QUOTE_MIN_LENGTH = 15  # seconds
QUOTE_MAX_LENGTH = 30  # seconds

# Video processing settings
REEL_WIDTH = 1080
REEL_HEIGHT = 1920
REEL_FPS = 30
REEL_CODEC = "libx264"
REEL_CRF = 23  # Quality setting (lower = better quality)
REEL_PRESET = "medium"  # Encoding speed: ultrafast, superfast, veryfast, faster, fast, medium, slow, slower, veryslow

# Smart cropping settings
SMART_CROP_ENABLED = True  # Enable face detection for smart cropping
FACE_DETECTION_SAMPLES = 3  # Number of frames to sample for face detection
SMART_CROP_FALLBACK_CENTER = True  # Fall back to center crop if face detection fails

# Subtitle styling settings
SUBTITLE_FONT = "Arial"  # Font family (must be installed on system)
SUBTITLE_FONT_SIZE = 60  # Font size
SUBTITLE_FONT_COLOR = "white"  # Text color (white, yellow, red, etc. or hex like &HFFFFFF&)
SUBTITLE_OUTLINE_COLOR = "black"  # Outline/border color
SUBTITLE_OUTLINE_WIDTH = 2  # Outline width in pixels
SUBTITLE_BACKGROUND_ENABLED = True  # Enable semi-transparent background box
SUBTITLE_BACKGROUND_COLOR = "black"  # Background box color
SUBTITLE_BACKGROUND_OPACITY = 0.6  # Background opacity (0.0 to 1.0)
SUBTITLE_POSITION = "bottom"  # Position: top, middle, bottom
SUBTITLE_MARGIN_V = 80  # Vertical margin from edge in pixels
SUBTITLE_BOLD = True  # Bold text
SUBTITLE_ALIGNMENT = 2  # Alignment: 1=left, 2=center, 3=right

# Final MP3 settings
FINAL_MP3_BITRATE = "192k"
FINAL_MP3_QUALITY = 2  # VBR quality (0-9, lower = better)

# File management settings
CLEANUP_INTERMEDIATE_FILES = True      # Remove intermediate audio processing files
KEEP_INTERMEDIATE_AUDIO = False        # Keep all intermediate audio versions (for debugging)
KEEP_DEBUG_FILES = False               # Keep other debug files
CLEANUP_SESSION_FOLDER = True          # Move processing files to logs/ folder at end, keep only final outputs

# Logging settings
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# API Keys (set via environment variables)
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# File naming patterns
SESSION_ID_FORMAT = "%Y-%m-%d_%H-%M-%S"
AUDIO_EXTENSIONS = [".wav", ".mp3", ".m4a", ".flac"]
VIDEO_EXTENSIONS = [".mp4", ".mkv", ".avi", ".mov"]

# Processing timeouts (seconds)
DOWNLOAD_TIMEOUT = 1800  # 30 minutes
PROCESSING_TIMEOUT = 3600  # 1 hour
TRANSCRIPTION_TIMEOUT = 3600  # 1 hour for long sermons

# Error handling
MAX_RETRIES = 3
RETRY_DELAY = 5  # seconds

# Progress reporting
PROGRESS_UPDATE_INTERVAL = 1.0  # seconds
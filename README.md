# YouTube Podcast Processor

Automated pipeline to process YouTube sermon videos into professional podcasts and social media clips.

## Overview

This system converts YouTube videos into:
- **Professional Audio Podcast (MP3)** with ID3 tags and album art
- **10 Vertical Social Media Reels (1080x1920)** with styled subtitles
- **AI-Generated Content Suggestions** for titles and descriptions
- **Complete Metadata** and session tracking

## Features

- ✅ **Professional Audio Processing**: Voice isolation, dynamic compression, and loudness normalization to -16 LUFS
- ✅ **Smart Transcription**: Word-level timestamps using Whisper with GPU acceleration
- ✅ **AI-Powered Content**: Extract quotes and generate titles/descriptions using Anthropic Claude
- ✅ **Intelligent Video Processing**: Face detection for smart cropping, ASS subtitles with custom styling
- ✅ **Complete Pipeline**: End-to-end processing from YouTube URL to final deliverables
- ✅ **Session Management**: Resume from any point, reuse existing downloads

## System Requirements

- **macOS** (for voice isolation using Swift/Core ML)
- **Python 3.8+**
- **FFmpeg** (for audio/video processing)
- **Anthropic API Key** (for AI features)
- **Whisper Model** (downloaded separately)

## Installation

### 1. Clone the Repository

```bash
cd ~/AppDev/RoskillForge
git clone <your-repo-url> youtube_podcast_processor
cd youtube_podcast_processor
```

### 2. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
```

### 3. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install System Dependencies

#### FFmpeg (Required)
```bash
# macOS
brew install ffmpeg

# Or download from https://ffmpeg.org/
```

#### Whisper Model (Required)
Download the Whisper model to the project root:
```bash
# Download small model (recommended)
wget https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin

# Or base model (faster, less accurate)
wget https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin
```

Place the model file in the root directory:
```
RoskillForge/
├── ggml-small.bin          # Whisper model
└── youtube_podcast_processor/
```

### 5. Install OpenCV for Face Detection (Optional)

For smart cropping with face detection:
```bash
pip install opencv-python numpy
```

### 6. Set Up API Keys

Create a `.env` file in the `RoskillForge` directory (parent of this project):

```bash
# RoskillForge/.env
ANTHROPIC_API_KEY=your_api_key_here
```

Get your API key from: https://console.anthropic.com/

### 7. Verify Installation

Test that all dependencies are working:
```bash
# Check FFmpeg
ffmpeg -version

# Check Whisper model
ls ../ggml-*.bin

# Check Python packages
python -c "import whisper, anthropic, cv2; print('✅ All packages installed')"
```

## Usage

### Basic Usage

Process a complete YouTube video (all 10 modules):
```bash
python main.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Virtual Environment

Always activate the virtual environment first:
```bash
source venv/bin/activate
python main.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Run Single Module

Test or run a specific module:
```bash
# Run only module 1 (YouTube Downloader)
python main.py --single-module 1 "https://www.youtube.com/watch?v=VIDEO_ID"

# Run only module 7 (Reel Creator)
python main.py --single-module 7 --session-id "2025-10-02_16-35-28" "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Resume from Specific Module

If a pipeline fails, resume from module N:
```bash
python main.py --start-from 5 "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Session Management

```bash
# List all previous sessions
python main.py --list-sessions

# Check session status
python main.py --status --session-id "2025-10-02_16-35-28"

# Reuse existing session
python main.py --session-id "2025-10-02_16-35-28" "https://www.youtube.com/watch?v=VIDEO_ID"
```

## Pipeline Modules

### Module 01: YouTube Downloader
- Downloads video from YouTube
- Extracts metadata and thumbnail
- Checks for existing downloads to avoid duplication

### Module 02: Audio Processor
- Extracts audio from video
- Applies voice isolation (removes background music/noise)
- Dynamic compression and loudness normalization to -16 LUFS
- Removes leading silence

### Module 03: Transcriber
- Generates word-level transcript with timestamps
- Uses Whisper with GPU acceleration
- Saves full transcript and timing data

### Module 04: Quote Extractor
- Extracts 10 social media quotes using AI
- 15-30 seconds each, self-contained
- Focus on God/Jesus, not church/preacher

### Module 05: Quote Matcher
- Matches extracted quotes to exact timestamps
- Fuzzy matching with confidence scores
- Handles variations in transcription

### Module 06: Subtitle Generator
- Creates ASS subtitle files for each quote
- Uses AI to break quotes into readable phrases
- Custom styling (font, color, position, background)

### Module 07: Reel Creator
- Creates 10 vertical video reels (1080x1920)
- Smart cropping with face detection
- Processes audio (voice isolation + normalization)
- Burns subtitles into video

### Module 08: Content Suggester
- Generates 10 sermon title options (3-5 words)
- Generates 3 YouTube description options (40-50 words)
- SEO-friendly, Christ-centered content

### Module 09: User Input Handler
- Interactive CLI for metadata collection
- Select or customize title/description
- Enter preacher name, date, bible reading, series
- Upload album art/thumbnail image

### Module 10: Final Podcast Creator
- Converts processed audio to MP3
- Adds ID3 tags with all metadata
- Embeds album art (custom or YouTube thumbnail)
- Creates distribution-ready podcast file

## Configuration

All settings can be modified in `config/settings.py`:

### Audio Processing
```python
TARGET_LUFS = -16.0                 # Professional podcast standard
COMPRESSION_ENABLED = True
COMPRESSION_RATIO = "3:1"
NORMALIZATION_METHOD = "two_pass"
REMOVE_LEADING_SILENCE = True
```

### Video Settings
```python
REEL_WIDTH = 1080
REEL_HEIGHT = 1920
SMART_CROP_ENABLED = True           # Face detection
FACE_DETECTION_SAMPLES = 3
```

### Subtitle Styling
```python
SUBTITLE_FONT = "Arial"
SUBTITLE_FONT_SIZE = 60
SUBTITLE_FONT_COLOR = "white"
SUBTITLE_OUTLINE_COLOR = "black"
SUBTITLE_BACKGROUND_ENABLED = True
SUBTITLE_POSITION = "bottom"
```

### AI Settings
```python
ANTHROPIC_MODEL = "claude-3-5-sonnet-20241022"
NUM_QUOTES = 10
QUOTE_MIN_LENGTH = 15               # seconds
QUOTE_MAX_LENGTH = 30               # seconds
```

### Church Settings
```python
CHURCH_NAME = "Mount Roskill Baptist Church"
PODCAST_ALBUM_ARTIST = "Mount Roskill Baptist Church"
PODCAST_GENRE = "Religion & Spirituality"
```

## Project Structure

```
youtube_podcast_processor/
├── main.py                              # Pipeline coordinator
├── config/
│   └── settings.py                      # All configuration
├── modules/
│   ├── base_module.py                   # Base class
│   ├── module_01_youtube_downloader.py  # ✅ Complete
│   ├── module_02_audio_processor.py     # ✅ Complete
│   ├── module_03_transcriber.py         # ✅ Complete
│   ├── module_04_quote_extractor.py     # ✅ Complete
│   ├── module_05_quote_matcher.py       # ✅ Complete
│   ├── module_06_subtitle_generator.py  # ✅ Complete
│   ├── module_07_reel_creator.py        # ✅ Complete
│   ├── module_08_content_suggester.py   # ✅ Complete
│   ├── module_09_user_input_handler.py  # ✅ Complete
│   └── module_10_final_podcast_creator.py # ✅ Complete
├── utils/
│   ├── json_handler.py                  # Session data management
│   └── logger.py                        # Logging utilities
├── VoiceIsolation.swift                 # Voice isolation script
├── output/
│   └── sessions/                        # Timestamped session folders
│       └── YYYY-MM-DD_HH-MM-SS/
│           ├── session_data.json        # Complete metadata
│           ├── video.mp4                # Downloaded video
│           ├── processed_audio.wav      # Processed audio
│           ├── transcript.json          # Word-level transcript
│           ├── quotes.json              # Extracted quotes
│           ├── reels/                   # 10 vertical videos
│           │   ├── reel_01.mp4
│           │   └── ...
│           └── final_podcast.mp3        # Final output
└── requirements.txt
```

## Session Data

Each run creates a session folder with complete metadata in `session_data.json`:

```json
{
  "session_id": "2025-10-02_16-35-28",
  "youtube": {
    "url": "https://www.youtube.com/...",
    "title": "Sermon Title",
    "duration": 2547
  },
  "audio": {
    "final_processed_path": "/.../processed_audio.wav",
    "processing_stats": {
      "silence_removed": 1.33,
      "target_lufs": -16.0
    }
  },
  "quotes": {
    "matched_quotes": [...]
  },
  "reels": {
    "created_reels": [...]
  },
  "user_input": {
    "selected_title": "...",
    "preacher_name": "...",
    "sermon_date": "2025-10-02"
  },
  "final_podcast": {
    "podcast_path": "/.../final_podcast.mp3"
  }
}
```

## Output Files

After a complete run, you'll have:

### Final Deliverables
- **`YYYY-MM-DD_Sermon_Title.mp3`** - Final podcast with ID3 tags
- **`reels/reel_01.mp4` through `reel_10.mp4`** - Social media clips

### Intermediate Files
- **Video file** - Original downloaded video
- **Processed audio** - Professional quality WAV
- **Transcript** - Word-level timestamps
- **Quotes** - Extracted segments with timing
- **Subtitles** - ASS files for each reel
- **Content suggestions** - AI-generated titles/descriptions

## Troubleshooting

### Common Issues

**"No module named 'dotenv'"**
```bash
pip install python-dotenv
```

**"Whisper model not found"**
- Download model to project root: `wget https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin`
- Or update `WHISPER_MODEL` in settings.py to match your model name

**"ANTHROPIC_API_KEY not found"**
- Create `.env` file in parent directory (RoskillForge/.env)
- Add: `ANTHROPIC_API_KEY=your_key_here`

**"OpenCV (cv2) not installed"**
```bash
pip install opencv-python numpy
```

**"Face detection unavailable"**
- Install opencv-python for smart cropping
- Or set `SMART_CROP_ENABLED = False` in settings.py

**"FFmpeg not found"**
```bash
brew install ffmpeg
```

### Debug Mode

Enable verbose logging:
```bash
python main.py -v "https://www.youtube.com/watch?v=VIDEO_ID"
```

Check session logs:
```bash
cat output/sessions/YYYY-MM-DD_HH-MM-SS/session_data.json
```

## Development Status

✅ **All 10 Modules Complete**

- [x] Module 01: YouTube Downloader
- [x] Module 02: Audio Processor
- [x] Module 03: Transcriber
- [x] Module 04: Quote Extractor
- [x] Module 05: Quote Matcher
- [x] Module 06: Subtitle Generator
- [x] Module 07: Reel Creator
- [x] Module 08: Content Suggester
- [x] Module 09: User Input Handler
- [x] Module 10: Final Podcast Creator

### Additional Features Implemented

- Smart face detection for video cropping
- Enhanced reel audio processing (voice isolation + normalization)
- ASS subtitle format with custom styling
- Album art embedding
- Session reuse and duplicate detection
- Silence offset compensation for timing accuracy

## Performance Notes

**Typical Processing Times** (45-minute sermon):
- Module 01 (Download): 2-5 minutes
- Module 02 (Audio): 5-10 minutes
- Module 03 (Transcribe): 10-20 minutes
- Module 04-06 (AI/Subtitles): 2-5 minutes
- Module 07 (Reels): 15-30 minutes
- Module 08-10 (Final): 2-5 minutes

**Total**: ~40-75 minutes for complete pipeline

## Contributing

1. Each module inherits from `BaseModule`
2. All file paths stored in session JSON
3. Progress logged with timestamps
4. Error handling with graceful failures
5. Module can be run independently

## License

This project is configured for Mount Roskill Baptist Church.

## Support

- Review `PROJECT_PLAN.md` for detailed specifications
- Check session logs for debugging: `output/sessions/[session-id]/`
- Run individual modules for testing: `--single-module N`

---

**Ready to process your first sermon?** 🎉

```bash
source venv/bin/activate
python main.py "https://www.youtube.com/watch?v=YOUR_VIDEO_ID"
```

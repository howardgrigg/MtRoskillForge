#!/usr/bin/env python3
"""
Example Configuration Variations for Audio Processing

This script shows how to modify audio processing settings for different use cases.
"""

# Different configuration profiles for various audio needs

# Professional Podcast Configuration (Current Default)
PROFESSIONAL_PODCAST = {
    "TARGET_LUFS": -16.0,           # Broadcast standard
    "COMPRESSION_ENABLED": True,
    "COMPRESSION_RATIO": "3:1",     # Gentle compression
    "COMPRESSION_THRESHOLD": -20,    # dB
    "NORMALIZATION_METHOD": "two_pass",
    "EQ_ENABLED": False,
    "REMOVE_LEADING_SILENCE": True
}

# Aggressive Processing for Noisy Audio
NOISY_AUDIO_CLEANUP = {
    "TARGET_LUFS": -18.0,           # Slightly quieter for safety
    "COMPRESSION_ENABLED": True,
    "COMPRESSION_RATIO": "4:1",     # More aggressive compression
    "COMPRESSION_THRESHOLD": -25,    # Lower threshold
    "NORMALIZATION_METHOD": "two_pass",
    "EQ_ENABLED": True,             # Enable EQ for noise reduction
    "HIGH_PASS_FREQUENCY": 100,     # Remove more low-end noise
    "LOW_PASS_FREQUENCY": 12000,    # Remove high-frequency noise
    "REMOVE_LEADING_SILENCE": True
}

# Minimal Processing (High-Quality Source)
MINIMAL_PROCESSING = {
    "TARGET_LUFS": -16.0,
    "COMPRESSION_ENABLED": False,    # Skip compression
    "NORMALIZATION_METHOD": "single_pass",  # Faster processing
    "EQ_ENABLED": False,
    "REMOVE_LEADING_SILENCE": True
}

# YouTube/Social Media Optimized
SOCIAL_MEDIA_LOUD = {
    "TARGET_LUFS": -14.0,           # Louder for social media
    "COMPRESSION_ENABLED": True,
    "COMPRESSION_RATIO": "6:1",     # Heavy compression for consistent levels
    "COMPRESSION_THRESHOLD": -18,
    "NORMALIZATION_METHOD": "two_pass",
    "EQ_ENABLED": True,
    "HIGH_PASS_FREQUENCY": 80,      # Clean up low end
    "LOW_PASS_FREQUENCY": 15000,
    "REMOVE_LEADING_SILENCE": True
}

# Music/Concert Processing
MUSIC_PROCESSING = {
    "TARGET_LUFS": -14.0,           # Music standard
    "COMPRESSION_ENABLED": True,
    "COMPRESSION_RATIO": "2:1",     # Light compression to preserve dynamics
    "COMPRESSION_THRESHOLD": -15,
    "NORMALIZATION_METHOD": "two_pass",
    "EQ_ENABLED": False,            # Preserve original tonality
    "REMOVE_LEADING_SILENCE": False  # Preserve silence for musical timing
}

def apply_config_profile(profile_name):
    """
    Apply a configuration profile to settings.py

    Usage:
        python example_config_variations.py
    """

    profiles = {
        "professional": PROFESSIONAL_PODCAST,
        "noisy": NOISY_AUDIO_CLEANUP,
        "minimal": MINIMAL_PROCESSING,
        "social": SOCIAL_MEDIA_LOUD,
        "music": MUSIC_PROCESSING
    }

    if profile_name not in profiles:
        print(f"Available profiles: {', '.join(profiles.keys())}")
        return False

    profile = profiles[profile_name]

    print(f"📝 {profile_name.title()} Configuration:")
    print(f"   Target LUFS: {profile['TARGET_LUFS']}")
    print(f"   Compression: {'Enabled' if profile['COMPRESSION_ENABLED'] else 'Disabled'}")
    if profile['COMPRESSION_ENABLED']:
        print(f"     Ratio: {profile['COMPRESSION_RATIO']}")
        print(f"     Threshold: {profile['COMPRESSION_THRESHOLD']} dB")
    print(f"   Normalization: {profile['NORMALIZATION_METHOD']}")
    print(f"   EQ: {'Enabled' if profile.get('EQ_ENABLED', False) else 'Disabled'}")
    if profile.get('EQ_ENABLED'):
        print(f"     High-pass: {profile.get('HIGH_PASS_FREQUENCY', 80)} Hz")
        print(f"     Low-pass: {profile.get('LOW_PASS_FREQUENCY', 15000)} Hz")
    print(f"   Remove silence: {'Yes' if profile['REMOVE_LEADING_SILENCE'] else 'No'}")

    return True

if __name__ == "__main__":
    print("🎚️  Audio Processing Configuration Examples")
    print("=" * 50)

    profiles = ["professional", "noisy", "minimal", "social", "music"]

    for profile in profiles:
        apply_config_profile(profile)
        print()

    print("To use a specific profile:")
    print("1. Copy the desired settings from above")
    print("2. Update config/settings.py with those values")
    print("3. Run your processing pipeline")
    print()
    print("💡 Pro tip: The current settings in config/settings.py use the 'professional' profile")
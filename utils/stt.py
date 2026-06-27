"""
utils/stt.py
────────────
Speech-to-Text utility using Gemini audio understanding.
Supports Tamil, English, and Tanglish (Tamil-English mix).
"""

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def transcribe_audio(audio_file_path: str) -> str:
    """
    Convert farmer's spoken question (Tamil or English) to text.

    Args:
        audio_file_path: Path to audio file (wav, mp3, m4a, ogg, webm)

    Returns:
        Transcribed text string, or empty string on failure.
    """
    if not audio_file_path:
        return ""

    audio_path = Path(str(audio_file_path))
    if not audio_path.exists():
        logger.warning(f"Audio file not found: {audio_file_path}")
        return ""

    file_size_mb = audio_path.stat().st_size / (1024 * 1024)
    if file_size_mb > 20:
        logger.warning("Audio file too large (>20MB)")
        return ""

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        logger.warning("No GOOGLE_API_KEY — cannot transcribe audio")
        return ""

    suffix = audio_path.suffix.lower()
    mime_map = {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".ogg": "audio/ogg",
        ".flac": "audio/flac",
        ".webm": "audio/webm",
    }
    mime_type = mime_map.get(suffix, "audio/wav")

    prompt = """Transcribe this audio recording from a Tamil Nadu farmer.
The speaker may be speaking in:
- Tamil (தமிழ்)
- English
- Tanglish (Tamil-English mix — very common in Tamil Nadu)

Instructions:
- If Tamil: transcribe in Tamil script
- If English: transcribe in English
- If Tanglish: transcribe mixing both scripts as spoken
- Return ONLY the transcribed text, nothing else"""

    try:
        import google.genai as genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        audio_bytes = audio_path.read_bytes()

        contents = [
            types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
            prompt,
        ]

        # Use gemini-2.5-flash as the fallback model for audio transcription
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents
        )
        transcribed = response.text.strip()
        logger.info(f"Transcribed: '{transcribed[:80]}...'")
        return transcribed

    except Exception as e:
        logger.error(f"Audio transcription failed: {e}")
        return ""

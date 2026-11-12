#!/usr/bin/env python3
"""
CLI helper to speak arbitrary text using TTSEngine and text processor.
"""

import asyncio
import sys
import os

project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_dir not in sys.path:
    sys.path.insert(0, project_dir)

from core.text_processor import clean_markdown_for_speech, detect_language, get_default_voice_for_language
from core.tts_engine import TTSEngine

async def run():
    if len(sys.argv) < 2:
        return
    raw_text = sys.argv[1]
    cleaned = clean_markdown_for_speech(raw_text)
    if not cleaned:
        return

    lang = detect_language(cleaned)
    voice = get_default_voice_for_language(lang)

    engine = TTSEngine()
    await engine.speak(cleaned, voice=voice)

if __name__ == "__main__":
    asyncio.run(run())

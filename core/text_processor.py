"""
Text processor for Antigravity Voice Chat.
Cleans markdown, removes code blocks, formats links and tables so speech sounds natural.
"""

import re
from typing import Tuple


def clean_markdown_for_speech(text: str, skip_code: bool = True) -> str:
    """
    Cleans markdown formatting from text to make it natural and comfortable to listen to.
    """
    if not text:
        return ""

    # Remove think blocks (<thinking>...</thinking>) if any leaked through
    text = re.sub(r"<thinking>.*?</thinking>", "", text, flags=re.DOTALL)
    text = re.sub(r"<[^>]+>", "", text)

    # Handle fenced code blocks (```lang ... ```)
    if skip_code:
        def replace_code_block(match):
            lang = match.group(1) or ""
            lang_clean = lang.strip().lower()
            if lang_clean:
                return f" [bu yerda {lang_clean} kodi keltirilgan] "
            return " [kod namunasi] "
        text = re.sub(r"```([a-zA-Z0-9_\-\+\#]*)\n(.*?)```", replace_code_block, text, flags=re.DOTALL)
    else:
        text = re.sub(r"```[a-zA-Z0-9_\-\+\#]*\n(.*?)```", r"\1", text, flags=re.DOTALL)

    # Inline code: `print("hello")` -> print("hello")
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # Remove Markdown headers (# Header -> Header)
    text = re.sub(r"^#{1,6}\s+(.+)$", r"\1.", text, flags=re.MULTILINE)

    # Markdown links: [Title](URL) -> Title
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)

    # Standalone URLs: https://... -> havolasi
    text = re.sub(r"https?://\S+", "", text)

    # Blockquotes & Alerts: > [!NOTE] -> Eslatma:
    text = re.sub(r"^>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", r"Diqqat:", text, flags=re.MULTILINE)
    text = re.sub(r"^>\s*", "", text, flags=re.MULTILINE)

    # Remove Markdown tables (lines starting and ending with |)
    text = re.sub(r"^\|.*\|$", "", text, flags=re.MULTILINE)

    # Bold and italics: **text** or *text* -> text
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"_([^_]+)_", r"\1", text)

    # Strikethrough: ~~text~~ -> text
    text = re.sub(r"~~([^~]+)~~", r"\1", text)

    # Horizontal rules (--- or ***)
    text = re.sub(r"^(\-{3,}|\*{3,}|_{3,})$", "", text, flags=re.MULTILINE)

    # List bullets: - item or * item or 1. item -> item
    text = re.sub(r"^\s*[\*\-\+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)

    # Cleanup extra whitespace and repeated blank lines
    text = re.sub(r"\n{2,}", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)

    return text.strip()


def detect_language(text: str) -> str:
    """
    Simple heuristic language detection:
    returns 'uz' (Uzbek), 'ru' (Russian), or 'en' (English).
    """
    if not text:
        return "uz"

    # Check for Cyrillic characters (Russian)
    cyrillic_chars = len(re.findall(r"[\u0400-\u04FF]", text))
    total_letters = len(re.findall(r"[a-zA-Z\u0400-\u04FF]", text))

    if total_letters > 0 and (cyrillic_chars / total_letters) > 0.35:
        return "ru"

    # Uzbek specific words / patterns (Latin Uzbek)
    uzbek_patterns = [
        r"\b(va|uchun|bilan|emas|bo'ladi|bo'lgan|qilish|mumkin|kerak|qanday|nima|bu|shu|biz|siz|ha|yo'q|ham|til|matn|dastur|yozilgan|ovoz|kodi)\b",
        r"[oogʻOOG‘]['`ʻ’][a-z]",
        r"\b\w+(miz|siz|dir|lar|dan|ga|ni|da|ning)\b"
    ]
    uz_score = sum(len(re.findall(pat, text, re.IGNORECASE)) for pat in uzbek_patterns)

    # English common words
    en_patterns = [
        r"\b(the|and|is|are|to|in|of|that|you|it|for|with|this|from|have|not|will|can)\b"
    ]
    en_score = sum(len(re.findall(pat, text, re.IGNORECASE)) for pat in en_patterns)

    if uz_score >= en_score:
        return "uz"
    return "en"


def get_default_voice_for_language(lang: str) -> str:
    """
    Returns edge-tts voice ID for language code.
    """
    voices = {
        "uz": "uz-UZ-SardorNeural",      # Uzbek Male (Sardor)
        "uz_female": "uz-UZ-MadinaNeural", # Uzbek Female (Madina)
        "ru": "ru-RU-DmitryNeural",      # Russian Male
        "en": "en-US-AndrewNeural",      # English Male
    }
    return voices.get(lang, "uz-UZ-SardorNeural")

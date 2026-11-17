"""
Text processor for Antigravity Voice Chat.
Cleans markdown, removes code blocks, removes style/script tags, emojis, and UI artifacts,
normalizes Uzbek apostrophes, and transliterates Cyrillic Uzbek to Latin so speech sounds natural and clear.
"""

import re
from typing import Tuple

CYR_TO_LAT_UZ = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
    'ж': 'j', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'x', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sh', 'ъ': "'",
    'ы': 'i', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya', 'ў': "o'", 'қ': 'q',
    'ғ': "g'", 'ҳ': 'h',
    'А': 'A', 'Б': 'B', 'В': 'V', 'Г': 'G', 'Д': 'D', 'Е': 'E', 'Ё': 'Yo',
    'Ж': 'J', 'З': 'Z', 'И': 'I', 'Й': 'Y', 'К': 'K', 'Л': 'L', 'М': 'M',
    'Н': 'N', 'О': 'O', 'П': 'P', 'Р': 'R', 'С': 'S', 'Т': 'T', 'У': 'U',
    'Ф': 'F', 'Х': 'X', 'Ц': 'Ts', 'Ч': 'Ch', 'Ш': 'Sh', 'Щ': 'Sh', 'Ъ': "'",
    'Ы': 'I', 'Ь': '', 'Э': 'E', 'Ю': 'Yu', 'Я': 'Ya', 'Ў': "O'", 'Қ': 'Q',
    'Ғ': "G'", 'Ҳ': 'H'
}


def transliterate_uzbek_cyrillic(text: str) -> str:
    """Transliterates Uzbek text written in Cyrillic to Latin alphabet for edge-tts."""
    res = []
    for char in text:
        res.append(CYR_TO_LAT_UZ.get(char, char))
    return "".join(res)


def clean_markdown_for_speech(text: str, skip_code: bool = True) -> str:
    """
    Cleans markdown formatting and technical artifacts to make it natural and comfortable to listen to.
    """
    if not text:
        return ""

    # Remove style and script tags and their contents completely
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<thinking[^>]*>.*?</thinking>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"@media[^{]+{[^}]+{[^}]+}[^}]*}", "", text, flags=re.DOTALL)

    # Handle fenced code blocks (```lang ... ``` or ~~~lang ... ~~~)
    if skip_code:
        # Completely remove multi-line code blocks so they are not read aloud
        text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
        text = re.sub(r"~~~.*?~~~", " ", text, flags=re.DOTALL)
    else:
        text = re.sub(r"```[a-zA-Z0-9_\-\+\#]*\n(.*?)```", r"\1", text, flags=re.DOTALL)

    # Preserve inline code words (e.g. `<pre>`, `start.sh`) by stripping backticks
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # Convert tag mentions (e.g. <pre> -> pre, <code> -> code) so they are spoken naturally
    text = re.sub(r"</[a-zA-Z0-9_\-]+>", "", text)
    text = re.sub(r"<([a-zA-Z0-9_\-]+)>", r"\1", text)
    # Remove any remaining HTML tags with attributes (e.g. <div class="...">)
    text = re.sub(r"<[^>]+>", "", text)

    # Remove UI artifacts from Antigravity DOM or chat logs
    text = re.sub(r"^(Agent|You)\s+said\b.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^(Worked|Thought)\s+for\s+\d+.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^\d+\s+(seconds?|minutes?|hours?|days?|[smhd])\s+ago.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^\d+\s+files?\s+changed.*$", "", text, flags=re.MULTILINE | re.IGNORECASE)
    text = re.sub(r"^\s*Review\s*$", "", text, flags=re.MULTILINE | re.IGNORECASE)

    # Remove Markdown headers (# Header -> Header)
    text = re.sub(r"^#{1,6}\s+(.+)$", r"\1.", text, flags=re.MULTILINE)

    # Markdown links: [Title](URL) -> Title
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)

    # Standalone URLs: https://... -> empty
    text = re.sub(r"https?://\S+", "", text)

    # Blockquotes & Alerts: > [!NOTE] -> Diqqat:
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

    # Remove all emojis and pictographs (Edge-TTS spelling them out causes unintelligible audio)
    text = re.sub(r"[\U00010000-\U0010ffff]", "", text)
    text = re.sub(r"[\u2600-\u27bf]", "", text)
    text = re.sub(r"[\u2300-\u23ff]", "", text)
    text = re.sub(r"[\u2b50-\u2b55]", "", text)
    text = re.sub(r"[\ufe00-\ufe0f]", "", text)

    # Normalize Uzbek curly apostrophes to standard straight single apostrophe
    text = re.sub(r"[\u2018\u2019\u02bb\u02bc\u0060\u00b4ʻ’‘`]", "'", text)

    # Transliterate Cyrillic Uzbek if present (Edge-TTS uz voices only support Latin)
    lang = detect_language(text)
    if lang == "uz":
        text = transliterate_uzbek_cyrillic(text)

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

    # Check for Cyrillic characters
    cyrillic_chars = len(re.findall(r"[\u0400-\u04FF]", text))
    total_letters = len(re.findall(r"[a-zA-Z\u0400-\u04FF]", text))

    # Uzbek specific words / patterns
    uzbek_patterns = [
        r"\b(va|uchun|bilan|emas|bo'ladi|bo'lgan|qilish|mumkin|kerak|qanday|nima|bu|shu|biz|siz|ha|yo'q|ham|til|matn|dastur|yozilgan|ovoz|kodi|tugma|javob|xabar|tizim)\b",
        r"\b(ва|учун|билан|эмас|бўлади|бўлган|қилиш|мумкин|керак|қандай|нима|бу|шу|биз|сиз|ҳа|йўқ|ҳам|тил|матн|дастур|ёзилган|овоз|тугма|жавоб|хабар)\b",
        r"[oogʻOOG‘]['`ʻ’][a-z]",
        r"\b\w+(miz|siz|dir|lar|dan|ga|ni|da|ning)\b"
    ]
    uz_score = sum(len(re.findall(pat, text, re.IGNORECASE)) for pat in uzbek_patterns)

    # If high Russian specific vocabulary and Cyrillic
    if total_letters > 0 and (cyrillic_chars / total_letters) > 0.4:
        ru_patterns = [
            r"\b(и|в|не|на|что|с|по|как|из|к|за|от|о|для|это|все|так|его|но|да|ты|мы|вы|они|будет|можно|нужно|спасибо|пожалуйста)\b"
        ]
        ru_score = sum(len(re.findall(pat, text, re.IGNORECASE)) for pat in ru_patterns)
        if ru_score > uz_score:
            return "ru"
        if uz_score == 0 and ru_score == 0:
            return "ru"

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

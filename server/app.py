"""
FastAPI application for Antigravity Voice Chat.
Controls TTS playback, voice settings, and provides a modern web interface.
"""

import asyncio
import json
import os
from typing import Set
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from core.text_processor import clean_markdown_for_speech, detect_language, get_default_voice_for_language
from core.tts_engine import TTSEngine
from core.transcript_watcher import TranscriptWatcher
from core.ui_injector import run_injector_daemon
from core.opencode_proxy import start_proxy_server, stop_proxy_server

app = FastAPI(title="Antigravity Voice Chat")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# State & Configuration
CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")

class Settings(BaseModel):
    auto_speak: bool = False
    auto_detect_lang: bool = True
    voice: str = "uz-UZ-MadinaNeural"
    rate: int = 0  # percentage (-50 to +100)
    clean_code: bool = True

def load_settings() -> Settings:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return Settings(**data)
        except Exception:
            pass
    return Settings(auto_speak=False)

def save_settings(s: Settings):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(s.dict(), f, indent=2)
    except Exception:
        pass

settings = load_settings()
tts_engine = TTSEngine()
watcher = TranscriptWatcher()

last_ai_raw_text = ""
last_spoken_text = ""
current_state = "idle"

active_websockets: Set[WebSocket] = set()


main_loop: asyncio.AbstractEventLoop = None


async def broadcast_status():
    payload = {
        "type": "status",
        "state": current_state,
        "voice": settings.voice,
        "rate": settings.rate,
        "auto_speak": settings.auto_speak,
        "auto_detect_lang": settings.auto_detect_lang,
        "last_spoken": last_spoken_text,
        "active_transcript": watcher.active_file or "Kuzatilmoqda..."
    }
    for ws in list(active_websockets):
        try:
            await ws.send_json(payload)
        except Exception:
            active_websockets.discard(ws)


def on_engine_state_change(new_state: str, text: str = None):
    global current_state, last_spoken_text
    current_state = new_state
    if text:
        last_spoken_text = text
    if main_loop and main_loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast_status(), main_loop)
    else:
        try:
            asyncio.create_task(broadcast_status())
        except Exception:
            pass


tts_engine.on_state_change = on_engine_state_change


async def handle_new_ai_response(raw_text: str, entry: dict):
    global last_ai_raw_text, last_spoken_text
    last_ai_raw_text = raw_text

    if not settings.auto_speak:
        return

    # Clean markdown
    cleaned = clean_markdown_for_speech(raw_text, skip_code=settings.clean_code)
    if not cleaned:
        return

    # Auto detect language if enabled
    target_voice = settings.voice
    if settings.auto_detect_lang:
        lang = detect_language(cleaned)
        # If user picked Sardor, keep Sardor for Uzbek, otherwise Madina
        if lang == "uz":
            target_voice = "uz-UZ-SardorNeural" if "Sardor" in settings.voice else "uz-UZ-MadinaNeural"
        elif lang == "ru":
            target_voice = "ru-RU-SvetlanaNeural"
        elif lang == "en":
            target_voice = "en-US-AvaNeural"

    last_spoken_text = cleaned
    await tts_engine.speak(cleaned, voice=target_voice)


watcher.on_new_response = handle_new_ai_response


@app.on_event("startup")
async def startup_event():
    global main_loop
    main_loop = asyncio.get_running_loop()
    # Start background watcher
    asyncio.create_task(watcher.start())
    # Start UI injector daemon (adds speaker button next to Copy in Antigravity chat)
    asyncio.create_task(run_injector_daemon())
    # Start OpenCode Web transparent reverse proxy on port 49375
    asyncio.create_task(start_proxy_server())


@app.on_event("shutdown")
def shutdown_event():
    watcher.stop()
    tts_engine.stop()
    try:
        asyncio.create_task(stop_proxy_server())
    except Exception:
        pass


@app.get("/")
async def root():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.api_route("/opencode-voice.user.js", methods=["GET", "HEAD"])
async def get_opencode_userscript():
    userscript_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "opencode-voice.user.js")
    return FileResponse(userscript_path, media_type="text/javascript")


@app.get("/api/status")
async def get_status():
    return {
        "state": current_state,
        "voice": settings.voice,
        "rate": settings.rate,
        "auto_speak": settings.auto_speak,
        "auto_detect_lang": settings.auto_detect_lang,
        "last_spoken": last_spoken_text,
        "active_transcript": watcher.active_file or "Qidirilmoqda..."
    }


class UpdateSettingsRequest(BaseModel):
    auto_speak: bool
    auto_detect_lang: bool
    voice: str
    rate: int
    clean_code: bool


@app.post("/api/settings")
async def update_settings(req: UpdateSettingsRequest):
    settings.auto_speak = req.auto_speak
    settings.auto_detect_lang = req.auto_detect_lang
    settings.voice = req.voice
    settings.rate = req.rate
    settings.clean_code = req.clean_code

    tts_engine.set_voice(req.voice)
    tts_engine.set_rate(req.rate)

    save_settings(settings)
    await broadcast_status()
    return {"status": "ok", "settings": settings.dict()}


class SpeakRequest(BaseModel):
    text: str
    voice: str = None


@app.post("/api/speak")
async def manual_speak(req: SpeakRequest):
    cleaned = clean_markdown_for_speech(req.text, skip_code=settings.clean_code)
    if not cleaned:
        return {"status": "empty"}
    asyncio.create_task(tts_engine.speak(cleaned, voice=req.voice or settings.voice))
    return {"status": "started"}


@app.post("/api/replay")
async def replay_last():
    if last_ai_raw_text:
        cleaned = clean_markdown_for_speech(last_ai_raw_text, skip_code=settings.clean_code)
        asyncio.create_task(tts_engine.speak(cleaned, voice=settings.voice))
        return {"status": "replaying"}
    return {"status": "no_text"}


@app.post("/api/stop")
async def stop_playback():
    tts_engine.stop()
    return {"status": "stopped"}


@app.post("/api/pause")
async def pause_playback():
    tts_engine.pause()
    return {"status": "paused"}


@app.post("/api/resume")
async def resume_playback():
    tts_engine.resume()
    return {"status": "resumed"}


@app.post("/api/toggle-pause")
async def toggle_pause_playback():
    tts_engine.toggle_pause()
    return {"status": "toggled"}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_websockets.add(websocket)
    # Send initial state
    await websocket.send_json({
        "type": "status",
        "state": current_state,
        "voice": settings.voice,
        "rate": settings.rate,
        "auto_speak": settings.auto_speak,
        "auto_detect_lang": settings.auto_detect_lang,
        "last_spoken": last_spoken_text,
        "active_transcript": watcher.active_file or "Kuzatilmoqda..."
    })
    try:
        while True:
            data = await websocket.receive_text()
            # Handle incoming ping or commands if needed
    except WebSocketDisconnect:
        active_websockets.discard(websocket)

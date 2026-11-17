"""
TTS Engine for Antigravity Voice Chat.
Handles speech synthesis using Edge-TTS, playback via GStreamer AudioPlayer,
and registers MPRIS D-Bus interface for desktop media extensions and media keys.
"""

import asyncio
import os
import tempfile
from typing import Optional, Callable

from core.audio_player import AudioPlayer
from core.mpris_server import MPRISServer
from core.text_processor import transliterate_uzbek_cyrillic


class TTSEngine:
    def __init__(self):
        self.player = AudioPlayer()
        self.mpris = MPRISServer()

        self.is_speaking = False
        self.current_voice = "uz-UZ-SardorNeural"
        self.rate = "+0%"
        self.volume = "+0%"
        self.current_text: Optional[str] = None
        self.on_state_change: Optional[Callable[[str, Optional[str]], None]] = None
        self._playback_lock = asyncio.Lock()

        # Connect player callbacks
        self.player.on_complete = self._on_playback_complete
        self.player.on_state_change = self._on_player_state_change

        # Connect MPRIS D-Bus method callbacks
        self.mpris.on_play_pause = self.toggle_pause
        self.mpris.on_pause = self.pause
        self.mpris.on_play = self.resume
        self.mpris.on_stop = self.stop

    def _on_playback_complete(self):
        self.is_speaking = False
        self.current_text = None
        self.mpris.update_state("Stopped")
        self._notify_state("idle", None)

    def _on_player_state_change(self, player_state: str):
        if player_state == "playing":
            self.mpris.update_state("Playing")
            self._notify_state("speaking", self.current_text)
        elif player_state == "paused":
            self.mpris.update_state("Paused")
            self._notify_state("paused", self.current_text)
        elif player_state == "stopped":
            self.mpris.update_state("Stopped")
            self._notify_state("idle", None)

    def set_voice(self, voice: str):
        self.current_voice = voice

    def set_rate(self, rate_percentage: int):
        sign = "+" if rate_percentage >= 0 else ""
        self.rate = f"{sign}{rate_percentage}%"

    def pause(self):
        """Pauses currently playing speech."""
        if self.player.is_playing and not self.player.is_paused:
            self.player.pause()

    def resume(self):
        """Resumes paused speech from the exact position."""
        if self.player.is_paused:
            self.player.resume()

    def toggle_pause(self):
        """Toggles between pause and resume."""
        if self.player.is_paused:
            self.resume()
        elif self.player.is_playing:
            self.pause()

    def stop(self):
        """Immediately stops speech playback."""
        self.player.stop()
        self.is_speaking = False
        self.current_text = None
        self.mpris.update_state("Stopped")
        self._notify_state("idle", None)

    def _notify_state(self, state: str, text: Optional[str] = None):
        if self.on_state_change:
            try:
                self.on_state_change(state, text)
            except Exception:
                pass

    async def speak(self, text: str, voice: Optional[str] = None) -> bool:
        """
        Synthesizes and plays the provided text.
        Stops previous playback if active.
        """
        if not text or not text.strip():
            return False

        async with self._playback_lock:
            self.stop()

            selected_voice = voice or self.current_voice
            self.is_speaking = True
            self.current_text = text
            self._notify_state("generating", text)

            # Update MPRIS metadata
            artist_label = "Antigravity AI (Sardor)" if "Sardor" in selected_voice else "Antigravity AI (Madina)"
            self.mpris.update_state("Playing", title=text, artist=artist_label)

            temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            temp_path = temp_file.name
            temp_file.close()

            try:
                import edge_tts
                text_to_speak = text
                if "uz-UZ" in selected_voice:
                    text_to_speak = transliterate_uzbek_cyrillic(text_to_speak)

                communicate = edge_tts.Communicate(
                    text=text_to_speak,
                    voice=selected_voice,
                    rate=self.rate,
                    volume=self.volume
                )
                await communicate.save(temp_path)

                if not os.path.exists(temp_path) or os.path.getsize(temp_path) == 0:
                    self.stop()
                    return False

                # Play via GStreamer
                self.player.play(temp_path)
                return True
            except Exception as e:
                print(f"[TTSEngine] Error during speech synthesis: {e}")
                self.stop()
                return False

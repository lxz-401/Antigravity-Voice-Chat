"""
TTS Engine for Antigravity Voice Chat.
Handles speech synthesis using Edge-TTS and audio playback with interrupt support.
"""

import asyncio
import os
import signal
import subprocess
import tempfile
from typing import Optional, Callable


class TTSEngine:
    def __init__(self):
        self.current_process: Optional[subprocess.Popen] = None
        self.is_speaking = False
        self.current_voice = "uz-UZ-SardorNeural"
        self.rate = "+0%"  # e.g., "+20%", "-10%"
        self.volume = "+0%"
        self.on_state_change: Optional[Callable[[str, Optional[str]], None]] = None
        self._playback_lock = asyncio.Lock()

    def set_voice(self, voice: str):
        self.current_voice = voice

    def set_rate(self, rate_percentage: int):
        # Format as '+20%' or '-10%'
        sign = "+" if rate_percentage >= 0 else ""
        self.rate = f"{sign}{rate_percentage}%"

    def stop(self):
        """Immediately stops any currently playing audio."""
        if self.current_process:
            try:
                self.current_process.terminate()
                self.current_process.kill()
            except Exception:
                pass
            self.current_process = None
        self.is_speaking = False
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
            # Stop any ongoing playback
            self.stop()

            selected_voice = voice or self.current_voice
            self.is_speaking = True
            self._notify_state("generating", text)

            # Generate temporary mp3 file
            temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            temp_path = temp_file.name
            temp_file.close()

            try:
                import edge_tts
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=selected_voice,
                    rate=self.rate,
                    volume=self.volume
                )
                await communicate.save(temp_path)

                if not os.path.exists(temp_path) or os.path.getsize(temp_path) == 0:
                    self.is_speaking = False
                    self._notify_state("idle", None)
                    return False

                # Play audio using ffplay
                self._notify_state("speaking", text)
                self.current_process = subprocess.Popen(
                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", temp_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )

                # Wait for ffplay in a background thread without blocking event loop
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, self.current_process.wait)

                return True
            except Exception as e:
                print(f"[TTSEngine] Error during speech synthesis: {e}")
                return False
            finally:
                self.is_speaking = False
                self.current_process = None
                self._notify_state("idle", None)
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception:
                    pass

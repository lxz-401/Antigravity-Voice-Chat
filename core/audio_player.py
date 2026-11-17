"""
GStreamer-based audio player for Antigravity Voice Chat.
Supports asynchronous playback, pause, resume, stop, and EOS detection.
"""

import os
import threading
from typing import Callable, Optional
import gi
gi.require_version('Gst', '1.0')
gi.require_version('GLib', '2.0')
from gi.repository import Gst, GLib

Gst.init(None)


class AudioPlayer:
    def __init__(self):
        self.playbin = Gst.ElementFactory.make("playbin", "audio_player")
        
        # Explicitly use pulsesink for clean, stutter-free playback on PipeWire/PulseAudio/Bluetooth
        sink = Gst.ElementFactory.make("pulsesink", "pulse_sink")
        if sink:
            self.playbin.set_property("audio-sink", sink)

        self.bus = self.playbin.get_bus()
        self.bus.add_signal_watch()
        self.bus.connect("message", self._on_bus_message)

        self.is_playing = False
        self.is_paused = False
        self.current_file: Optional[str] = None
        self.on_complete: Optional[Callable[[], None]] = None
        self.on_state_change: Optional[Callable[[str], None]] = None

    def _on_bus_message(self, bus, message):
        t = message.type
        if t == Gst.MessageType.EOS:
            self._handle_finished()
        elif t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            print(f"[AudioPlayer] GStreamer Error: {err}, {debug}")
            self._handle_finished()

    def _handle_finished(self):
        self.stop()
        if self.on_complete:
            try:
                self.on_complete()
            except Exception:
                pass

    def play(self, file_path: str):
        self.stop()
        abs_path = os.path.abspath(file_path)
        uri = Gst.filename_to_uri(abs_path)

        self.current_file = abs_path
        self.playbin.set_property("uri", uri)
        self.playbin.set_state(Gst.State.PLAYING)
        self.is_playing = True
        self.is_paused = False

        if self.on_state_change:
            self.on_state_change("playing")

    def pause(self):
        if self.is_playing and not self.is_paused:
            self.playbin.set_state(Gst.State.PAUSED)
            self.is_paused = True
            if self.on_state_change:
                self.on_state_change("paused")

    def resume(self):
        if self.is_playing and self.is_paused:
            self.playbin.set_state(Gst.State.PLAYING)
            self.is_paused = False
            if self.on_state_change:
                self.on_state_change("playing")

    def toggle_pause(self):
        if self.is_paused:
            self.resume()
        elif self.is_playing:
            self.pause()

    def stop(self):
        self.playbin.set_state(Gst.State.NULL)
        self.is_playing = False
        self.is_paused = False
        if self.current_file and os.path.exists(self.current_file):
            try:
                os.remove(self.current_file)
            except Exception:
                pass
            self.current_file = None

        if self.on_state_change:
            self.on_state_change("stopped")

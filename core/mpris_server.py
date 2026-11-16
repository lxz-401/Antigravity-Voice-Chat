"""
MPRIS 2.2 D-Bus Server for Antigravity Voice Chat.
Allows Linux media widgets (GNOME/KDE/eww/Waybar), playerctl, and media keys
to see, display, pause, resume, and stop Antigravity voice playback.
"""

import threading
from typing import Callable, Optional
import gi
gi.require_version('Gio', '2.0')
gi.require_version('GLib', '2.0')
from gi.repository import Gio, GLib

MPRIS_XML = """
<node>
  <interface name="org.mpris.MediaPlayer2">
    <property name="CanQuit" type="b" access="read"/>
    <property name="CanRaise" type="b" access="read"/>
    <property name="HasTrackList" type="b" access="read"/>
    <property name="Identity" type="s" access="read"/>
    <property name="SupportedUriSchemes" type="as" access="read"/>
    <property name="SupportedMimeTypes" type="as" access="read"/>
  </interface>
  <interface name="org.mpris.MediaPlayer2.Player">
    <method name="Next"/>
    <method name="Previous"/>
    <method name="Pause"/>
    <method name="PlayPause"/>
    <method name="Stop"/>
    <method name="Play"/>
    <property name="PlaybackStatus" type="s" access="read"/>
    <property name="Rate" type="d" access="readwrite"/>
    <property name="Metadata" type="a{sv}" access="read"/>
    <property name="Volume" type="d" access="readwrite"/>
    <property name="Position" type="x" access="read"/>
    <property name="CanControl" type="b" access="read"/>
    <property name="CanPause" type="b" access="read"/>
    <property name="CanPlay" type="b" access="read"/>
    <property name="CanSeek" type="b" access="read"/>
    <property name="CanGoNext" type="b" access="read"/>
    <property name="CanGoPrevious" type="b" access="read"/>
  </interface>
</node>
"""


class MPRISServer:
    def __init__(self):
        self.status: str = "Stopped"  # "Playing", "Paused", "Stopped"
        self.title: str = "Antigravity AI Ovozli Xabar"
        self.artist: str = "Antigravity AI (Sardor)"
        self.album: str = "Antigravity Voice Chat"

        self.on_play_pause: Optional[Callable[[], None]] = None
        self.on_pause: Optional[Callable[[], None]] = None
        self.on_play: Optional[Callable[[], None]] = None
        self.on_stop: Optional[Callable[[], None]] = None

        self._conn: Optional[Gio.DBusConnection] = None
        self._loop = GLib.MainLoop()
        self._thread: Optional[threading.Thread] = None

        self._start_server()

    def _start_server(self):
        node_info = Gio.DBusNodeInfo.new_for_xml(MPRIS_XML)
        self._conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)

        for iface in node_info.interfaces:
            self._conn.register_object(
                "/org/mpris/MediaPlayer2",
                iface,
                self._handle_method_call,
                self._handle_get_property,
                self._handle_set_property,
            )

        Gio.bus_own_name(
            Gio.BusType.SESSION,
            "org.mpris.MediaPlayer2.antigravity",
            Gio.BusNameOwnerFlags.NONE,
            None, None, None
        )

        self._thread = threading.Thread(target=self._loop.run, name="MPRIS-Loop", daemon=True)
        self._thread.start()

    def _handle_method_call(self, conn, sender, path, iface, method, params, invocation):
        try:
            if method == "PlayPause" and self.on_play_pause:
                self.on_play_pause()
            elif method == "Pause" and self.on_pause:
                self.on_pause()
            elif method == "Play" and self.on_play:
                self.on_play()
            elif method == "Stop" and self.on_stop:
                self.on_stop()
        except Exception as e:
            print(f"[MPRIS] Error executing {method}: {e}")
        invocation.return_value(None)

    def _handle_get_property(self, conn, sender, path, iface, prop):
        if prop == "Identity":
            return GLib.Variant("s", "Antigravity Voice Chat")
        if prop == "PlaybackStatus":
            return GLib.Variant("s", self.status)
        if prop in ("CanControl", "CanPlay", "CanPause"):
            return GLib.Variant("b", True)
        if prop in ("CanQuit", "CanRaise", "HasTrackList", "CanSeek", "CanGoNext", "CanGoPrevious"):
            return GLib.Variant("b", False)
        if prop in ("SupportedUriSchemes", "SupportedMimeTypes"):
            return GLib.Variant("as", ["file"])
        if prop in ("Rate", "Volume"):
            return GLib.Variant("d", 1.0)
        if prop == "Position":
            return GLib.Variant("x", 0)
        if prop == "Metadata":
            meta = {
                "mpris:trackid": GLib.Variant("s", "/org/mpris/MediaPlayer2/Track/1"),
                "xesam:title": GLib.Variant("s", self.title),
                "xesam:artist": GLib.Variant("as", [self.artist]),
                "xesam:album": GLib.Variant("s", self.album),
            }
            return GLib.Variant("a{sv}", meta)
        return None

    def _handle_set_property(self, conn, sender, path, iface, prop, value):
        return True

    def emit_properties_changed(self):
        """Notifies desktop media widgets that playback status or metadata changed."""
        if not self._conn:
            return
        try:
            changed_props = {
                "PlaybackStatus": GLib.Variant("s", self.status),
                "Metadata": GLib.Variant("a{sv}", {
                    "mpris:trackid": GLib.Variant("s", "/org/mpris/MediaPlayer2/Track/1"),
                    "xesam:title": GLib.Variant("s", self.title),
                    "xesam:artist": GLib.Variant("as", [self.artist]),
                    "xesam:album": GLib.Variant("s", self.album),
                })
            }
            invalidated_props = []

            builder = GLib.VariantBuilder(GLib.VariantType("a{sv}"))
            for k, v in changed_props.items():
                builder.add_value(GLib.Variant("{sv}", (k, v)))

            params = GLib.Variant(
                "(sa{sv}as)",
                ("org.mpris.MediaPlayer2.Player", builder.end(), invalidated_props)
            )

            self._conn.emit_signal(
                None,
                "/org/mpris/MediaPlayer2",
                "org.freedesktop.DBus.Properties",
                "PropertiesChanged",
                params
            )
        except Exception as e:
            print(f"[MPRIS] Error emitting PropertiesChanged: {e}")

    def update_state(self, status: str, title: Optional[str] = None, artist: Optional[str] = None):
        """
        status: "Playing", "Paused", or "Stopped"
        """
        self.status = status
        if title:
            # Keep title reasonably short for desktop panel widgets
            clean_title = title.replace("\n", " ").strip()
            self.title = clean_title[:80] + ("..." if len(clean_title) > 80 else "")
        if artist:
            self.artist = artist

        self.emit_properties_changed()

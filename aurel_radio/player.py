"""Native GStreamer internet radio streaming engine with live ICY metadata."""

from __future__ import annotations

import threading
from enum import Enum
from typing import Callable

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst  # noqa: E402

from .browser import resolve_stream_url  # noqa: E402

Gst.init(None)


class PlaybackState(str, Enum):
    IDLE = "idle"
    CONNECTING = "connecting"
    PLAYING = "playing"
    PAUSED = "paused"
    ERROR = "error"


class RadioPlayer:
    """Plays internet radio streams via GStreamer playbin and reports ICY tags on the GLib main loop."""

    def __init__(
        self,
        on_state: Callable[[PlaybackState, str | None], None],
        on_metadata: Callable[[str | None], None],
    ) -> None:
        self._on_state = on_state
        self._on_metadata = on_metadata
        self._volume = 0.75
        self._muted = False
        self._state = PlaybackState.IDLE
        self._current_url: str | None = None
        self._generation = 0

        self._playbin = Gst.ElementFactory.make("playbin", "aurel-radio-player")
        if self._playbin is None:
            raise RuntimeError(
                "GStreamer 'playbin' element not found. Install gst-plugins-base and gst-plugins-good."
            )

        # Audio-only playback (disable video decoding).
        self._playbin.set_property("flags", 0x00000002)
        self._playbin.set_property("volume", self._volume)
        self._playbin.set_property("mute", self._muted)

        bus = self._playbin.get_bus()
        bus.add_signal_watch()
        bus.connect("message::error", self._handle_error)
        bus.connect("message::eos", self._handle_eos)
        bus.connect("message::state-changed", self._handle_state_changed)
        bus.connect("message::buffering", self._handle_buffering)
        bus.connect("message::tag", self._handle_tag)

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def volume(self) -> float:
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    def set_volume(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, float(value)))
        self._playbin.set_property("volume", self._volume)
        if self._volume > 0 and self._muted:
            self._muted = False
            self._playbin.set_property("mute", False)

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        self._playbin.set_property("mute", self._muted)

    def play(self, url: str) -> None:
        self._generation += 1
        gen = self._generation
        self._current_url = url
        self._playbin.set_state(Gst.State.NULL)
        self._emit_metadata(None)
        self._emit_state(PlaybackState.CONNECTING)

        def _resolve_and_start() -> None:
            resolved = resolve_stream_url(url)
            GLib.idle_add(self._start_resolved, gen, resolved)

        threading.Thread(target=_resolve_and_start, daemon=True).start()

    def _start_resolved(self, gen: int, resolved_url: str) -> bool:
        if gen != self._generation:
            return False
        self._playbin.set_property("uri", resolved_url)
        self._playbin.set_property("volume", self._volume)
        self._playbin.set_property("mute", self._muted)
        ret = self._playbin.set_state(Gst.State.PLAYING)
        if ret == Gst.StateChangeReturn.FAILURE:
            self._emit_state(PlaybackState.ERROR, "Could not start radio stream.")
        return False

    def pause(self) -> None:
        if self._state in {PlaybackState.PLAYING, PlaybackState.CONNECTING}:
            self._playbin.set_state(Gst.State.READY)
            self._emit_state(PlaybackState.PAUSED)

    def resume(self) -> None:
        if self._current_url:
            self.play(self._current_url)

    def stop(self) -> None:
        self._generation += 1
        self._playbin.set_state(Gst.State.NULL)
        self._emit_metadata(None)
        self._emit_state(PlaybackState.IDLE)

    def shutdown(self) -> None:
        self.stop()

    def _emit_state(self, state: PlaybackState, error: str | None = None) -> None:
        self._state = state
        self._on_state(state, error)

    def _emit_metadata(self, title: str | None) -> None:
        self._on_metadata(title)

    def _handle_error(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        err, _debug = msg.parse_error()
        self._playbin.set_state(Gst.State.NULL)
        self._emit_state(PlaybackState.ERROR, err.message if err else "Stream connection failed.")

    def _handle_eos(self, _bus: Gst.Bus, _msg: Gst.Message) -> None:
        self._playbin.set_state(Gst.State.NULL)
        self._emit_state(PlaybackState.PAUSED)

    def _handle_buffering(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        percent = msg.parse_buffering()
        if percent < 100 and self._state == PlaybackState.PLAYING:
            self._emit_state(PlaybackState.CONNECTING)
        elif percent >= 100 and self._state == PlaybackState.CONNECTING:
            self._emit_state(PlaybackState.PLAYING)

    def _handle_state_changed(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        if msg.src != self._playbin:
            return
        _old, new_state, _pending = msg.parse_state_changed()
        if new_state == Gst.State.PLAYING:
            self._emit_state(PlaybackState.PLAYING)

    def _handle_tag(self, _bus: Gst.Bus, msg: Gst.Message) -> None:
        taglist = msg.parse_tag()
        ok_title, title = taglist.get_string("title")
        ok_artist, artist = taglist.get_string("artist")
        if ok_title and title and title.strip():
            clean_title = title.strip()
            if ok_artist and artist and artist.strip() and artist.strip().lower() not in clean_title.lower():
                self._emit_metadata(f"{artist.strip()} — {clean_title}")
            else:
                self._emit_metadata(clean_title)

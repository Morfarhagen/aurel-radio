"""Custom Cairo-rendered illuminated analog Studio Amber FM tuner widget."""

from __future__ import annotations

import math
import time

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .models import RadioStation  # noqa: E402
from .player import PlaybackState  # noqa: E402

# Studio Amber palette (normalized RGB tuples)
AMBER = (0.91, 0.61, 0.24)
LED_GREEN = (0.26, 0.88, 0.44)
CRIMSON = (0.78, 0.22, 0.18)


def _hex(value: int) -> tuple[float, float, float]:
    return (
        ((value >> 16) & 0xFF) / 255.0,
        ((value >> 8) & 0xFF) / 255.0,
        (value & 0xFF) / 255.0,
    )


def _rounded_rect(cr: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2.0, h / 2.0)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class TunerWidget(Gtk.DrawingArea):
    """Illuminated analog 88-108 MHz FM tuner rendered in Cairo."""

    BASE_W = 660.0
    BASE_H = 355.0

    def __init__(self) -> None:
        super().__init__()
        self.set_content_width(660)
        self.set_content_height(355)
        self.set_hexpand(True)
        self.set_vexpand(False)
        self.set_draw_func(self._on_draw)

        self._station: RadioStation | None = None
        self._state: PlaybackState = PlaybackState.IDLE
        self._error_message: str | None = None
        self._live_title: str | None = None

        self._display_freq: float = 96.5
        self._target_freq: float = 96.5
        self._anim_timer_id: int | None = None

    def set_station(self, station: RadioStation | None) -> None:
        self._station = station
        self._target_freq = station.dial_frequency if station else 96.5
        self._ensure_animation()
        self.queue_draw()

    def set_playback(self, state: PlaybackState, error_message: str | None = None) -> None:
        self._state = state
        self._error_message = error_message
        self._ensure_animation()
        self.queue_draw()

    def set_live_title(self, title: str | None) -> None:
        self._live_title = title
        self.queue_draw()

    def _ensure_animation(self) -> None:
        needs_anim = (
            abs(self._display_freq - self._target_freq) > 0.02
            or self._state == PlaybackState.CONNECTING
        )
        if needs_anim and self._anim_timer_id is None:
            self._anim_timer_id = GLib.timeout_add(33, self._on_tick)

    def _on_tick(self) -> bool:
        diff = self._target_freq - self._display_freq
        if abs(diff) > 0.02:
            self._display_freq += diff * 0.22
        else:
            self._display_freq = self._target_freq

        self.queue_draw()

        still_needed = (
            abs(self._display_freq - self._target_freq) > 0.02
            or self._state == PlaybackState.CONNECTING
        )
        if not still_needed:
            self._anim_timer_id = None
            return False
        return True

    def _on_draw(self, _area: Gtk.DrawingArea, cr: cairo.Context, width: int, height: int) -> None:
        scale = min(width / self.BASE_W, height / self.BASE_H)
        ox = (width - self.BASE_W * scale) / 2.0
        oy = (height - self.BASE_H * scale) / 2.0

        cr.save()
        cr.translate(ox, oy)
        cr.scale(scale, scale)
        self._draw_tuner(cr)
        cr.restore()

    def _draw_tuner(self, cr: cairo.Context) -> None:
        is_on_air = self._state == PlaybackState.PLAYING
        is_connecting = self._state == PlaybackState.CONNECTING
        pulse = (0.45 + 0.55 * abs(math.sin(time.monotonic() * 3.0))) if is_connecting else 1.0

        # Outer brushed dark-titanium Studio Amber faceplate
        _rounded_rect(cr, 1, 1, 658, 353, 15)
        pat = cairo.LinearGradient(0, 0, 120, 355)
        pat.add_color_stop_rgb(0.0, *_hex(0x3D3934))
        pat.add_color_stop_rgb(0.5, *_hex(0x2B2825))
        pat.add_color_stop_rgb(1.0, *_hex(0x1E1C1A))
        cr.set_source(pat)
        cr.fill_preserve()

        border = cairo.LinearGradient(0, 0, 0, 355)
        border.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.24)
        border.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.60)
        cr.set_source(border)
        cr.set_line_width(1.1)
        cr.stroke()

        # Horizontal brushed metal texture
        cr.set_line_width(0.6)
        for i in range(172):
            y = 5.0 + i * 2.0
            alpha = 0.036 if i % 5 == 0 else (0.018 if i % 2 == 0 else 0.008)
            cr.set_source_rgba(1.0, 1.0, 1.0, alpha)
            cr.move_to(8, y)
            cr.line_to(652, y)
            cr.stroke()

        # Corner screws
        for sx in (18.0, 642.0):
            for sy in (18.0, 337.0):
                self._draw_screw(cr, sx, sy, 4.5)

        # Header engraving
        self._draw_text(cr, "AUREL  RADIO", 330, 24, 12.0, _hex(0xECE4D8), align="center", bold=True)
        self._draw_text(cr, "FT-1  STEREO FM / STREAM RECEIVER", 330, 39, 7.6, _hex(0x9E9589), align="center")

        # Recessed glass frequency dial window
        _rounded_rect(cr, 34, 56, 592, 134, 10)
        cr.set_source_rgb(*_hex(0x0A0908))
        cr.fill_preserve()
        bezel = cairo.LinearGradient(34, 56, 626, 190)
        bezel.add_color_stop_rgb(0.0, *_hex(0xCFC8BE))
        bezel.add_color_stop_rgb(0.5, *_hex(0x4E4943))
        bezel.add_color_stop_rgb(1.0, *_hex(0xACA498))
        cr.set_source(bezel)
        cr.set_line_width(2.0)
        cr.stroke()

        _rounded_rect(cr, 38, 60, 584, 126, 7)
        dial_bg = cairo.LinearGradient(0, 60, 0, 186)
        dial_bg.add_color_stop_rgb(0.0, *_hex(0x16120D))
        dial_bg.add_color_stop_rgb(0.5, *_hex(0x1D160E))
        dial_bg.add_color_stop_rgb(1.0, *_hex(0x110E0B))
        cr.set_source(dial_bg)
        cr.fill_preserve()

        glow_alpha = 0.24 if is_on_air else (0.16 * pulse if is_connecting else 0.07)
        glow = cairo.RadialGradient(330, 123, 15, 330, 123, 310)
        glow.add_color_stop_rgba(0.0, *AMBER, glow_alpha)
        glow.add_color_stop_rgba(1.0, *AMBER, 0.0)
        cr.set_source(glow)
        cr.fill()

        # Dial top legends
        self._draw_text(cr, "FM  88 - 108 MHz", 54, 79, 8.2, AMBER, alpha=0.80, align="left")

        # ON AIR lamp
        on_air_rgb = CRIMSON if is_on_air else (AMBER if is_connecting else _hex(0x36312C))
        if is_on_air or is_connecting:
            _rounded_rect(cr, 469, 65, 62, 23, 5)
            cr.set_source_rgba(*on_air_rgb, 0.28 * pulse)
            cr.fill()
        _rounded_rect(cr, 472, 68, 56, 17, 3)
        cr.set_source_rgba(*on_air_rgb, 0.92 if is_on_air else (0.72 * pulse if is_connecting else 0.35))
        cr.fill()
        self._draw_text(
            cr,
            "ON AIR",
            500,
            79.5,
            7.6,
            (1.0, 1.0, 1.0) if (is_on_air or is_connecting) else _hex(0x7B746B),
            align="center",
            bold=True,
        )

        # STEREO LED
        self._draw_led(cr, 545, 76.5, is_on_air, LED_GREEN)
        self._draw_text(
            cr,
            "STEREO",
            555,
            79.5,
            7.6,
            _hex(0xF5EFE6) if is_on_air else _hex(0x7B746B),
            align="left",
            bold=True,
        )

        # Frequency scale rail & ticks
        scale_start = 64.0
        scale_end = 596.0
        scale_width = scale_end - scale_start
        cr.set_source_rgba(*AMBER, 0.34)
        cr.set_line_width(1.0)
        cr.move_to(scale_start, 126)
        cr.line_to(scale_end, 126)
        cr.stroke()

        for step in range(41):
            frac = step / 40.0
            x = scale_start + frac * scale_width
            is_major = step % 4 == 0
            is_mid = step % 2 == 0
            tick_h = 14.0 if is_major else (9.0 if is_mid else 5.0)
            if is_major:
                cr.set_source_rgba(*AMBER, 0.85)
                cr.set_line_width(1.3)
            else:
                cr.set_source_rgba(*_hex(0xB8AFA2), 0.42)
                cr.set_line_width(0.8)
            cr.move_to(x, 126 - tick_h)
            cr.line_to(x, 126)
            cr.stroke()
            if is_major:
                freq = 88 + (step // 4) * 2
                self._draw_text(cr, str(freq), x, 105, 9.5, _hex(0xF0E6D6), align="center", bold=True)

        # Signal strength meter & MHz readout
        self._draw_text(cr, "SIGNAL", 54, 169, 7.4, _hex(0x9E9589), align="left", bold=True)
        active_bars = 5 if is_on_air else (int(round(pulse * 3.0)) + 1 if is_connecting else 0)
        for i in range(5):
            bx = 102.0 + i * 11.0
            bar_rgb = (AMBER if i < 4 else LED_GREEN) if i < active_bars else _hex(0x36312C)
            _rounded_rect(cr, bx, 162, 7.5, 8.5, 1.5)
            cr.set_source_rgb(*bar_rgb)
            cr.fill()

        clamped_freq = max(88.0, min(108.0, self._display_freq))
        self._draw_text(cr, f"{clamped_freq:.1f} MHz", 606, 169, 10.5, AMBER, align="right", bold=True)

        # Glowing tuning needle
        needle_x = scale_start + ((clamped_freq - 88.0) / 20.0) * scale_width
        if is_on_air or is_connecting:
            ng = cairo.LinearGradient(needle_x - 6, 0, needle_x + 6, 0)
            ng.add_color_stop_rgba(0.0, *CRIMSON, 0.0)
            ng.add_color_stop_rgba(0.5, *CRIMSON, 0.34)
            ng.add_color_stop_rgba(1.0, *CRIMSON, 0.0)
            cr.set_source(ng)
            cr.rectangle(needle_x - 6, 88, 12, 62)
            cr.fill()

        cr.set_source_rgb(*CRIMSON)
        cr.set_line_width(2.2)
        cr.move_to(needle_x, 88)
        cr.line_to(needle_x, 150)
        cr.stroke()

        cr.arc(needle_x, 126, 3.4, 0, 2 * math.pi)
        cr.set_source_rgb(*_hex(0xFFF0D6))
        cr.fill()

        # Diagonal glass sheen
        cr.new_path()
        cr.move_to(40, 62)
        cr.line_to(255, 62)
        cr.line_to(185, 184)
        cr.line_to(40, 184)
        cr.close_path()
        sheen = cairo.LinearGradient(40, 62, 230, 184)
        sheen.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.085)
        sheen.add_color_stop_rgba(0.6, 1.0, 1.0, 1.0, 0.015)
        sheen.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
        cr.set_source(sheen)
        cr.fill()

        # Lower readout console
        _rounded_rect(cr, 34, 206, 488, 114, 9)
        console_bg = cairo.LinearGradient(0, 206, 0, 320)
        console_bg.add_color_stop_rgb(0.0, *_hex(0x161412))
        console_bg.add_color_stop_rgb(1.0, *_hex(0x211E1B))
        cr.set_source(console_bg)
        cr.fill_preserve()
        cr.set_source_rgb(*_hex(0x4A443C))
        cr.set_line_width(0.8)
        cr.stroke()

        status_label = {
            PlaybackState.PLAYING: "LIVE BROADCAST",
            PlaybackState.CONNECTING: "TUNING / CONNECTING",
            PlaybackState.PAUSED: "PAUSED",
            PlaybackState.ERROR: "SIGNAL ERROR",
            PlaybackState.IDLE: "STANDBY",
        }[self._state]
        self._draw_text(
            cr,
            status_label,
            52,
            228,
            8.2,
            AMBER if is_on_air else _hex(0x9E9589),
            align="left",
            bold=True,
        )

        # Station title (clipped cleanly to console width)
        station_name = self._station.name if self._station else "Select a station"
        cr.save()
        cr.rectangle(52, 234, 452, 32)
        cr.clip()
        self._draw_text(cr, station_name, 52, 256, 20.0, _hex(0xF5EFE6), align="left", bold=True, sans=True)
        cr.restore()

        # Live track / status line
        if self._state == PlaybackState.CONNECTING:
            detail_line = "Connecting to radio stream …"
            detail_rgb = AMBER
        elif self._state == PlaybackState.ERROR and self._error_message:
            detail_line = self._error_message
            detail_rgb = CRIMSON
        elif self._live_title:
            detail_line = self._live_title
            detail_rgb = AMBER
        elif self._station:
            detail_line = self._station.display_subtitle
            detail_rgb = _hex(0xB3AA9E)
        else:
            detail_line = "Pick a station below or explore the Radio Browser directory"
            detail_rgb = _hex(0x8D857B)

        cr.save()
        cr.rectangle(52, 268, 452, 22)
        cr.clip()
        self._draw_text(cr, detail_line, 52, 283, 11.2, detail_rgb, align="left")
        cr.restore()

        signal_text = self._station.signal_description if self._station else "GSTREAMER  /  PIPEWIRE"
        self._draw_text(cr, signal_text, 52, 307, 8.0, _hex(0x8D857B), align="left", bold=True)

        # Right-side rotary tuning knob
        self._draw_tuning_knob(cr, 580, 263, (clamped_freq - 88.0) * 14.0)
        self._draw_text(cr, "TUNING", 580, 328, 7.4, _hex(0x8D857B), align="center", bold=True)

    def _draw_tuning_knob(self, cr: cairo.Context, cx: float, cy: float, angle_deg: float) -> None:
        shadow = cairo.RadialGradient(cx, cy + 4, 24, cx, cy + 4, 42)
        shadow.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 0.65)
        shadow.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
        cr.set_source(shadow)
        cr.arc(cx, cy + 4, 42, 0, 2 * math.pi)
        cr.fill()

        self._draw_disc(cr, cx, cy, 36, _hex(0x8D857B), _hex(0x2F2B27))
        self._draw_disc(cr, cx, cy, 30, _hex(0x45403B), _hex(0x1D1B19))
        cr.arc(cx, cy, 30, 0, 2 * math.pi)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.22)
        cr.set_line_width(0.8)
        cr.stroke()

        cr.save()
        cr.translate(cx, cy)
        cr.rotate(math.radians(angle_deg))
        _rounded_rect(cr, -1.6, -25, 3.2, 10, 1.2)
        cr.set_source_rgb(*AMBER)
        cr.fill()
        cr.restore()

    def _draw_led(
        self,
        cr: cairo.Context,
        cx: float,
        cy: float,
        active: bool,
        rgb: tuple[float, float, float],
    ) -> None:
        if active:
            halo = cairo.RadialGradient(cx, cy, 1, cx, cy, 10)
            halo.add_color_stop_rgba(0.0, *rgb, 0.55)
            halo.add_color_stop_rgba(1.0, *rgb, 0.0)
            cr.set_source(halo)
            cr.arc(cx, cy, 10, 0, 2 * math.pi)
            cr.fill()
        self._draw_disc(cr, cx, cy, 3.8, _hex(0x4D4842), _hex(0x1A1816))
        cr.arc(cx, cy, 2.4, 0, 2 * math.pi)
        cr.set_source_rgb(*(rgb if active else _hex(0x3B3632)))
        cr.fill()

    def _draw_screw(self, cr: cairo.Context, cx: float, cy: float, r: float) -> None:
        self._draw_disc(cr, cx, cy, r, _hex(0x7D766D), _hex(0x2A2724))
        cr.set_source_rgb(*_hex(0x151413))
        cr.set_line_width(0.9)
        cr.move_to(cx - r * 0.55, cy + r * 0.25)
        cr.line_to(cx + r * 0.55, cy - r * 0.25)
        cr.stroke()

    def _draw_disc(
        self,
        cr: cairo.Context,
        cx: float,
        cy: float,
        r: float,
        top_rgb: tuple[float, float, float],
        bottom_rgb: tuple[float, float, float],
    ) -> None:
        pat = cairo.LinearGradient(cx - r, cy - r, cx + r, cy + r)
        pat.add_color_stop_rgb(0.0, *top_rgb)
        pat.add_color_stop_rgb(1.0, *bottom_rgb)
        cr.set_source(pat)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.fill()

    def _draw_text(
        self,
        cr: cairo.Context,
        text: str,
        x: float,
        y: float,
        size: float,
        rgb: tuple[float, float, float],
        *,
        alpha: float = 1.0,
        align: str = "left",
        bold: bool = False,
        sans: bool = False,
    ) -> None:
        family = "Sans" if sans else "Monospace"
        weight = cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL
        cr.select_font_face(family, cairo.FONT_SLANT_NORMAL, weight)
        cr.set_font_size(size)
        ext = cr.text_extents(text)
        tx = x
        if align == "center":
            tx = x - (ext.width / 2.0 + ext.x_bearing)
        elif align == "right":
            tx = x - (ext.width + ext.x_bearing)
        cr.set_source_rgba(*rgb, alpha)
        cr.move_to(tx, y)
        cr.show_text(text)

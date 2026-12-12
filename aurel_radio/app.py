"""GTK4 application shell for AUREL Radio."""

from __future__ import annotations

import threading
from pathlib import Path

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__  # noqa: E402
from .browser import search_radio_browser  # noqa: E402
from .models import RadioStation, StationStore, is_valid_stream_url  # noqa: E402
from .player import PlaybackState, RadioPlayer  # noqa: E402
from .tuner_widget import TunerWidget  # noqa: E402

QUICK_FILTERS: tuple[tuple[str, str | None, str | None], ...] = (
    ("Norway", "NO", None),
    ("Jazz", None, "jazz"),
    ("Classical", None, "classical"),
    ("Rock", None, "rock"),
    ("Ambient", None, "ambient"),
    ("News", None, "news"),
)


class AddStationDialog(Gtk.Window):
    """Modal dialog for adding a custom internet radio station."""

    def __init__(self, parent: Gtk.Window, on_save) -> None:
        super().__init__(transient_for=parent, modal=True, title="Add Radio Station")
        self.set_default_size(420, -1)
        self.set_resizable(False)
        self._on_save = on_save

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(20)
        root.set_margin_bottom(20)
        root.set_margin_start(20)
        root.set_margin_end(20)
        self.set_child(root)

        self._name_entry = self._add_field(root, "Station Name", "NRK Jazz")
        self._url_entry = self._add_field(root, "Stream URL", "https://...")
        self._country_entry = self._add_field(root, "Country (optional)", "Norway")
        self._tags_entry = self._add_field(root, "Genre / Tags (optional)", "Jazz, Acoustic")

        self._error_label = Gtk.Label(xalign=0)
        self._error_label.add_css_class("aurel-error")
        self._error_label.set_visible(False)
        root.append(self._error_label)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        actions.set_halign(Gtk.Align.END)
        actions.set_margin_top(6)
        root.append(actions)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("aurel-tab-btn")
        cancel_btn.connect("clicked", lambda _b: self.close())
        actions.append(cancel_btn)

        save_btn = Gtk.Button(label="Save Station")
        save_btn.add_css_class("aurel-tab-btn")
        save_btn.add_css_class("active")
        save_btn.connect("clicked", self._handle_save)
        actions.append(save_btn)

    def _add_field(self, parent: Gtk.Box, label_text: str, placeholder: str) -> Gtk.Entry:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        lbl = Gtk.Label(label=label_text, xalign=0)
        lbl.add_css_class("aurel-muted")
        entry = Gtk.Entry()
        entry.set_placeholder_text(placeholder)
        entry.connect("activate", self._handle_save)
        box.append(lbl)
        box.append(entry)
        parent.append(box)
        return entry

    def _handle_save(self, _widget) -> None:
        name = self._name_entry.get_text().strip()
        url = self._url_entry.get_text().strip()
        if not name:
            self._show_error("Please enter a station name.")
            return
        if not is_valid_stream_url(url):
            self._show_error("Please enter a valid http:// or https:// stream URL.")
            return
        station = RadioStation(
            name=name,
            stream_url=url,
            country=self._country_entry.get_text().strip(),
            tags=self._tags_entry.get_text().strip(),
            is_favorite=True,
        )
        self._on_save(station)
        self.close()

    def _show_error(self, msg: str) -> None:
        self._error_label.set_text(msg)
        self._error_label.set_visible(True)


class AurelRadioWindow(Gtk.ApplicationWindow):
    """Main window featuring the illuminated analog FM tuner and station browser."""

    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="AUREL Radio")
        self.set_default_size(820, 760)
        self.set_size_request(620, 620)

        self._store = StationStore()
        self._stations: list[RadioStation] = self._store.load()
        self._current_station: RadioStation | None = self._stations[0] if self._stations else None
        self._state = PlaybackState.IDLE
        self._live_title: str | None = None
        self._active_tab = "saved"
        self._search_results: list[RadioStation] = []
        self._search_notice: str | None = None
        self._searching = False

        self._player = RadioPlayer(
            on_state=self._on_player_state,
            on_metadata=self._on_player_metadata,
        )

        self._build_header()
        self._build_body()
        self._install_shortcuts()

        if self._current_station:
            self._tuner.set_station(self._current_station)
        self._refresh_lists()
        self._refresh_transport()

    def _build_header(self) -> None:
        header = Gtk.HeaderBar()
        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        brand = Gtk.Label(label="AUREL RADIO")
        brand.add_css_class("aurel-brand")
        ver = Gtk.Label(label=f"v{__version__}")
        ver.add_css_class("aurel-muted")
        title_box.append(brand)
        title_box.append(ver)
        header.set_title_widget(title_box)
        self.set_titlebar(header)

    def _build_body(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        outer.set_margin_top(16)
        outer.set_margin_bottom(16)
        outer.set_margin_start(20)
        outer.set_margin_end(20)
        self.set_child(outer)

        # Analog illuminated FM tuner
        self._tuner = TunerWidget()
        outer.append(self._tuner)

        # Transport bar
        transport = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        transport.add_css_class("aurel-transport")
        outer.append(transport)

        prev_btn = Gtk.Button(icon_name="media-skip-backward-symbolic")
        prev_btn.add_css_class("aurel-icon-btn")
        prev_btn.set_tooltip_text("Previous station (Ctrl+Left)")
        prev_btn.connect("clicked", lambda _b: self._step_station(-1))
        transport.append(prev_btn)

        self._play_btn = Gtk.Button(icon_name="media-playback-start-symbolic")
        self._play_btn.add_css_class("aurel-play-btn")
        self._play_btn.set_tooltip_text("Play / Pause (Space)")
        self._play_btn.connect("clicked", lambda _b: self._toggle_play())
        transport.append(self._play_btn)

        next_btn = Gtk.Button(icon_name="media-skip-forward-symbolic")
        next_btn.add_css_class("aurel-icon-btn")
        next_btn.set_tooltip_text("Next station (Ctrl+Right)")
        next_btn.connect("clicked", lambda _b: self._step_station(1))
        transport.append(next_btn)

        self._transport_status = Gtk.Label(xalign=0)
        self._transport_status.set_hexpand(True)
        self._transport_status.set_ellipsize(3)  # Pango.EllipsizeMode.END
        self._transport_status.add_css_class("aurel-muted")
        self._transport_status.set_margin_start(6)
        transport.append(self._transport_status)

        self._mute_btn = Gtk.Button(icon_name="audio-volume-high-symbolic")
        self._mute_btn.add_css_class("aurel-icon-btn")
        self._mute_btn.set_tooltip_text("Mute / Unmute")
        self._mute_btn.connect("clicked", self._toggle_mute)
        transport.append(self._mute_btn)

        self._vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 1.0, 0.02)
        self._vol_scale.set_draw_value(False)
        self._vol_scale.set_size_request(110, -1)
        self._vol_scale.set_value(self._player.volume)
        self._vol_scale.connect("value-changed", self._on_volume_changed)
        transport.append(self._vol_scale)

        # Tabs + Add Station bar
        tab_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        outer.append(tab_bar)

        self._saved_tab_btn = Gtk.Button(label="My Stations")
        self._saved_tab_btn.add_css_class("aurel-tab-btn")
        self._saved_tab_btn.add_css_class("active")
        self._saved_tab_btn.connect("clicked", lambda _b: self._set_tab("saved"))
        tab_bar.append(self._saved_tab_btn)

        self._explore_tab_btn = Gtk.Button(label="Explore")
        self._explore_tab_btn.add_css_class("aurel-tab-btn")
        self._explore_tab_btn.connect("clicked", lambda _b: self._set_tab("explore"))
        tab_bar.append(self._explore_tab_btn)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        tab_bar.append(spacer)

        add_btn = Gtk.Button(label="+ Add Station")
        add_btn.add_css_class("aurel-add-btn")
        add_btn.set_tooltip_text("Add custom stream URL (Ctrl+N)")
        add_btn.connect("clicked", lambda _b: self._open_add_dialog())
        tab_bar.append(add_btn)

        # Explore controls (hidden when on My Stations)
        self._explore_controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._explore_controls.set_visible(False)
        outer.append(self._explore_controls)

        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._explore_controls.append(search_row)

        self._search_entry = Gtk.Entry()
        self._search_entry.set_hexpand(True)
        self._search_entry.set_placeholder_text("Search station, genre, or country …")
        self._search_entry.connect("activate", lambda _e: self._run_search(query=self._search_entry.get_text()))
        search_row.append(self._search_entry)

        search_btn = Gtk.Button(label="Search")
        search_btn.add_css_class("aurel-tab-btn")
        search_btn.add_css_class("active")
        search_btn.connect("clicked", lambda _b: self._run_search(query=self._search_entry.get_text()))
        search_row.append(search_btn)

        chips_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._explore_controls.append(chips_box)
        for label, country_code, tag in QUICK_FILTERS:
            chip = Gtk.Button(label=label)
            chip.add_css_class("aurel-chip")
            chip.connect(
                "clicked",
                lambda _b, cc=country_code, tg=tag: self._run_search(query="", country_code=cc, tag=tg),
            )
            chips_box.append(chip)

        # Scrollable station list
        scroller = Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer.append(scroller)

        self._list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        scroller.set_child(self._list_box)

    def _install_shortcuts(self) -> None:
        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", self._on_key_pressed)
        self.add_controller(controller)

    def _on_key_pressed(self, _ctrl, keyval: int, _keycode: int, state: Gdk.ModifierType) -> bool:
        focus = self.get_focus()
        in_entry = isinstance(focus, Gtk.Text) or isinstance(focus, Gtk.Entry)
        ctrl_held = bool(state & Gdk.ModifierType.CONTROL_MASK)

        if ctrl_held and keyval in (Gdk.KEY_q, Gdk.KEY_Q):
            self.close()
            return True
        if ctrl_held and keyval in (Gdk.KEY_n, Gdk.KEY_N):
            self._open_add_dialog()
            return True
        if ctrl_held and keyval in (Gdk.KEY_f, Gdk.KEY_F):
            self._set_tab("explore")
            self._search_entry.grab_focus()
            return True
        if ctrl_held and keyval == Gdk.KEY_Left:
            self._step_station(-1)
            return True
        if ctrl_held and keyval == Gdk.KEY_Right:
            self._step_station(1)
            return True
        if not in_entry and keyval == Gdk.KEY_space:
            self._toggle_play()
            return True
        return False

    def _set_tab(self, tab: str) -> None:
        self._active_tab = tab
        if tab == "saved":
            self._saved_tab_btn.add_css_class("active")
            self._explore_tab_btn.remove_css_class("active")
            self._explore_controls.set_visible(False)
        else:
            self._explore_tab_btn.add_css_class("active")
            self._saved_tab_btn.remove_css_class("active")
            self._explore_controls.set_visible(True)
        self._refresh_lists()

    def _sorted_saved(self) -> list[RadioStation]:
        return sorted(self._stations, key=lambda s: (not s.is_favorite, s.name.lower()))

    def _is_saved(self, station: RadioStation) -> bool:
        key = station.normalized_url
        return any(s.normalized_url == key for s in self._stations)

    def _play_station(self, station: RadioStation) -> None:
        self._current_station = station
        self._live_title = None
        self._tuner.set_station(station)
        self._tuner.set_live_title(None)
        self._player.play(station.stream_url)
        self._refresh_lists()
        self._refresh_transport()

    def _toggle_play(self) -> None:
        if self._state in {PlaybackState.PLAYING, PlaybackState.CONNECTING}:
            self._player.pause()
        elif self._current_station:
            self._player.play(self._current_station.stream_url)
        elif self._stations:
            self._play_station(self._sorted_saved()[0])

    def _step_station(self, delta: int) -> None:
        ordered = self._sorted_saved()
        if not ordered:
            return
        if self._current_station is None:
            self._play_station(ordered[0])
            return
        key = self._current_station.normalized_url
        idx = next((i for i, s in enumerate(ordered) if s.normalized_url == key), 0)
        self._play_station(ordered[(idx + delta) % len(ordered)])

    def _toggle_mute(self, _btn) -> None:
        self._player.set_muted(not self._player.muted)
        self._refresh_transport()

    def _on_volume_changed(self, scale: Gtk.Scale) -> None:
        self._player.set_volume(scale.get_value())
        self._refresh_transport()

    def _on_player_state(self, state: PlaybackState, error: str | None) -> None:
        self._state = state
        self._tuner.set_playback(state, error)
        self._refresh_transport()
        self._refresh_lists()

    def _on_player_metadata(self, title: str | None) -> None:
        self._live_title = title
        self._tuner.set_live_title(title)
        self._refresh_transport()

    def _refresh_transport(self) -> None:
        playing = self._state in {PlaybackState.PLAYING, PlaybackState.CONNECTING}
        self._play_btn.set_icon_name("media-playback-pause-symbolic" if playing else "media-playback-start-symbolic")
        self._mute_btn.set_icon_name(
            "audio-volume-muted-symbolic" if (self._player.muted or self._player.volume == 0) else "audio-volume-high-symbolic"
        )
        if self._current_station:
            if self._state == PlaybackState.CONNECTING:
                text = f"{self._current_station.name} — Connecting …"
            elif self._live_title:
                text = f"{self._current_station.name} — {self._live_title}"
            else:
                text = f"{self._current_station.name}  ({self._current_station.dial_frequency:.1f} MHz)"
            self._transport_status.set_text(text)
        else:
            self._transport_status.set_text("Ready")

    def _open_add_dialog(self) -> None:
        dialog = AddStationDialog(self, self._add_station)
        dialog.present()

    def _add_station(self, station: RadioStation) -> None:
        if not self._is_saved(station):
            self._stations.append(station)
            self._store.save(self._stations)
            self._refresh_lists()

    def _remove_station(self, station: RadioStation) -> None:
        key = station.normalized_url
        self._stations = [s for s in self._stations if s.normalized_url != key]
        self._store.save(self._stations)
        self._refresh_lists()

    def _toggle_favorite(self, station: RadioStation) -> None:
        key = station.normalized_url
        for item in self._stations:
            if item.normalized_url == key:
                item.is_favorite = not item.is_favorite
                break
        self._store.save(self._stations)
        self._refresh_lists()

    def _run_search(
        self,
        *,
        query: str = "",
        country_code: str | None = None,
        tag: str | None = None,
    ) -> None:
        if self._searching:
            return
        self._searching = True
        self._search_notice = "Searching Radio Browser directory …"
        self._refresh_lists()

        def _worker() -> None:
            try:
                results = search_radio_browser(query, country_code=country_code, tag=tag)
                notice = None if results else "No stations matched your search."
                GLib.idle_add(self._on_search_complete, results, notice)
            except Exception:
                GLib.idle_add(
                    self._on_search_complete,
                    [],
                    "Could not reach Radio Browser directory. Check your internet connection.",
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _on_search_complete(self, results: list[RadioStation], notice: str | None) -> bool:
        self._searching = False
        self._search_results = results
        self._search_notice = notice
        self._refresh_lists()
        return False

    def _refresh_lists(self) -> None:
        while (child := self._list_box.get_first_child()) is not None:
            self._list_box.remove(child)

        if self._active_tab == "saved":
            items = self._sorted_saved()
            if not items:
                lbl = Gtk.Label(label="No saved stations yet. Add a station or search under Explore.", xalign=0)
                lbl.add_css_class("aurel-muted")
                self._list_box.append(lbl)
                return
            for station in items:
                self._list_box.append(self._make_station_row(station, saved_tab=True))
        else:
            if self._search_notice:
                lbl = Gtk.Label(label=self._search_notice, xalign=0)
                lbl.add_css_class("aurel-muted")
                self._list_box.append(lbl)
            if not self._search_results and not self._search_notice:
                lbl = Gtk.Label(
                    label="Search thousands of stations via Radio Browser, or click a quick filter above.",
                    xalign=0,
                )
                lbl.add_css_class("aurel-muted")
                self._list_box.append(lbl)
                return
            for station in self._search_results:
                self._list_box.append(self._make_station_row(station, saved_tab=False))

    def _make_station_row(self, station: RadioStation, *, saved_tab: bool) -> Gtk.Box:
        is_current = (
            self._current_station is not None
            and self._current_station.normalized_url == station.normalized_url
        )
        is_playing = is_current and self._state == PlaybackState.PLAYING

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.add_css_class("aurel-station-row")
        if is_current:
            row.add_css_class("playing")

        play_btn = Gtk.Button(
            icon_name="media-playback-pause-symbolic" if is_playing else "media-playback-start-symbolic"
        )
        play_btn.add_css_class("aurel-icon-btn")
        if is_current:
            play_btn.add_css_class("active")
        play_btn.connect(
            "clicked",
            lambda _b, st=station, cur=is_current: self._toggle_play() if cur else self._play_station(st),
        )
        row.append(play_btn)

        text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text_col.set_hexpand(True)
        row.append(text_col)

        top_line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        name_lbl = Gtk.Label(label=station.name, xalign=0)
        name_lbl.set_ellipsize(3)
        name_lbl.add_css_class("aurel-station-name")
        if is_current:
            name_lbl.add_css_class("playing")
        top_line.append(name_lbl)

        if is_playing:
            pill = Gtk.Label(label="LIVE")
            pill.add_css_class("aurel-live-pill")
            top_line.append(pill)
        text_col.append(top_line)

        sub_lbl = Gtk.Label(label=station.display_subtitle, xalign=0)
        sub_lbl.set_ellipsize(3)
        sub_lbl.add_css_class("aurel-station-sub")
        text_col.append(sub_lbl)

        if station.format_badge:
            fmt = Gtk.Label(label=station.format_badge)
            fmt.add_css_class("aurel-format-pill")
            fmt.set_valign(Gtk.Align.CENTER)
            row.append(fmt)

        if saved_tab:
            fav_btn = Gtk.Button(icon_name="starred-symbolic" if station.is_favorite else "non-starred-symbolic")
            fav_btn.add_css_class("aurel-icon-btn")
            if station.is_favorite:
                fav_btn.add_css_class("active")
            fav_btn.set_tooltip_text("Toggle favorite")
            fav_btn.connect("clicked", lambda _b, st=station: self._toggle_favorite(st))
            row.append(fav_btn)

            del_btn = Gtk.Button(icon_name="user-trash-symbolic")
            del_btn.add_css_class("aurel-icon-btn")
            del_btn.set_tooltip_text("Remove station")
            del_btn.connect("clicked", lambda _b, st=station: self._remove_station(st))
            row.append(del_btn)
        else:
            saved = self._is_saved(station)
            save_btn = Gtk.Button(icon_name="emblem-ok-symbolic" if saved else "list-add-symbolic")
            save_btn.add_css_class("aurel-icon-btn")
            if saved:
                save_btn.add_css_class("active")
            save_btn.set_tooltip_text("Remove from My Stations" if saved else "Save to My Stations")
            save_btn.connect(
                "clicked",
                lambda _b, st=station, sv=saved: self._remove_station(st) if sv else self._add_station(st),
            )
            row.append(save_btn)

        return row

    def do_close_request(self) -> bool:
        self._player.shutdown()
        return False


class AurelRadioApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="labs.morfarhagen.aurel-radio",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        settings = Gtk.Settings.get_default()
        if settings:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        css_path = Path(__file__).with_name("style.css")
        if css_path.exists():
            provider = Gtk.CssProvider()
            provider.load_from_path(str(css_path))
            display = Gdk.Display.get_default()
            if display:
                Gtk.StyleContext.add_provider_for_display(
                    display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                )

    def do_activate(self) -> None:
        win = self.props.active_window
        if not win:
            win = AurelRadioWindow(self)
        win.present()


def main(argv: list[str] | None = None) -> int:
    app = AurelRadioApp()
    return app.run(argv or [])

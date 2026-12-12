# AGENTS.md – AUREL Radio (Linux)

## Project Overview
**AUREL Radio** is an open-source, lightweight retro internet radio player for Linux (targeting CachyOS / Arch Linux and modern Wayland/PipeWire desktops), developed by **Morfarhagen Labs**.
- **Platform:** Linux (GTK4 + Cairo + GStreamer, native Wayland & PipeWire)
- **Language:** Python 3.10+ (zero pip dependencies — uses system PyGObject / GTK4 / GStreamer packages)
- **Visual Identity:** Studio Amber retro hi-fi FM tuner (`FT-1 STEREO FM / STREAM RECEIVER`)
- **User Data:** `~/.config/aurel-radio/stations.json` (XDG Base Directory compliant)

## Repository Layout
- `aurel_radio/`
  - `__main__.py` — Application entrypoint (`python3 -m aurel_radio`)
  - `models.py` — `RadioStation` data model, curated starter stations, XDG JSON persistence
  - `browser.py` — Radio Browser API search client (`urllib.request`) and `.m3u`/`.pls` stream resolver
  - `player.py` — Native GStreamer (`playbin`) audio streaming engine with live ICY metadata extraction
  - `tuner_widget.py` — Custom Cairo-rendered illuminated analog FM tuner (`88–108 MHz`, needle, `ON AIR`, `STEREO`, signal bars, rotary knob)
  - `app.py` — GTK4 `Gtk.Application` UI (Tuner, Transport bar, My Stations, Explore/Search, Add Station dialog)
  - `style.css` — Studio Amber dark theme stylesheet
- `packaging/`
  - `PKGBUILD` — Arch Linux / CachyOS package build script (`makepkg -si`)
  - `install-cachyos.sh` — Quick installer for CachyOS / Arch Linux
  - `aurel-radio.desktop` & `aurel-radio.svg` — Desktop entry and SVG icon
- `tests/` — Unit tests runnable on any platform (`python3 -m unittest discover -s tests`)

## Verification
- Unit tests: `python3 -m unittest discover -s tests`
- Syntax check: `python3 -m py_compile aurel_radio/*.py`
- Run on Linux: `python3 -m aurel_radio`

## Collaboration & Git Workflow (Morfarhagen Labs)
- Always work on a dedicated feature branch (never push directly to `main`).
- Open a Pull Request against `main`; do not merge without the project owner's approval.
- Keep source code, technical documentation, and commit messages in **English**.
- Never commit secrets, API keys, or personal credentials.

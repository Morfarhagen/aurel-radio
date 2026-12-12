# AUREL Radio

A lightweight, retro-styled internet radio player for Linux built with **Python**, **GTK4**, **Cairo**, and **GStreamer** — designed by **Morfarhagen Labs** in the **Studio Amber** hi-fi aesthetic.

![AUREL Radio running on CachyOS](screenshots/main.png)

## Features
- **Illuminated Analog FM Tuner (`FT-1`):** Backlit `88–108 MHz` frequency dial, smoothly gliding crimson tuning needle, `ON AIR` lamp, `STEREO` LED, signal strength meter, live ICY track title readout, and tactile rotary tuning knob.
- **Native Linux Audio (GStreamer + PipeWire):** Plays AAC, MP3, FLAC, Ogg Opus/Vorbis, and HLS streams natively, including live ICY stream metadata and `.m3u`/`.pls` playlist resolution.
- **Curated Starter Stations:** Ships with Norwegian and international stations (NRK P1, P2, P3, P13, Klassisk, Jazz, Radio Paradise, SomaFM Groove Salad, FIP, Jazz24).
- **Global Radio Directory Search:** Search thousands of stations worldwide via the open [Radio Browser API](https://www.radio-browser.info/) with quick-filter chips (Norway, Jazz, Classical, Rock, Ambient, News).
- **Custom Stations & Favorites:** Add any `http://` or `https://` stream URL and star your favorites. Saved locally in `~/.config/aurel-radio/stations.json`.
- **Zero Pip Dependencies:** Runs purely on standard system packages.

## Installation

### Prebuilt Packages (GitHub Releases)
Download the latest release package from [GitHub Releases](https://github.com/Morfarhagen/aurel-radio/releases):
- **CachyOS / Arch Linux:** `sudo pacman -U aurel-radio-*-any.pkg.tar.zst`
- **Ubuntu / Debian / Mint:** `sudo apt install ./aurel-radio_*_all.deb`
- **Fedora:** `sudo dnf install ./aurel-radio-*.noarch.rpm`

### CachyOS / Arch Linux from Source

#### Option 1: Quick Install Script
```bash
git clone https://github.com/Morfarhagen/aurel-radio.git
cd aurel-radio
./packaging/install-cachyos.sh
```

#### Option 2: Arch / CachyOS `PKGBUILD`
```bash
git clone https://github.com/Morfarhagen/aurel-radio.git
cd aurel-radio/packaging
makepkg -si
```

#### Option 3: Run directly from source
```bash
sudo pacman -S --needed python python-gobject python-cairo gtk4 gstreamer gst-plugins-base gst-plugins-good gst-plugins-bad gst-plugins-ugly gst-libav
git clone https://github.com/Morfarhagen/aurel-radio.git
cd aurel-radio
python3 -m aurel_radio
```

### Flatpak (Local Build / Flathub)
See [packaging/flatpak/README.md](packaging/flatpak/README.md) for building locally with `flatpak-builder` or submitting to Flathub (`no.morfarhagen.AurelRadio`).

## Keyboard Shortcuts
- `Space` — Play / Pause
- `Ctrl+Left` / `Ctrl+Right` — Previous / Next saved station
- `Ctrl+F` — Jump to Explore search
- `Ctrl+N` — Add custom station
- `Ctrl+Q` — Quit

## License
MIT License — see [LICENSE](LICENSE). Contributions and pull requests are welcome!

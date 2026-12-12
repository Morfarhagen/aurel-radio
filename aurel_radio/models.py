"""Data models, curated starter presets, and XDG JSON persistence for AUREL Radio."""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlparse


def is_valid_stream_url(raw: str) -> bool:
    """Return True if raw is a valid http:// or https:// URL with a hostname."""
    trimmed = raw.strip()
    if not trimmed:
        return False
    parsed = urlparse(trimmed)
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)


@dataclass
class RadioStation:
    name: str
    stream_url: str
    country: str = ""
    tags: str = ""
    codec: str = ""
    bitrate: int = 0
    is_favorite: bool = False
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    @property
    def normalized_url(self) -> str:
        return self.stream_url.strip().lower()

    @property
    def display_subtitle(self) -> str:
        parts = [p.strip() for p in (self.country, self.tags) if p and p.strip()]
        return " · ".join(parts) if parts else "Internet Radio"

    @property
    def signal_description(self) -> str:
        parts = ["LIVE"]
        clean_codec = self.codec.strip().upper()
        if clean_codec:
            parts.append(clean_codec)
        if self.bitrate > 0:
            parts.append(f"{self.bitrate} kbps")
        return "  /  ".join(parts)

    @property
    def format_badge(self) -> str:
        clean_codec = self.codec.strip().upper()
        if clean_codec and self.bitrate > 0:
            return f"{clean_codec} · {self.bitrate}k"
        if clean_codec:
            return clean_codec
        if self.bitrate > 0:
            return f"{self.bitrate}k"
        return ""

    @property
    def dial_frequency(self) -> float:
        """Deterministic FM dial frequency in [88.1, 107.7] MHz derived from station name."""
        acc = 0
        for byte in self.name.encode("utf-8"):
            acc = (acc * 31 + byte) & 0x7FFF
        return round(88.1 + (acc % 99) * 0.2, 1)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> RadioStation | None:
        name = str(data.get("name", "")).strip()
        stream_url = str(data.get("stream_url", "")).strip()
        if not name or not is_valid_stream_url(stream_url):
            return None
        try:
            bitrate = max(0, int(data.get("bitrate", 0) or 0))
        except (TypeError, ValueError):
            bitrate = 0
        return cls(
            id=str(data.get("id") or uuid.uuid4()),
            name=name,
            stream_url=stream_url,
            country=str(data.get("country", "") or "").strip(),
            tags=str(data.get("tags", "") or "").strip(),
            codec=str(data.get("codec", "") or "").strip(),
            bitrate=bitrate,
            is_favorite=bool(data.get("is_favorite", False)),
        )


def default_presets() -> list[RadioStation]:
    """Curated Norwegian and international hi-fi starter stations."""
    return [
        RadioStation(
            name="NRK P1",
            stream_url="https://lyd.nrk.no/nrk_radio_p1_ostlandssendingen_aac_h",
            country="Norway",
            tags="News, Music",
            codec="AAC",
            bitrate=192,
            is_favorite=True,
        ),
        RadioStation(
            name="NRK P2",
            stream_url="https://lyd.nrk.no/nrk_radio_p2_aac_h",
            country="Norway",
            tags="Culture, Society",
            codec="AAC",
            bitrate=192,
            is_favorite=True,
        ),
        RadioStation(
            name="NRK P3",
            stream_url="https://lyd.nrk.no/nrk_radio_p3_aac_h",
            country="Norway",
            tags="Pop, Indie, New Music",
            codec="AAC",
            bitrate=192,
            is_favorite=True,
        ),
        RadioStation(
            name="NRK P13",
            stream_url="https://lyd.nrk.no/nrk_radio_p13_aac_h",
            country="Norway",
            tags="Rock, Alternative",
            codec="AAC",
            bitrate=192,
            is_favorite=True,
        ),
        RadioStation(
            name="NRK Klassisk",
            stream_url="https://lyd.nrk.no/nrk_radio_klassisk_aac_h",
            country="Norway",
            tags="Classical",
            codec="AAC",
            bitrate=192,
            is_favorite=True,
        ),
        RadioStation(
            name="NRK Jazz",
            stream_url="https://lyd.nrk.no/nrk_radio_jazz_aac_h",
            country="Norway",
            tags="Jazz",
            codec="AAC",
            bitrate=192,
            is_favorite=True,
        ),
        RadioStation(
            name="Radio Paradise",
            stream_url="https://stream.radioparadise.com/aac-320",
            country="USA",
            tags="Eclectic, Hi-Fi, Rock",
            codec="AAC",
            bitrate=320,
            is_favorite=True,
        ),
        RadioStation(
            name="SomaFM Groove Salad",
            stream_url="https://ice2.somafm.com/groovesalad-256-mp3",
            country="USA",
            tags="Ambient, Downtempo",
            codec="MP3",
            bitrate=256,
            is_favorite=False,
        ),
        RadioStation(
            name="FIP",
            stream_url="https://icecast.radiofrance.fr/fip-hifi.aac",
            country="France",
            tags="Eclectic, Jazz, World",
            codec="AAC",
            bitrate=192,
            is_favorite=False,
        ),
        RadioStation(
            name="Jazz24",
            stream_url="https://live.wostreaming.net/direct/ppm-jazz24aac-ibc1",
            country="USA",
            tags="Jazz",
            codec="AAC",
            bitrate=128,
            is_favorite=False,
        ),
    ]


class StationStore:
    """Persists saved stations to XDG_CONFIG_HOME/aurel-radio/stations.json."""

    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            xdg = os.environ.get("XDG_CONFIG_HOME")
            base = Path(xdg) if xdg else Path.home() / ".config"
            path = base / "aurel-radio" / "stations.json"
        self.path = path

    def load(self) -> list[RadioStation]:
        if not self.path.exists():
            return default_presets()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                return default_presets()
            stations = [s for item in raw if isinstance(item, dict) and (s := RadioStation.from_dict(item))]
            return stations
        except (OSError, json.JSONDecodeError):
            return default_presets()

    def save(self, stations: list[RadioStation]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps([s.to_dict() for s in stations], indent=2, ensure_ascii=False)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(payload, encoding="utf-8")
        tmp.replace(self.path)

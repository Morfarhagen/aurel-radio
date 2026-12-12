"""Zero-dependency Radio Browser API client and .m3u/.pls stream URL resolver."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from . import __version__
from .models import RadioStation, is_valid_stream_url

RADIO_BROWSER_HOSTS = (
    "https://de1.api.radio-browser.info",
    "https://fi1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
)

USER_AGENT = f"AUREL-Radio/{__version__} (Linux)"


def parse_playlist_stream_url(text: str, extension: str) -> str | None:
    """Extract the first valid http/https stream URL from M3U or PLS playlist text."""
    ext = extension.lower().lstrip(".")
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        candidate = line
        if ext == "pls":
            if not line.lower().startswith("file") or "=" not in line:
                continue
            candidate = line.split("=", 1)[1].strip()
        if is_valid_stream_url(candidate):
            return candidate
    return None


def resolve_stream_url(url: str, timeout: float = 8.0) -> str:
    """Resolve .m3u or .pls playlist URLs to their underlying direct audio stream URL."""
    trimmed = url.strip()
    parsed = urllib.parse.urlparse(trimmed)
    path_lower = parsed.path.lower()
    if path_lower.endswith(".m3u8"):
        # HLS manifests are played natively by GStreamer.
        return trimmed
    if not (path_lower.endswith(".m3u") or path_lower.endswith(".pls")):
        return trimmed

    ext = "pls" if path_lower.endswith(".pls") else "m3u"
    req = urllib.request.Request(trimmed, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(65536)
        text = data.decode("utf-8", errors="replace")
        resolved = parse_playlist_stream_url(text, ext)
        return resolved or trimmed
    except (OSError, urllib.error.URLError):
        return trimmed


def search_radio_browser(
    query: str = "",
    *,
    country_code: str | None = None,
    tag: str | None = None,
    limit: int = 36,
    timeout: float = 10.0,
) -> list[RadioStation]:
    """Search the public Radio Browser directory with automatic mirror fallback."""
    params: dict[str, str] = {
        "limit": str(limit),
        "order": "votes",
        "reverse": "true",
        "hidebroken": "true",
    }
    if query.strip():
        params["name"] = query.strip()
    if country_code and country_code.strip():
        params["countrycode"] = country_code.strip().upper()
    if tag and tag.strip():
        params["tag"] = tag.strip().lower()

    encoded = urllib.parse.urlencode(params)
    last_error: Exception = RuntimeError("Could not reach Radio Browser directory.")

    for host in RADIO_BROWSER_HOSTS:
        endpoint = f"{host}/json/stations/search?{encoded}"
        req = urllib.request.Request(endpoint, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if not (200 <= resp.status < 300):
                    continue
                payload = json.loads(resp.read().decode("utf-8"))
            if not isinstance(payload, list):
                continue

            seen: set[str] = set()
            results: list[RadioStation] = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name", "") or "").strip()
                resolved = str(item.get("url_resolved") or item.get("url") or "").strip()
                if not name or not is_valid_stream_url(resolved):
                    continue
                key = resolved.lower()
                if key in seen:
                    continue
                seen.add(key)

                raw_tags = str(item.get("tags", "") or "")
                clean_tags = ", ".join(
                    t.strip() for t in raw_tags.split(",") if t.strip()
                )[:60]
                try:
                    bitrate = max(0, int(item.get("bitrate", 0) or 0))
                except (TypeError, ValueError):
                    bitrate = 0

                results.append(
                    RadioStation(
                        name=name,
                        stream_url=resolved,
                        country=str(item.get("country", "") or "").strip(),
                        tags=clean_tags,
                        codec=str(item.get("codec", "") or "").strip(),
                        bitrate=bitrate,
                        is_favorite=False,
                    )
                )
            return results
        except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
            last_error = exc

    raise last_error

"""Unit tests for AUREL Radio core models, persistence, and playlist parsing."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from aurel_radio.browser import parse_playlist_stream_url
from aurel_radio.models import RadioStation, StationStore, default_presets, is_valid_stream_url


class TestRadioModels(unittest.TestCase):
    def test_valid_stream_urls(self) -> None:
        self.assertTrue(is_valid_stream_url("https://lyd.nrk.no/nrk_radio_p1_ostlandssendingen_aac_h"))
        self.assertTrue(is_valid_stream_url("http://example.com:8000/stream"))
        self.assertFalse(is_valid_stream_url(""))
        self.assertFalse(is_valid_stream_url("ftp://example.com/stream"))
        self.assertFalse(is_valid_stream_url("not-a-url"))

    def test_default_presets_are_valid(self) -> None:
        presets = default_presets()
        self.assertGreaterEqual(len(presets), 8)
        for station in presets:
            self.assertTrue(station.name)
            self.assertTrue(is_valid_stream_url(station.stream_url))
            self.assertGreaterEqual(station.dial_frequency, 88.1)
            self.assertLessEqual(station.dial_frequency, 107.9)

    def test_dial_frequency_is_deterministic(self) -> None:
        a = RadioStation(name="NRK Jazz", stream_url="https://lyd.nrk.no/nrk_radio_jazz_aac_h")
        b = RadioStation(name="NRK Jazz", stream_url="https://lyd.nrk.no/nrk_radio_jazz_aac_h")
        self.assertEqual(a.dial_frequency, b.dial_frequency)

    def test_station_store_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stations.json"
            store = StationStore(path=path)
            # First load falls back to presets when file does not exist
            self.assertEqual(len(store.load()), len(default_presets()))

            custom = [
                RadioStation(
                    name="Test FM",
                    stream_url="https://stream.example.org/live.aac",
                    country="Norway",
                    tags="Jazz, Chill",
                    codec="AAC",
                    bitrate=192,
                    is_favorite=True,
                )
            ]
            store.save(custom)
            loaded = store.load()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].name, "Test FM")
            self.assertEqual(loaded[0].bitrate, 192)
            self.assertTrue(loaded[0].is_favorite)

    def test_parse_m3u_and_pls_playlists(self) -> None:
        m3u = "#EXTM3U\n#EXTINF:-1,NRK P2\nhttps://lyd.nrk.no/nrk_radio_p2_aac_h\n"
        self.assertEqual(
            parse_playlist_stream_url(m3u, "m3u"),
            "https://lyd.nrk.no/nrk_radio_p2_aac_h",
        )

        pls = "[playlist]\nNumberOfEntries=1\nFile1=https://ice2.somafm.com/groovesalad-256-mp3\nTitle1=SomaFM\n"
        self.assertEqual(
            parse_playlist_stream_url(pls, "pls"),
            "https://ice2.somafm.com/groovesalad-256-mp3",
        )

        self.assertIsNone(parse_playlist_stream_url("#EXTM3U\n/local/file.mp3\n", "m3u"))


if __name__ == "__main__":
    unittest.main()

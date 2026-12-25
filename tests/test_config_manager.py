import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from config_manager import (ConfigError, load_studio, load_track, load_tracks,
                            load_tts, track_voice_id)


class ConfigManagerTests(unittest.TestCase):
    def test_load_studio_routes_three_tracks(self):
        studio = load_studio()
        self.assertEqual(studio["routes"]["tracks"], ["shanhai", "kandong", "xinli"])

    def test_load_all_tracks_matches_studio_routes(self):
        tracks = load_tracks()
        self.assertEqual(list(tracks), ["shanhai", "kandong", "xinli"])

    def test_track_shapes_and_voice_ids(self):
        self.assertEqual(load_track("shanhai")["video"]["aspect_ratio"], "9:16")
        self.assertEqual(load_track("kandong")["video"]["duration_seconds"]["min"], 120)
        self.assertEqual(load_track("xinli")["story"]["default_blocks"], 7)
        self.assertEqual(track_voice_id("shanhai"), "fff33f31-60a3-4967-9470-ccb742eae244")
        self.assertEqual(track_voice_id("kandong"), "bec2109a-5e50-4fbf-a2a3-e8f1624899be")
        self.assertEqual(track_voice_id("xinli"), "a3158572-0aeb-4e47-ba7f-ae7a5fbbfe0f")

    def test_tts_config_is_generic(self):
        tts = load_tts()
        self.assertEqual(tts["provider"], "tts")
        self.assertTrue(tts["credentials"]["never_in_repo"])

    def test_missing_track_raises(self):
        with self.assertRaises(ConfigError):
            load_track("not-a-track")


if __name__ == "__main__":
    unittest.main()

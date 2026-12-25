import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from track_router import AmbiguousTrackError, identify_track, resolve_track


class TrackRouterTests(unittest.TestCase):
    def test_shanhai_triggers(self):
        self.assertEqual(resolve_track("做一期山海经异兽的视频")[0], "shanhai")

    def test_kandong_triggers(self):
        self.assertEqual(resolve_track("用博弈论讲一下囚徒困境")[0], "kandong")

    def test_xinli_triggers(self):
        self.assertEqual(resolve_track("讲一个哲思话题，关于他人即地狱")[0], "xinli")

    def test_no_match_returns_none(self):
        track_id, hits = resolve_track("今天天气不错")
        self.assertIsNone(track_id)
        self.assertEqual(hits, [])

    def test_ambiguous_raises(self):
        with self.assertRaises(AmbiguousTrackError):
            resolve_track("用民间故事讲一个哲思道理")

    def test_identify_returns_all_matches(self):
        hits = identify_track("用民间故事讲一个哲思道理")
        self.assertEqual([track for track, _ in hits], ["shanhai", "xinli"])


if __name__ == "__main__":
    unittest.main()

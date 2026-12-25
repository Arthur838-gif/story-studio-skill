import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from asset_registry import add_version, current, input_hash, mark_invalid, regenerate_one


class AssetRegistryTests(unittest.TestCase):
    def test_versions_never_overwrite(self):
        assets = []
        assets = add_version(assets, "scene_01", "image", "images", "shot01-v1.webp", "h1")
        assets = add_version(assets, "scene_01", "image", "images", "shot01-v2.webp", "h2")
        self.assertEqual(len(assets), 2)
        self.assertEqual(current(assets, "scene_01")["file_path"], "shot01-v2.webp")
        self.assertEqual(assets[0]["file_path"], "shot01-v1.webp")

    def test_regenerate_one_adds_version(self):
        assets = add_version([], "scene_01", "image", "images", "shot01-v1.webp", "h1")
        assets, latest = regenerate_one(assets, "scene_01", "shot01-v2.webp", "h2")
        self.assertEqual(latest["version"], 2)
        self.assertEqual(len([a for a in assets if a["asset_id"] == "scene_01"]), 2)

    def test_mark_invalid_keeps_history(self):
        assets = add_version([], "scene_01", "image", "images", "shot01-v1.webp", "h1")
        assets = mark_invalid(assets, "scene_01")
        self.assertEqual(assets[0]["status"], "invalid")
        self.assertEqual(len(assets), 1)

    def test_input_hash_is_stable_and_sensitive(self):
        self.assertEqual(input_hash("a", 1), input_hash("a", 1))
        self.assertNotEqual(input_hash("a", 1), input_hash("a", 2))


if __name__ == "__main__":
    unittest.main()

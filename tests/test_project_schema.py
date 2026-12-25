import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from project_schema import SCHEMA_VERSION, create_project, migrate_v1_to_v2, validate_project


class ProjectSchemaTests(unittest.TestCase):
    def test_create_project_v2(self):
        project = create_project("project_001", "shanhai")
        self.assertEqual(project["schema_version"], SCHEMA_VERSION)
        self.assertEqual(project["track_id"], "shanhai")
        self.assertEqual(validate_project(project), [])

    def test_migration_preserves_legacy_fields(self):
        v1 = {
            "schema_version": 1,
            "project_name": "山海测试",
            "track": "biography",
            "writing_profile": "yuling-characterstory",
            "style_id": "historical-comic",
            "progress": {"writing": "verified", "voice": "pending"},
            "artifacts": {"manuscript": {"path": "manuscript.txt", "sha256": "abc"}},
            "issues": ["待配音"],
        }
        v2 = migrate_v1_to_v2(v1)
        self.assertEqual(v2["schema_version"], 2)
        self.assertEqual(v2["track_id"], "biography")
        self.assertEqual(v2["stage_status"]["writing"], "已确认")
        self.assertEqual(v2["confirmed_decisions"]["style_id"], "historical-comic")
        self.assertEqual(v2["legacy"]["artifacts"], v1["artifacts"])
        self.assertEqual(validate_project(v2), [])

    def test_validation_reports_bad_stage_and_asset(self):
        project = create_project("p2", "kandong")
        project["stage_status"] = {"bogus": "进行中"}
        project["assets"] = [{"asset_id": "a1", "asset_type": "audio", "version": 1, "file_path": "x.mp3", "status": "valid"},
                             {"asset_id": "a1", "asset_type": "audio", "version": 1, "file_path": "y.mp3", "status": "valid"}]
        errors = validate_project(project)
        self.assertIn("unknown stage: bogus", errors)
        self.assertTrue(any("duplicate asset version" in e for e in errors))


if __name__ == "__main__":
    unittest.main()

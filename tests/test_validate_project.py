import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "validate_project.py"


class ValidateProjectTests(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *args],
                              capture_output=True, text=True)

    def test_missing_project_dir(self):
        result = self._run("--project", str(Path(tempfile.gettempdir()) / "no-such-project"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("项目目录不存在", result.stdout)

    def test_empty_project_reports_contract_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self._run("--project", tmp)
            self.assertIn("项目检查报告", result.stdout)
            self.assertIn("检查结果：未通过", result.stdout)
            self.assertEqual(result.returncode, 1)

    def test_delivery_manifest_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project_001"
            project.mkdir()
            (project / "STORY_PROJECT.json").write_text(
                json.dumps({"schema_version": 2, "project_id": "project_001",
                            "track_id": "shanhai", "stage_status": {}, "assets": []},
                           ensure_ascii=False),
                encoding="utf-8",
            )
            (project / "voice.mp3").write_text("not-audio", encoding="utf-8")
            delivery = Path(tmp) / "delivery"
            result = self._run("--project", str(project), "--delivery", str(delivery))
            self.assertTrue((delivery / "manifest.json").is_file())
            self.assertTrue((delivery / "final").is_dir())


if __name__ == "__main__":
    unittest.main()

import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from scripts.tts.tts_provider import TtsServiceProvider, _map_error_code


class TtsServiceProviderTests(unittest.TestCase):
    def test_missing_key_reports_not_configured(self):
        provider = TtsServiceProvider(api_key="", auth_env="MOSS_API_KEY")
        result = provider.synthesize("你好", "v1", "/tmp/out.mp3")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "not_configured")

    def test_success_downloads_and_probes(self):
        provider = TtsServiceProvider(api_key="test-key")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.mp3"
            with patch.object(provider, "_post_json", return_value=(200, {"url": "https://cdn/out.mp3"})), \
                 patch.object(provider, "_download", side_effect=lambda url, path: Path(path).write_bytes(b"mp3")), \
                 patch.object(provider, "_probe_duration", return_value=1.5):
                result = provider.synthesize("你好", "v1", str(out))
            self.assertTrue(result.success)
            self.assertEqual(result.duration, 1.5)
            self.assertEqual(result.provider, "tts")
            self.assertTrue(out.is_file())

    def test_network_error_is_reported(self):
        provider = TtsServiceProvider(api_key="test-key")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.mp3"
            with patch.object(provider, "_post_json", side_effect=urllib.error.URLError("down")):
                result = provider.synthesize("你好", "v1", str(out))
            self.assertFalse(result.success)
            self.assertEqual(result.error_code, "network_error")

    def test_error_mapping(self):
        self.assertEqual(_map_error_code(401, None), "auth_error")
        self.assertEqual(_map_error_code(429, None), "rate_limited")
        self.assertEqual(_map_error_code(None, "voice_not_found"), "voice_not_found")

    def test_design_voice_missing_key(self):
        provider = TtsServiceProvider(api_key="", auth_env="MOSS_API_KEY")
        result = provider.design_voice("设计一位说书人音色", "试听文本")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "not_configured")

    def test_design_voice_success_extracts_voice_id(self):
        provider = TtsServiceProvider(api_key="test-key")
        with patch.object(provider, "_post_json",
                          return_value=(200, {"voice_id": "voice-abc"})) as post:
            result = provider.design_voice("设计一位说书人音色", "试听文本")
        self.assertTrue(result.success)
        self.assertEqual(result.voice_id, "voice-abc")
        self.assertEqual(result.model, "moss-voice-design-2.0")
        body = post.call_args[0][0]
        self.assertEqual(body["model"], "moss-voice-design-2.0")
        self.assertEqual(body["instruction"], "设计一位说书人音色")
        self.assertEqual(body["input"], "试听文本")
        self.assertTrue(body["create_voice"])

    def test_design_voice_missing_voice_id_is_bad_response(self):
        provider = TtsServiceProvider(api_key="test-key")
        with patch.object(provider, "_post_json", return_value=(200, {"status": "ok"})):
            result = provider.design_voice("设计一位说书人音色", "试听文本")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "bad_response")

    def test_design_voice_empty_instruction(self):
        provider = TtsServiceProvider(api_key="test-key")
        result = provider.design_voice("  ", "试听文本")
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, "bad_request")


if __name__ == "__main__":
    unittest.main()

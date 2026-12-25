import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from scripts.tts.base import TTSProvider, TTSResult
from scripts.tts.manager import TTSManager
from scripts.tts.provided_audio_provider import ProvidedAudioProvider


class MockProvider(TTSProvider):
    name = "mock"

    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def synthesize(self, text, voice_id, output_path, **kwargs):
        self.calls.append((text, voice_id, output_path))
        result = self.results.pop(0)
        if result.success:
            Path(output_path).write_text("mock-audio", encoding="utf-8")
        return result

    def check_connection(self):
        return {"provider": self.name, "ready": True}

    def get_supported_features(self):
        return {"mock"}


class TTSManagerTests(unittest.TestCase):
    def test_resolves_voice_from_track_and_writes_metadata(self):
        provider = MockProvider([TTSResult(True, "x", 1.25, "mock", "bec2109a-5e50-4fbf-a2a3-e8f1624899be")])
        manager = TTSManager(providers={"tts": provider})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "voice.mp3"
            result = manager.synthesize("测试文本", str(out), track_id="kandong")
            self.assertTrue(result.success)
            self.assertEqual(result.voice_id, "bec2109a-5e50-4fbf-a2a3-e8f1624899be")
            self.assertTrue(out.with_name("voice.mp3.voice.json").is_file())

    def test_reuses_cached_result_without_second_call(self):
        provider = MockProvider([TTSResult(True, "x", 1.0, "mock", "v1")])
        manager = TTSManager(providers={"tts": provider})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "voice.mp3"
            first = manager.synthesize("文本", str(out), voice_id="v1")
            self.assertTrue(first.success)
            second = manager.synthesize("文本", str(out), voice_id="v1")
            self.assertTrue(second.success)
            self.assertEqual(len(provider.calls), 1)

    def test_unconfigured_service_fails_without_raising(self):
        manager = TTSManager()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "voice.mp3"
            result = manager.synthesize("文本", str(out), track_id="shanhai")
            self.assertFalse(result.success)
            self.assertEqual(result.error_code, "not_configured")

    def test_transient_error_retries_same_provider(self):
        provider = MockProvider([
            TTSResult(False, None, None, "mock", "v1", "timeout", "slow"),
            TTSResult(True, "x", 2.0, "mock", "v1"),
        ])
        manager = TTSManager(providers={"tts": provider})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "voice.mp3"
            result = manager.synthesize("文本", str(out), voice_id="v1", max_retries=1)
            self.assertTrue(result.success)
            self.assertEqual(len(provider.calls), 2)

    def test_auth_error_does_not_retry(self):
        provider = MockProvider([TTSResult(False, None, None, "mock", "v1", "auth_error", "bad key")])
        manager = TTSManager(providers={"tts": provider})
        with tempfile.TemporaryDirectory() as tmp:
            result = manager.synthesize("文本", str(Path(tmp) / "voice.mp3"), voice_id="v1", max_retries=3)
            self.assertFalse(result.success)
            self.assertEqual(len(provider.calls), 1)

    def test_provided_audio_invalid_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "voice.mp3"
            out.write_text("not audio", encoding="utf-8")
            result = ProvidedAudioProvider().synthesize("文本", "", str(out))
            self.assertFalse(result.success)
            self.assertEqual(result.error_code, "invalid_audio")


if __name__ == "__main__":
    unittest.main()

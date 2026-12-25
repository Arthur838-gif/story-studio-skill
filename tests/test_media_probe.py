import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from media_probe import detect_black_frames, detect_silence, probe_media


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg required")
class MediaProbeTests(unittest.TestCase):
    def _make_wav(self, path, source="sine=frequency=440:duration=0.5"):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source,
                        "-ar", "44100", "-y", str(path)], check=True, capture_output=True)

    def _make_black_video(self, path):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi",
             "-i", "color=c=black:size=320x240:rate=30:duration=0.5",
             "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
             "-c:v", "libx264", "-c:a", "aac", "-shortest", "-y", str(path)],
            check=True, capture_output=True,
        )

    def test_probe_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voice.wav"
            self._make_wav(path)
            report = probe_media(path)
            self.assertTrue(report["decodable"])
            self.assertEqual(int(report["audio"]["sample_rate"]), 44100)

    def test_probe_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clip.mp4"
            self._make_black_video(path)
            report = probe_media(path)
            self.assertTrue(report["decodable"])
            self.assertEqual(report["video"]["width"], 320)
            self.assertEqual(report["video"]["fps"], 30.0)

    def test_silence_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "silent.wav"
            self._make_wav(path, source="anullsrc=r=44100:cl=mono:duration=0.6")
            result = detect_silence(path, duration=0.1)
            self.assertEqual(result["status"], "ok")

    def test_black_frames_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "black.mp4"
            self._make_black_video(path)
            result = detect_black_frames(path, duration=0.1)
            self.assertEqual(result["status"], "ok")

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = probe_media(Path(tmp) / "missing.mp3")
            self.assertFalse(report["exists"])
            self.assertIn("file missing", report["errors"])


if __name__ == "__main__":
    unittest.main()

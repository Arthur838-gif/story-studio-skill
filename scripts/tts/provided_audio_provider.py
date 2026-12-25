from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from .base import TTSProvider, TTSResult


class ProvidedAudioProvider(TTSProvider):
    """Adopt a user-provided audio file without calling any TTS service."""

    name = "provided_audio"

    def __init__(self, ffprobe: str = "ffprobe") -> None:
        self.ffprobe = ffprobe

    def synthesize(self, text: str, voice_id: str, output_path: str, **kwargs) -> TTSResult:
        path = Path(output_path)
        if not path.is_file() or path.stat().st_size == 0:
            return TTSResult(False, None, None, self.name, voice_id,
                             "missing_audio", "Provided audio file does not exist or is empty")
        duration = self._probe_duration(path)
        if duration is None:
            return TTSResult(False, str(path.resolve()), None, self.name, voice_id,
                             "invalid_audio", "Provided file is not readable audio")
        return TTSResult(True, str(path.resolve()), duration, self.name, voice_id)

    def _probe_duration(self, path: Path) -> float | None:
        if not shutil.which(self.ffprobe):
            return None
        try:
            result = subprocess.run(
                [self.ffprobe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "json", str(path)],
                capture_output=True, text=True, timeout=60,
            )
            value = json.loads(result.stdout).get("format", {}).get("duration")
            return float(value) if value else None
        except (OSError, ValueError, subprocess.SubprocessError):
            return None

    def check_connection(self) -> dict:
        return {"provider": self.name, "ready": True, "note": "No network required"}

    def get_supported_features(self) -> set[str]:
        return {"adopt_existing_audio"}

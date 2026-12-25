from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TTSResult:
    success: bool
    audio_path: str | None
    duration: float | None
    provider: str
    voice_id: str
    error_code: str | None = None
    error_message: str | None = None


@dataclass
class VoiceDesignResult:
    success: bool
    voice_id: str | None
    provider: str
    model: str | None = None
    error_code: str | None = None
    error_message: str | None = None


class TTSProviderError(RuntimeError):
    pass


class TTSProvider:
    name = "base"

    def synthesize(self, text: str, voice_id: str, output_path: str, **kwargs) -> TTSResult:
        raise NotImplementedError

    def check_connection(self) -> dict:
        raise NotImplementedError

    def get_supported_features(self) -> set[str]:
        return set()

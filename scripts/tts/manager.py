from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from config_manager import ConfigError, load_tts, track_voice_id

from .base import TTSProvider, TTSResult
from .provided_audio_provider import ProvidedAudioProvider
from .tts_provider import TtsServiceProvider


TRANSIENT_CODES = {"timeout", "rate_limited", "download_failed"}


class TTSManager:
    """Select a provider, lock a voice, call it, record metadata, and cache."""

    def __init__(self, config: dict | None = None, providers: dict[str, TTSProvider] | None = None) -> None:
        self.config = config if config is not None else load_tts()
        self.providers = providers if providers is not None else self._default_providers(self.config)

    @staticmethod
    def _default_providers(config: dict | None = None) -> dict[str, TTSProvider]:
        return {
            "tts": TtsServiceProvider.from_config(config or {}),
            "provided_audio": ProvidedAudioProvider(),
        }

    def provider(self, name: str) -> TTSProvider:
        try:
            return self.providers[name]
        except KeyError:
            raise ConfigError(f"Unknown TTS provider: {name}")

    def _resolve_voice_id(self, track_id: str | None, voice_id: str | None) -> str:
        if voice_id:
            return voice_id
        if track_id:
            return track_voice_id(track_id)
        raise ConfigError("Provide a track_id or an explicit voice_id")

    def _cache_key(self, provider: str, voice_id: str, text: str, kwargs: dict) -> str:
        payload = json.dumps(
            {"provider": provider, "voice_id": voice_id, "text": text, "kwargs": sorted(kwargs.items())},
            ensure_ascii=False, sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _read_metadata(self, output_path: Path) -> dict:
        metadata = output_path.with_name(output_path.name + ".voice.json")
        if not metadata.is_file():
            return {}
        try:
            return json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _reuse_cached(self, output_path: Path, cache_key: str) -> TTSResult | None:
        if not output_path.is_file():
            return None
        metadata = self._read_metadata(output_path)
        if metadata.get("cache_key") != cache_key:
            return None
        return TTSResult(True, str(output_path.resolve()), metadata.get("duration"),
                         metadata.get("provider", ""), metadata.get("voice_id", ""))

    def _write_metadata(self, output_path: Path, cache_key: str, result: TTSResult) -> None:
        metadata = output_path.with_name(output_path.name + ".voice.json")
        payload = {
            "cache_key": cache_key,
            "provider": result.provider,
            "voice_id": result.voice_id,
            "duration": result.duration,
            "audio_sha256": _sha256(output_path) if output_path.is_file() else None,
            "created_at": int(time.time()),
        }
        metadata.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def synthesize(self, text: str, output_path: str, track_id: str | None = None,
                   provider: str = "tts", voice_id: str | None = None, **kwargs) -> TTSResult:
        if not text.strip():
            raise ConfigError("TTS text must not be empty")
        selected = self.provider(provider)
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        if provider == "provided_audio":
            resolved_voice = voice_id or ""
            result = selected.synthesize(text, resolved_voice, str(target))
            if result.success:
                self._write_metadata(target, self._cache_key(provider, resolved_voice, text, kwargs), result)
            return result

        resolved_voice = self._resolve_voice_id(track_id, voice_id)
        cache_key = self._cache_key(provider, resolved_voice, text, kwargs)
        cached = self._reuse_cached(target, cache_key)
        if cached is not None:
            return cached
        if target.exists():
            raise ConfigError(f"Output exists without a matching cache record: {target}")

        max_retries = int(kwargs.pop("max_retries", 0))
        for attempt in range(max_retries + 1):
            result = selected.synthesize(text, resolved_voice, str(target), **kwargs)
            if result.success:
                self._write_metadata(target, cache_key, result)
                return result
            if result.error_code not in TRANSIENT_CODES or attempt >= max_retries:
                return result
            time.sleep(0.2 * (attempt + 1))
        return result

    def check_connection(self, provider: str) -> dict:
        return self.provider(provider).check_connection()

    def supported_features(self, provider: str) -> set[str]:
        return self.provider(provider).get_supported_features()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

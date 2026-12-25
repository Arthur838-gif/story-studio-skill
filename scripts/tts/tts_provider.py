from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from .base import TTSProvider, TTSResult, VoiceDesignResult


VOICE_DESIGN_ENDPOINT = "https://api.mosi.cn/v1/audio/voice/generations"
VOICE_DESIGN_MODEL = "moss-voice-design-2.0"


class TtsServiceProvider(TTSProvider):
    """Concrete TTS service client.

    Credentials come only from the environment variable named by
    config/tts.yaml `service.auth_env` (default MOSS_API_KEY). The request
    body follows the public speech endpoint contract; no key is ever written
    to disk by this module.
    """

    name = "tts"

    def __init__(self, api_key: str | None = None, endpoint: str | None = None,
                 model: str | None = None, response_format: str = "mp3",
                 delivery_method: str = "url", auth_env: str = "MOSS_API_KEY",
                 voice_design_endpoint: str | None = None,
                 voice_design_model: str | None = None,
                 timeout: int = 60) -> None:
        self.api_key = api_key or os.environ.get(auth_env, "").strip()
        self.endpoint = endpoint or "https://api.mosi.cn/v1/audio/speech"
        self.model = model or "moss-tts-2.0-flash-preview"
        self.voice_design_endpoint = voice_design_endpoint or VOICE_DESIGN_ENDPOINT
        self.voice_design_model = voice_design_model or VOICE_DESIGN_MODEL
        self.response_format = response_format
        self.delivery_method = delivery_method
        self.auth_env = auth_env
        self.timeout = timeout

    @classmethod
    def from_config(cls, config: dict) -> "TtsServiceProvider":
        service = config.get("service") or {}
        voice_design = config.get("voice_design") or {}
        return cls(
            endpoint=service.get("endpoint"),
            model=service.get("model"),
            response_format=service.get("response_format", "mp3"),
            delivery_method=service.get("delivery_method", "url"),
            auth_env=service.get("auth_env", "MOSS_API_KEY"),
            voice_design_endpoint=voice_design.get("endpoint"),
            voice_design_model=voice_design.get("model"),
        )

    def _post_json(self, body: dict, endpoint: str | None = None) -> tuple[int, dict]:
        request = urllib.request.Request(
            endpoint or self.endpoint,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            status = getattr(response, "status", 200)
            payload = response.read()
            return status, json.loads(payload.decode("utf-8")) if payload else {}

    def _download(self, url: str, output_path: str) -> None:
        request = urllib.request.Request(url, headers={"User-Agent": "story-studio"})
        with urllib.request.urlopen(request, timeout=self.timeout) as response, \
                open(output_path, "wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)

    def _probe_duration(self, path: str) -> float | None:
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            return None
        try:
            result = subprocess.run(
                [ffprobe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "json", path],
                capture_output=True, text=True, timeout=60,
            )
            value = json.loads(result.stdout).get("format", {}).get("duration")
            return float(value) if value else None
        except (OSError, ValueError, subprocess.SubprocessError):
            return None

    def synthesize(self, text: str, voice_id: str, output_path: str, **kwargs) -> TTSResult:
        if not self.api_key:
            return TTSResult(False, None, None, self.name, voice_id,
                             "not_configured", f"Set {self.auth_env} in the environment")
        body = {
            "model": self.model,
            "input": text,
            "voice_id": voice_id,
            "response_format": self.response_format,
            "delivery_method": self.delivery_method,
        }
        expected = kwargs.get("expected_duration_sec")
        if expected:
            body["expected_duration_sec"] = float(expected)
        try:
            status, payload = self._post_json(body)
            if status >= 400:
                error = payload.get("error") or {}
                code = error.get("code") or "tts_error"
                message = error.get("message") or payload.get("message") or f"HTTP {status}"
                return TTSResult(False, None, None, self.name, voice_id,
                                 _map_error_code(status, code), message)
            url = payload.get("url")
            if not url:
                return TTSResult(False, None, None, self.name, voice_id,
                                 "bad_response", "Synthesis response has no audio url")
            self._download(url, output_path)
        except urllib.error.HTTPError as exc:
            return TTSResult(False, None, None, self.name, voice_id,
                             _map_error_code(exc.code, None), f"HTTP {exc.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            return TTSResult(False, None, None, self.name, voice_id,
                             "timeout" if isinstance(exc, (TimeoutError,)) else "network_error", str(exc))
        duration = self._probe_duration(output_path)
        return TTSResult(True, str(Path(output_path).resolve()), duration,
                         self.name, voice_id)

    def design_voice(self, instruction: str, input_text: str,
                     create_voice: bool = True, **kwargs) -> VoiceDesignResult:
        """Create a voice with moss-voice-design-2.0.

        Fields follow the documented contract in references/three-line-voices.md:
        `instruction` is the design prompt, `input` is the audition reading text,
        and `create_voice: true` persists the voice and returns its voice_id.
        """
        if not self.api_key:
            return VoiceDesignResult(False, None, self.name, self.voice_design_model,
                                     "not_configured", f"Set {self.auth_env} in the environment")
        if not instruction.strip():
            return VoiceDesignResult(False, None, self.name, self.voice_design_model,
                                     "bad_request", "Voice design instruction must not be empty")
        body = {
            "model": self.voice_design_model,
            "instruction": instruction,
            "input": input_text,
            "create_voice": bool(create_voice),
        }
        try:
            status, payload = self._post_json(body, self.voice_design_endpoint)
        except urllib.error.HTTPError as exc:
            return VoiceDesignResult(False, None, self.name, self.voice_design_model,
                                     _map_error_code(exc.code, None), f"HTTP {exc.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            code = "timeout" if isinstance(exc, TimeoutError) else "network_error"
            return VoiceDesignResult(False, None, self.name, self.voice_design_model, code, str(exc))
        if status >= 400:
            error = payload.get("error") or {}
            code = error.get("code") or "tts_error"
            message = error.get("message") or payload.get("message") or f"HTTP {status}"
            return VoiceDesignResult(False, None, self.name, self.voice_design_model,
                                     _map_error_code(status, code), message)
        voice_id = _extract_voice_id(payload)
        if not voice_id:
            return VoiceDesignResult(False, None, self.name, self.voice_design_model,
                                     "bad_response", "Voice design response has no voice_id")
        return VoiceDesignResult(True, voice_id, self.name, self.voice_design_model)

    def check_connection(self) -> dict:
        return {"provider": self.name, "ready": bool(self.api_key),
                "note": "No billable request sent; key presence only"}

    def get_supported_features(self) -> set[str]:
        return {"per_shot_synthesis", "pause_marker", "expected_duration",
                "url_delivery", "voice_design"}


def _map_error_code(status: int | None, code: str | None) -> str:
    if status == 401:
        return "auth_error"
    if status == 429:
        return "rate_limited"
    if code == "voice_not_found":
        return "voice_not_found"
    return code or "tts_error"


def _extract_voice_id(payload: dict) -> str | None:
    for key in ("voice_id", "id"):
        value = payload.get(key)
        if value:
            return str(value)
    nested = payload.get("data") or payload.get("voice") or payload.get("result")
    if isinstance(nested, dict):
        for key in ("voice_id", "id"):
            value = nested.get(key)
            if value:
                return str(value)
    return None

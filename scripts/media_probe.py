"""Basic media inspection and anomaly detection via ffprobe/ffmpeg.

Everything is best-effort: missing tools or unsupported containers are
reported as `unavailable` instead of crashing the project validation.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def _run(command: list[str], timeout: int = 120) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def tool_available(name: str) -> bool:
    return shutil.which(name) is not None


def probe_media(path: str | Path) -> dict:
    target = Path(path)
    report: dict = {
        "path": str(target),
        "exists": target.is_file(),
        "decodable": False,
        "duration": None,
        "format": None,
        "video": None,
        "audio": None,
        "errors": [],
    }
    if not report["exists"]:
        report["errors"].append("file missing")
        return report
    if not tool_available("ffprobe"):
        report["errors"].append("ffprobe unavailable")
        return report
    result = _run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                   "-of", "json", str(target)])
    if result is None or result.returncode != 0:
        report["errors"].append("ffprobe could not decode the file")
        return report
    try:
        data = json.loads(result.stdout)
    except (ValueError, AttributeError):
        report["errors"].append("ffprobe returned invalid JSON")
        return report
    fmt = data.get("format") or {}
    report["decodable"] = True
    report["format"] = fmt.get("format_name")
    report["duration"] = float(fmt["duration"]) if fmt.get("duration") else None
    for stream in data.get("streams") or []:
        if stream.get("codec_type") == "video" and report["video"] is None:
            report["video"] = {
                "codec": stream.get("codec_name"),
                "width": stream.get("width"),
                "height": stream.get("height"),
                "fps": _frame_rate(stream),
            }
        if stream.get("codec_type") == "audio" and report["audio"] is None:
            report["audio"] = {
                "codec": stream.get("codec_name"),
                "sample_rate": stream.get("sample_rate"),
                "duration": float(stream.get("duration")) if stream.get("duration") else None,
            }
    return report


def _frame_rate(stream: dict) -> float | None:
    value = stream.get("avg_frame_rate") or stream.get("r_frame_rate")
    if not value or "/" not in value:
        return None
    numerator, denominator = value.split("/", 1)
    try:
        if float(denominator) == 0:
            return None
        return round(float(numerator) / float(denominator), 3)
    except (ValueError, ZeroDivisionError):
        return None


def _ffmpeg_detect(path: str, filter_spec: str, label: str) -> dict:
    if not tool_available("ffmpeg"):
        return {"status": "unavailable", "reason": "ffmpeg unavailable"}
    result = _run(["ffmpeg", "-v", "error", "-i", path, "-af" if "silence" in filter_spec else "-vf",
                   filter_spec, "-f", "null", "-"], timeout=300)
    if result is None:
        return {"status": "error", "reason": "ffmpeg failed"}
    lines = [line for line in (result.stderr or "").splitlines() if label in line]
    return {"status": "ok", "detections": lines}


def detect_black_frames(path: str | Path, duration: float = 0.5, threshold: float = 0.98) -> dict:
    spec = f"blackdetect=d={duration}:pix_th={threshold}"
    return _ffmpeg_detect(str(path), spec, "blackdetect")


def detect_silence(path: str | Path, duration: float = 0.5, threshold_db: int = -50) -> dict:
    spec = f"silencedetect=noise={threshold_db}dB:d={duration}"
    return _ffmpeg_detect(str(path), spec, "silencedetect")

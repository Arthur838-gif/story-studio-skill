"""Load Story Studio's machine-readable configuration under config/.

The config files use a deliberately small YAML subset: mappings, scalar
values, block lists of scalars, and `#` comments. Multi-line strings,
anchors, inline maps, and list-of-map items are intentionally unsupported
so the loader stays dependency-free and predictable.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from studio_runtime import ROOT

CONFIG_DIR = ROOT / "config"
TRACKS_DIR = CONFIG_DIR / "tracks"


class ConfigError(ValueError):
    pass


def _scalar(value: str) -> Any:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        return value[1:-1]
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if value.isdigit():
        return int(value)
    return value


def _split_key_value(content: str) -> tuple[str, str]:
    if ":" not in content:
        raise ConfigError(f"Expected 'key: value', got: {content!r}")
    key, value = content.split(":", 1)
    key = key.strip()
    if not key:
        raise ConfigError(f"Missing key before ':' in: {content!r}")
    return key, value


def _parse_value(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[Any, int]:
    if index >= len(lines):
        return None, index
    current_indent, content = lines[index]
    if current_indent < indent:
        return None, index
    if current_indent > indent:
        raise ConfigError(f"Unexpected indentation near line {index + 1}")
    if content.startswith("- "):
        result: list[Any] = []
        while index < len(lines):
            current_indent, content = lines[index]
            if current_indent < indent:
                break
            if current_indent > indent:
                raise ConfigError(f"Unexpected indentation near line {index + 1}")
            if not content.startswith("- "):
                break
            item = content[2:].strip()
            if not item or ":" in item:
                raise ConfigError(
                    f"Only scalar list items are supported; got: {content!r}")
            result.append(_scalar(item))
            index += 1
        return result, index

    mapping: dict[str, Any] = {}
    while index < len(lines):
        current_indent, content = lines[index]
        if current_indent < indent:
            break
        if current_indent > indent:
            raise ConfigError(f"Unexpected indentation near line {index + 1}")
        if content.startswith("-"):
            raise ConfigError(f"List item outside a list context: {content!r}")
        key, raw_value = _split_key_value(content)
        index += 1
        if raw_value.strip() == "":
            if index < len(lines) and lines[index][0] > indent:
                mapping[key], index = _parse_value(lines, index, lines[index][0])
            else:
                mapping[key] = None
        else:
            mapping[key] = _scalar(raw_value)
    return mapping, index


def _load_yaml(path: Path) -> dict[str, Any]:
    lines: list[tuple[int, str]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "\t" in raw:
            raise ConfigError(f"{path}: tabs are not allowed; use spaces (line {number})")
        indent = len(raw) - len(raw.lstrip(" "))
        lines.append((indent, stripped))
    value, index = _parse_value(lines, 0, 0)
    if index != len(lines):
        raise ConfigError(f"{path}: could not parse all lines (stopped near line {index + 1})")
    if value is None:
        raise ConfigError(f"{path}: empty configuration")
    if not isinstance(value, dict):
        raise ConfigError(f"{path}: top level must be a mapping")
    return value


def load_config_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"Missing config file: {path}")
    return _load_yaml(path)


def load_studio() -> dict[str, Any]:
    return load_config_file(CONFIG_DIR / "studio.yaml")


def load_tts() -> dict[str, Any]:
    return load_config_file(CONFIG_DIR / "tts.yaml")


def load_validation() -> dict[str, Any]:
    return load_config_file(CONFIG_DIR / "validation.yaml")


def track_path(track_id: str) -> Path:
    return TRACKS_DIR / f"{track_id}.yaml"


def load_track(track_id: str) -> dict[str, Any]:
    config = load_config_file(track_path(track_id))
    if config.get("track_id") != track_id:
        raise ConfigError(
            f"{track_path(track_id)}: track_id is {config.get('track_id')!r}, expected {track_id!r}")
    return config


def load_tracks() -> dict[str, dict[str, Any]]:
    studio = load_studio()
    track_ids = studio.get("routes", {}).get("tracks") or []
    result: dict[str, dict[str, Any]] = {}
    for track_id in track_ids:
        result[track_id] = load_track(track_id)
    return result


def track_voice_id(track_id: str) -> str:
    voice = load_track(track_id).get("voice") or {}
    voice_id = voice.get("voice_id")
    if not voice_id:
        raise ConfigError(f"{track_id}: voice_id is not configured")
    return voice_id

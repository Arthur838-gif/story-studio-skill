"""Versioned asset records and idempotent production task records."""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class AssetRecord:
    asset_id: str
    asset_type: str
    stage: str
    version: int
    file_path: str
    sha256: str | None = None
    duration: float | None = None
    created_at: str | None = None
    status: str = "valid"


@dataclass
class TaskRecord:
    task_id: str
    project_id: str
    stage_id: str
    input_hash: str
    output_path: str
    status: str
    retry_count: int = 0


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def input_hash(*inputs) -> str:
    payload = json.dumps(list(inputs), ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _current_version(assets: list[dict], asset_id: str) -> int:
    versions = [item["version"] for item in assets if item.get("asset_id") == asset_id
                and isinstance(item.get("version"), int)]
    return max(versions, default=0)


def add_version(assets: list[dict], asset_id: str, asset_type: str, stage: str,
                file_path: str, sha256: str | None = None, duration: float | None = None) -> list[dict]:
    """Append a new version without mutating or overwriting existing records."""
    version = _current_version(assets, asset_id) + 1
    record = AssetRecord(asset_id, asset_type, stage, version, file_path,
                         sha256, duration, _now(), "valid")
    return assets + [asdict(record)]


def current(assets: list[dict], asset_id: str) -> dict | None:
    matches = [item for item in assets if item.get("asset_id") == asset_id]
    if not matches:
        return None
    return max(matches, key=lambda item: item.get("version") or 0)


def mark_invalid(assets: list[dict], asset_id: str, version: int | None = None) -> list[dict]:
    """Mark a version invalid without deleting history."""
    target = version if version is not None else (current(assets, asset_id) or {}).get("version")
    result = []
    for item in assets:
        if item.get("asset_id") == asset_id and item.get("version") == target:
            changed = dict(item)
            changed["status"] = "invalid"
            result.append(changed)
        else:
            result.append(item)
    return result


def regenerate_one(assets: list[dict], asset_id: str, file_path: str,
                   sha256: str | None = None, duration: float | None = None) -> tuple[list[dict], dict]:
    """Register a replacement version for a single failed asset."""
    item = current(assets, asset_id)
    asset_type = (item or {}).get("asset_type", "asset")
    stage = (item or {}).get("stage", "")
    updated = add_version(assets, asset_id, asset_type, stage, file_path, sha256, duration)
    return updated, current(updated, asset_id)

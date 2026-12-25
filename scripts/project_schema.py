"""STORY_PROJECT.json schema v2, validation, and v1 -> v2 migration.

Migration keeps legacy v1 fields in a `legacy` namespace instead of dropping
them, so historical projects remain readable and can be re-saved as v2.
"""
from __future__ import annotations

import re
import time
from typing import Any

SCHEMA_VERSION = 2

STAGES = ("writing", "storyboard", "voice_design", "voice", "images", "timing", "draft", "publish")
STAGE_STATUS_VALUES = ("未开始", "进行中", "待确认", "已确认", "需要返工", "已跳过")

PROGRESS_TO_STATUS = {
    "pending": "未开始",
    "draft": "进行中",
    "verified": "已确认",
    "needs_review": "待确认",
    "blocked": "需要返工",
}


class ProjectSchemaError(ValueError):
    pass


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def create_project(project_id: str, track_id: str, **extra: Any) -> dict[str, Any]:
    now = _now()
    project: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "project_id": project_id,
        "track_id": track_id,
        "stage_status": {},
        "confirmed_decisions": {},
        "next_question": None,
        "production_snapshot": {},
        "assets": [],
        "created_at": now,
        "updated_at": now,
    }
    project.update(extra)
    return project


def migrate_v1_to_v2(old: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(old, dict):
        raise ProjectSchemaError("v1 project must be a JSON object")
    progress = old.get("progress") or {}
    stage_status = old.get("stage_status") or {}
    if not stage_status:
        for stage, status in progress.items():
            stage_status[stage] = PROGRESS_TO_STATUS.get(status, "进行中")

    confirmed = old.get("confirmed_decisions") or {}
    for key in ("writing_profile", "style_id", "aspect_ratio", "voice_mode", "content_mode"):
        if old.get(key) is not None and key not in confirmed:
            confirmed[key] = old[key]

    legacy = {}
    for key in ("project_name", "last_request", "artifacts", "issues", "content_mode",
                "writing_profile", "style_id", "aspect_ratio", "voice_mode", "progress"):
        if key in old:
            legacy[key] = old[key]

    project_id = old.get("project_id") or _slug(old.get("project_name")) or "project"
    now = _now()
    return {
        "schema_version": SCHEMA_VERSION,
        "project_id": project_id,
        "track_id": old.get("track") or old.get("track_id"),
        "stage_status": stage_status,
        "confirmed_decisions": confirmed,
        "next_question": old.get("next_question"),
        "production_snapshot": old.get("production_snapshot") or {},
        "assets": old.get("assets") or [],
        "created_at": old.get("created_at") or now,
        "updated_at": now,
        "legacy": legacy,
    }


def validate_project(project: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(project, dict):
        return ["project must be a JSON object"]
    version = project.get("schema_version")
    if version not in (1, SCHEMA_VERSION):
        errors.append(f"schema_version must be 1 or {SCHEMA_VERSION}; got {version!r}")
    for field in ("project_id", "track_id"):
        if not project.get(field):
            errors.append(f"{field} is required")
    if version == 2:
        stage_status = project.get("stage_status") or {}
        for stage, status in stage_status.items():
            if stage not in STAGES:
                errors.append(f"unknown stage: {stage}")
            if status not in STAGE_STATUS_VALUES:
                errors.append(f"stage {stage}: invalid status {status!r}")
        assets = project.get("assets")
        if not isinstance(assets, list):
            errors.append("assets must be a list")
        else:
            seen = set()
            for item in assets:
                if not isinstance(item, dict):
                    errors.append("each asset must be an object")
                    continue
                for field in ("asset_id", "asset_type", "version", "file_path", "status"):
                    if item.get(field) in (None, ""):
                        errors.append(f"asset missing required field: {field}")
                key = (item.get("asset_id"), item.get("version"))
                if key in seen:
                    errors.append(f"duplicate asset version: {key}")
                seen.add(key)
    return errors


def _slug(name: str | None) -> str:
    if not name:
        return ""
    value = re.sub(r"\s+", "_", name.strip())
    return re.sub(r"[^\w\u4e00-\u9fff-]", "", value)

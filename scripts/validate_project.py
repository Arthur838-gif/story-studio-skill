"""Unified project validation entry point.

Usage:
    python scripts/validate_project.py --project ./projects/project_001
    python scripts/validate_project.py --project ./projects/project_001 --delivery ./delivery/project_001
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from project_schema import migrate_v1_to_v2, validate_project as validate_project_schema
from media_probe import probe_media

SCRIPT_DIR = Path(__file__).resolve().parent
MEDIA_SUFFIXES = (".mp3", ".m4a", ".wav", ".aac", ".mp4", ".mov", ".webm", ".mkv")


def _status(schema_errors: list[str], checks: list[tuple[str, str]]) -> tuple[list[tuple[str, str]], bool]:
    rows: list[tuple[str, str]] = []
    if schema_errors:
        rows.append(("FAIL", "STORY_PROJECT.json schema: " + "; ".join(schema_errors)))
    rows.extend(checks)
    ok = not any(level == "FAIL" for level, _ in rows)
    return rows, ok


def check_schema(project_dir: Path) -> tuple[list[str], dict | None]:
    path = project_dir / "STORY_PROJECT.json"
    if not path.is_file():
        return [], None
    project = json.loads(path.read_text(encoding="utf-8-sig"))
    version = project.get("schema_version")
    if version == 1:
        project = migrate_v1_to_v2(project)
    return validate_project_schema(project), project


def check_contract(project_dir: Path) -> list[tuple[str, str]]:
    script = SCRIPT_DIR / "check_story_contract.py"
    result = subprocess.run([sys.executable, "-X", "utf8", str(script), str(project_dir)],
                            capture_output=True, text=True)
    if result.returncode == 0:
        return [("PASS", "契约校验 check_story_contract.py")]
    detail = ""
    try:
        detail = json.loads(result.stdout).get("errors", [])
    except (ValueError, AttributeError):
        detail = result.stdout.strip()
    return [("FAIL", f"契约校验: {detail}")]


def check_handoff(project_dir: Path) -> list[tuple[str, str]]:
    plan = project_dir / "plan.json"
    review = project_dir / "semantic_alignment.json"
    if not plan.is_file() or not review.is_file():
        return [("WARN", "交接校验跳过：缺少 plan.json 或 semantic_alignment.json")]
    script = SCRIPT_DIR / "check_handoff.py"
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(script), str(plan), "--review", str(review)],
        capture_output=True, text=True,
    )
    if result.returncode == 0:
        return [("PASS", "交接校验 check_handoff.py")]
    return [("FAIL", f"交接校验失败：{result.stdout.strip()}")]


def check_media(project_dir: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    files = [path for path in sorted(project_dir.rglob("*"))
             if path.is_file() and path.suffix.lower() in MEDIA_SUFFIXES
             and "partial" not in path.name and ".voice.json" not in path.name]
    if not files:
        rows.append(("WARN", "媒体检测：未发现音频/视频文件"))
        return rows
    for path in files:
        report = probe_media(path)
        rel = path.relative_to(project_dir)
        if not report["decodable"]:
            rows.append(("FAIL", f"媒体不可解码: {rel}"))
            continue
        rows.append(("PASS", f"媒体可解码: {rel} ({report['duration']}s)"))
    return rows


def build_delivery(project_dir: Path, delivery_dir: Path, project_id: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for name in ("preview", "final", "cover", "subtitles", "publish", "reports"):
        (delivery_dir / name).mkdir(parents=True, exist_ok=True)
    manifest: dict = {
        "schema_version": 1,
        "project_id": project_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "artifacts": [],
    }
    for path in sorted(project_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in MEDIA_SUFFIXES + (".srt", ".json", ".md"):
            manifest["artifacts"].append({
                "path": str(path.relative_to(project_dir)),
                "sha256": _sha256(path),
                "size": path.stat().st_size,
            })
    manifest_path = delivery_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows.append(("PASS", f"交付清单: {manifest_path}"))
    return rows


def _sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--delivery", type=Path, help="Build the delivery manifest at this path")
    args = parser.parse_args()
    project_dir = args.project.resolve()
    if not project_dir.is_dir():
        print(f"[FAIL] 项目目录不存在: {project_dir}")
        return 2

    schema_errors, project = check_schema(project_dir)
    project_id = (project or {}).get("project_id") or project_dir.name
    checks: list[tuple[str, str]] = []
    checks += check_contract(project_dir)
    checks += check_handoff(project_dir)
    checks += check_media(project_dir)
    if args.delivery:
        checks += build_delivery(project_dir, args.delivery.resolve(), project_id)
    rows, ok = _status(schema_errors, checks)

    print("项目检查报告")
    print()
    for level, message in rows:
        print(f"[{level}] {message}")
    print()
    print("检查结果：" + ("通过" if ok else "未通过"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

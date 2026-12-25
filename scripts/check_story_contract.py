#!/usr/bin/env python3
"""Validate a story project against references/workflow-contract.md.

Usage: check_story_contract.py <project_dir> [--min-chars N] [--max-chars N]
       [--knowledge | --no-knowledge]
Exit 0 = contract satisfied (warnings allowed), 1 = violations found.

Knowledge track (知识赛道) checks run when --knowledge is passed OR a
claims.md exists in the project (auto-detect, so a forgotten flag still
checks; --no-knowledge opts out of auto-detection). Explicit --knowledge
is what makes a *missing* claims.md an error, since auto-detection alone
could never fire in exactly that case. Knowledge checks:
  - claims.md exists and is non-empty            -> error if not
  - hook copy recorded (storyboard/project JSON hook field, a hook-type
    shot, or 钩子文案/--hook "..." in root or hook/*.md) -> warning if not
    (unrecorded copy is a traceability gap, not proof the hook is absent)
  - every chart shot (type/kind/visual_type/category containing
    chart/图表, or an image_prompt naming a 矩阵卡/图表卡/收益矩阵 etc.)
    carries code_rendered:true or an equivalent render marker
    (render_mode/rendered_by/visual_source = code/code_rendered/代码渲染)
                                                   -> error if missing
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

def norm(s): return re.sub(r"\s+", "", s or "")
CHART_TYPE_WORDS = ("chart", "图表", "矩阵卡", "数据卡")
CHART_PROMPT_WORDS = ("矩阵卡", "收益矩阵", "图表卡", "图表镜", "数据图表",
                      "chart-card", "chart card")
CODE_RENDER_VALUES = {"code", "code_rendered", "code-rendered", "代码渲染", "代码动画"}
HOOK_MD_PATTERNS = (
    re.compile(r'--hook\s+["“]([^"”\n]+)["”]'),
    re.compile(r'(?:钩子文案|钩子句|hook_text|hook)\s*[:：=]\s*[「"“]?(\S[^\n]*)', re.I),
)

def is_chart_shot(s):
    for k in ("type", "shot_type", "kind", "visual_type", "category", "镜类型"):
        v = str(s.get(k) or "").lower()
        if v and any(w in v for w in CHART_TYPE_WORDS): return True
    prompt = str(s.get("image_prompt") or "").lower()
    return any(w in prompt for w in CHART_PROMPT_WORDS)

def code_rendered_ok(s):
    v = s.get("code_rendered")
    if v is True or (isinstance(v, str) and v.strip().lower() in ("true", "yes")):
        return True
    return any(str(s.get(k) or "").strip().lower() in CODE_RENDER_VALUES
               for k in ("render_mode", "rendered_by", "visual_source", "render", "source"))

def _hook_value_ok(v):
    if isinstance(v, str): return bool(v.strip())
    if isinstance(v, dict): return any(_hook_value_ok(x) for x in v.values())
    if isinstance(v, list): return any(_hook_value_ok(x) for x in v)
    return False

def hook_in_obj(obj):
    if isinstance(obj, dict):
        t = str(obj.get("type") or obj.get("shot_type") or "").lower()
        if t in ("hook", "钩子") and str(obj.get("narration") or "").strip():
            return True
        for k, v in obj.items():
            lk = str(k).lower()
            if (lk == "hook" or lk.startswith("hook_") or "钩子" in lk) and _hook_value_ok(v):
                return True
            if hook_in_obj(v): return True
    elif isinstance(obj, list):
        return any(hook_in_obj(x) for x in obj)
    return False

def find_hook(root, sb, proj):
    """Return where the hook copy is recorded, or None."""
    if hook_in_obj(sb): return "storyboard.json"
    if hook_in_obj(proj): return "STORY_PROJECT.json"
    for f in sorted(root.glob("*.md")) + sorted((root / "hook").glob("*.md")):
        try: text = f.read_text(encoding="utf-8")
        except Exception: continue
        for pat in HOOK_MD_PATTERNS:
            for m in pat.finditer(text):
                copy = m.group(1).strip()
                # skip template placeholders like 「今天讲X。<问句>」
                if copy and not re.search(r"<[^>]+>|今天讲X", copy):
                    return str(f.relative_to(root))
    return None

def probe(p):
    try:
        out = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
                              "-of","csv=p=0",str(p)], capture_output=True, text=True, timeout=30)
        return float(out.stdout.strip())
    except Exception:
        return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--min-chars", type=int)
    ap.add_argument("--max-chars", type=int)
    kg = ap.add_mutually_exclusive_group()
    kg.add_argument("--knowledge", action="store_true",
                    help="run knowledge-track checks (also auto-enabled when claims.md exists)")
    kg.add_argument("--no-knowledge", action="store_true",
                    help="skip knowledge-track checks even if claims.md exists")
    a = ap.parse_args()
    root = Path(a.project)
    errors, warnings = [], []

    sb_file = root / "storyboard.json"
    if not sb_file.exists():
        print(json.dumps({"ok": False, "errors": ["storyboard.json missing"]}, ensure_ascii=False)); return 1
    sb = json.loads(sb_file.read_text(encoding="utf-8"))
    segs = sb.get("segments") or sb.get("shots") or []
    if not segs: errors.append("storyboard has no segments")

    proj = {}
    pf = root / "STORY_PROJECT.json"
    if pf.exists(): proj = json.loads(pf.read_text(encoding="utf-8"))
    else: warnings.append("STORY_PROJECT.json missing")
    snap = proj.get("production_snapshot") or {}
    voice_ids = set()
    if snap.get("voice_id"): voice_ids.add(snap["voice_id"])
    if proj.get("voice_id"): voice_ids.add(proj["voice_id"])

    # manuscript coverage + word count
    narr_all = "".join(s.get("narration","") for s in segs)
    ms = root / "manuscript.txt"
    if ms.exists():
        text = ms.read_text(encoding="utf-8")
        body = re.sub(r"^《[^》]*》\s*", "", text.strip())
        if norm(body) != norm(narr_all):
            warnings.append("manuscript body != concatenated narration (check title/extra text)")
        n = len(norm(body))
        lo = a.min_chars or snap.get("min_chars"); hi = a.max_chars or snap.get("max_chars")
        if lo and n < lo: errors.append(f"manuscript {n} chars < min {lo}")
        if hi and n > hi: errors.append(f"manuscript {n} chars > max {hi}")
    else:
        warnings.append("manuscript.txt missing")

    prev_end = None
    for i, s in enumerate(segs, 1):
        tag = f"shot {s.get('shot', i)}"
        if norm(s.get("subtitle")) != norm(s.get("narration")):
            errors.append(f"{tag}: subtitle != narration")
        if not s.get("image_prompt"): errors.append(f"{tag}: image_prompt missing")
        if not s.get("emotion"): warnings.append(f"{tag}: emotion not recorded")
        if s.get("voice_id"): voice_ids.add(s["voice_id"])
        for key in ("image", "audio"):
            if s.get(key) and not (root / s[key]).exists():
                errors.append(f"{tag}: {key} file missing: {s[key]}")
        if s.get("audio") and (root / s["audio"]).exists() and s.get("audio_duration"):
            d = probe(root / s["audio"])
            if d is None: warnings.append(f"{tag}: ffprobe failed")
            elif abs(d - s["audio_duration"]) > 0.2:
                errors.append(f"{tag}: audio_duration {s['audio_duration']} != probed {d:.2f}")
        if s.get("start") is not None and s.get("end") is not None:
            if prev_end is not None and s["start"] < prev_end - 0.01:
                errors.append(f"{tag}: start {s['start']} overlaps previous end {prev_end}")
            if s["end"] <= s["start"]: errors.append(f"{tag}: end <= start")
            prev_end = s["end"]

    if len(voice_ids) > 1:
        errors.append(f"multiple voice_id in one project: {sorted(voice_ids)}")
    if not voice_ids:
        warnings.append("voice_id not recorded (single-voice lock unverifiable)")

    srt = root / "subtitles.srt"
    if srt.exists():
        cues = [c for c in re.split(r"\n\s*\n", srt.read_text(encoding="utf-8").strip()) if c.strip()]
        if len(cues) != len(segs):
            errors.append(f"srt cues {len(cues)} != shots {len(segs)}")
    else:
        warnings.append("subtitles.srt missing")

    # knowledge track (opt-in via --knowledge, auto-on when claims.md exists)
    claims = root / "claims.md"
    knowledge_info = None
    if (a.knowledge or claims.exists()) and not a.no_knowledge:
        if not claims.exists():
            errors.append("knowledge: claims.md missing (论断台账 required)")
        elif not claims.read_text(encoding="utf-8").strip():
            errors.append("knowledge: claims.md empty (论断台账 required)")
        hook_source = find_hook(root, sb, proj)
        if not hook_source:
            warnings.append("knowledge: hook copy not recorded (no hook field in "
                            "storyboard/project JSON, no 钩子文案/--hook record in project md)")
        chart_shots = []
        for i, s in enumerate(segs, 1):
            if is_chart_shot(s):
                label = s.get("shot") or s.get("id") or i
                chart_shots.append(label)
                if not code_rendered_ok(s):
                    errors.append(f"knowledge: shot {label}: chart shot missing "
                                  "code_rendered:true (or equivalent code-render marker)")
        if not chart_shots:
            warnings.append("knowledge: no chart shots detected (图表镜 expected on this track)")
        knowledge_info = {"claims_md": claims.exists() and bool(claims.read_text(encoding="utf-8").strip()),
                          "hook_source": hook_source, "chart_shots": chart_shots}

    result = {"ok": not errors, "shots": len(segs), "voice_ids": sorted(voice_ids)}
    if knowledge_info is not None: result["knowledge"] = knowledge_info
    result.update({"errors": errors, "warnings": warnings})
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 1

if __name__ == "__main__":
    raise SystemExit(main())

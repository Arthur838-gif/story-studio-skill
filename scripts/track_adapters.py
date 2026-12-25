"""Per-track production adapters and validators.

These functions turn the three lines' business rules (references/three-lines.md)
into structured, checkable data instead of leaving them only in prose.
"""
from __future__ import annotations

SHANHAI_CARD_ASPECT = "3:4"
SHANHAI_DEFAULT_CARDS = 7
CLAIM_TYPES = ("定义", "假设", "推导", "数据", "类比")
XINLI_DEFAULT_BLOCKS = 7


def aspect_ratio_ok(value: str, expected: str) -> bool:
    return value.replace(" ", "").lower() == expected.replace(" ", "").lower()


def new_shanhai_card(card_id: str, title: str, story_text: str, source_reference: str,
                     image_prompt: str = "", image_path: str = "",
                     aspect_ratio: str = SHANHAI_CARD_ASPECT) -> dict:
    return {
        "card_id": card_id,
        "title": title,
        "story_text": story_text,
        "source_reference": source_reference,
        "image_prompt": image_prompt,
        "image_path": image_path,
        "aspect_ratio": aspect_ratio,
    }


def validate_shanhai_cards(cards: list[dict], video_aspect: str = "9:16") -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(cards, list) or not cards:
        return ["shanhai: no cards provided"], []
    for index, card in enumerate(cards, 1):
        tag = card.get("card_id") or f"card_{index}"
        for field in ("card_id", "story_text", "source_reference"):
            if not card.get(field):
                errors.append(f"shanhai {tag}: missing {field}")
        if not aspect_ratio_ok(card.get("aspect_ratio", ""), SHANHAI_CARD_ASPECT):
            errors.append(f"shanhai {tag}: card aspect_ratio must be {SHANHAI_CARD_ASPECT}")
        if not card.get("image_path"):
            warnings.append(f"shanhai {tag}: image_path not yet produced")
    if len(cards) < SHANHAI_DEFAULT_CARDS:
        warnings.append(f"shanhai: {len(cards)} cards, default is {SHANHAI_DEFAULT_CARDS}")
    if not aspect_ratio_ok(video_aspect, "9:16"):
        errors.append(f"shanhai: video aspect_ratio must be 9:16, got {video_aspect!r}")
    return errors, warnings


def new_claim(claim_type: str, text: str, source: str) -> dict:
    if claim_type not in CLAIM_TYPES:
        raise ValueError(f"claim_type must be one of {CLAIM_TYPES}")
    return {"type": claim_type, "text": text, "source": source}


def validate_claims(claims: list[dict]) -> list[str]:
    errors: list[str] = []
    if not isinstance(claims, list) or not claims:
        return ["kandong: claims ledger is empty"]
    for index, claim in enumerate(claims, 1):
        if claim.get("type") not in CLAIM_TYPES:
            errors.append(f"kandong claim {index}: invalid type {claim.get('type')!r}")
        if not claim.get("text"):
            errors.append(f"kandong claim {index}: missing text")
        if not claim.get("source"):
            errors.append(f"kandong claim {index}: missing source")
    return errors


def is_chart_shot(shot: dict) -> bool:
    words = ("chart", "图表", "矩阵卡", "数据卡")
    for key in ("type", "shot_type", "kind", "visual_type", "category", "镜类型"):
        value = str(shot.get(key) or "").lower()
        if value and any(word in value for word in words):
            return True
    prompt = str(shot.get("image_prompt") or "").lower()
    return any(word in prompt for word in ("矩阵卡", "收益矩阵", "图表卡", "图表镜", "数据图表", "chart"))


def validate_kandong(claims: list[dict], shots: list[dict]) -> tuple[list[str], list[str]]:
    errors = validate_claims(claims)
    warnings: list[str] = []
    if not isinstance(shots, list) or not shots:
        errors.append("kandong: no shots provided")
        return errors, warnings
    chart_count = 0
    for index, shot in enumerate(shots, 1):
        tag = shot.get("shot") or shot.get("id") or index
        if not shot.get("narration"):
            errors.append(f"kandong {tag}: missing narration")
        if is_chart_shot(shot):
            chart_count += 1
            if shot.get("code_rendered") is not True:
                errors.append(f"kandong {tag}: chart shot must be code_rendered (no AI numeric images)")
            if not shot.get("data_source"):
                errors.append(f"kandong {tag}: chart shot needs a structured data_source")
    if chart_count == 0:
        warnings.append("kandong: no chart shots detected")
    return errors, warnings


def new_xinli_block(block_id: str, title: str, narration: str, visual_description: str,
                    subtitle: str, emotion: str, duration: float | None = None) -> dict:
    return {
        "block_id": block_id,
        "title": title,
        "narration": narration,
        "visual_description": visual_description,
        "subtitle": subtitle,
        "emotion": emotion,
        "duration": duration,
    }


def validate_xinli(blocks: list[dict], original_content: bool = False,
                   mental_health_boundary: bool = False) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(blocks, list) or not blocks:
        return ["xinli: no blocks provided"], []
    if not original_content:
        errors.append("xinli: original_content_required must be confirmed")
    if not mental_health_boundary:
        errors.append("xinli: mental_health_boundary must be confirmed")
    for index, block in enumerate(blocks, 1):
        tag = block.get("block_id") or f"block_{index}"
        for field in ("block_id", "title", "narration", "visual_description", "subtitle", "emotion"):
            if not block.get(field):
                errors.append(f"xinli {tag}: missing {field}")
    if len(blocks) != XINLI_DEFAULT_BLOCKS:
        warnings.append(f"xinli: {len(blocks)} blocks, default is {XINLI_DEFAULT_BLOCKS}")
    return errors, warnings

"""Compare independent translation results. Does not generate translations."""

from __future__ import annotations

from typing import Any


def compare_translations(
    left: list[dict[str, Any]],
    right: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return segments whose Chinese text differs between two translations."""
    right_by_id = {int(item.get("id", index + 1)): item for index, item in enumerate(right)}
    differences: list[dict[str, Any]] = []
    for index, item in enumerate(left):
        segment_id = int(item.get("id", index + 1))
        counterpart = right_by_id.get(segment_id, {})
        left_text = item.get("chinese")
        right_text = counterpart.get("chinese")
        if left_text != right_text:
            differences.append(
                {
                    "id": segment_id,
                    "left": left_text,
                    "right": right_text,
                    "review_required": True,
                }
            )
    return differences


def check_translation_completeness(
    segments: list[dict[str, Any]],
    translations: list[dict[str, Any]],
) -> list[str]:
    """Return human-readable problems; empty list means complete coverage."""
    problems: list[str] = []
    source_ids = {int(item.get("id", index + 1)) for index, item in enumerate(segments)}
    translation_ids = {int(item.get("id", index + 1)) for index, item in enumerate(translations)}
    missing = sorted(source_ids - translation_ids)
    extra = sorted(translation_ids - source_ids)
    if missing:
        problems.append(f"missing translations for ids: {missing}")
    if extra:
        problems.append(f"translations without source segment: {extra}")
    for item in translations:
        if not str(item.get("chinese") or "").strip():
            problems.append(f"empty Chinese text for id {item.get('id')}")
    return problems

"""Exact-match Japanese text correction. Original ASR text is preserved."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .dictionary import dictionary_path, load_dictionary


@dataclass(frozen=True)
class CorrectionChange:
    segment_id: int
    before: str
    after: str


class TextCorrector:
    def __init__(self, terms: dict[str, str] | None = None, enabled: bool = True):
        self.terms = dict(terms or {})
        self.enabled = enabled

    def correct_text(self, text: str) -> tuple[str, list[dict[str, str]]]:
        if not self.enabled or not self.terms:
            return text, []
        corrected = text
        changes: list[dict[str, str]] = []
        for before, after in self.terms.items():
            if before and before in corrected:
                updated = corrected.replace(before, after)
                if updated != corrected:
                    changes.append({"before": before, "after": after})
                    corrected = updated
        return corrected, changes

    def correct_segments(self, segments: list[dict[str, Any]]) -> dict[str, Any]:
        corrected_segments: list[dict[str, Any]] = []
        all_changes: list[dict[str, Any]] = []
        for index, segment in enumerate(segments):
            original = str(segment.get("japanese") or segment.get("text") or "")
            updated, changes = self.correct_text(original)
            item = dict(segment)
            item.update({"original_japanese": original, "japanese": updated})
            if changes:
                all_changes.append(
                    {
                        "segment_id": int(segment.get("id", index + 1)),
                        "changes": changes,
                    }
                )
            corrected_segments.append(item)
        return {
            "segments": corrected_segments,
            "metadata": {
                "enabled": self.enabled,
                "term_count": len(self.terms),
                "changes": all_changes,
                "note": "Original ASR text is preserved in asr_raw.json.",
            },
        }


def create_corrector(config: dict[str, Any], root=None) -> TextCorrector:
    section = config.get("correction") or {}
    enabled = bool(section.get("enabled", True))
    path = dictionary_path(root, str(section.get("dictionary") or "correction_dictionary.json"))
    terms = load_dictionary(path) if enabled else {}
    return TextCorrector(terms=terms, enabled=enabled)

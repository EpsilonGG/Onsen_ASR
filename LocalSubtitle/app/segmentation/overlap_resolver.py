"""Overlap detection with a conservative, opt-in minor-overlap fix."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class OverlapIssue:
    first_id: int
    second_id: int
    overlap_seconds: float
    minor: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def find_overlaps(segments: list[dict[str, Any]], tolerance: float = 0.05) -> list[OverlapIssue]:
    issues: list[OverlapIssue] = []
    ordered = sorted(segments, key=lambda item: float(item.get("start", 0.0)))
    for first, second in zip(ordered, ordered[1:]):
        overlap = float(first["end"]) - float(second["start"])
        if overlap > 0:
            issues.append(
                OverlapIssue(
                    first_id=int(first.get("id", 0)),
                    second_id=int(second.get("id", 0)),
                    overlap_seconds=round(overlap, 3),
                    minor=overlap <= tolerance,
                )
            )
    return issues


def resolve_overlaps(
    segments: list[dict[str, Any]],
    tolerance: float = 0.05,
    fix_minor: bool = False,
) -> tuple[list[dict[str, Any]], list[OverlapIssue]]:
    """Return a copied segment list and all detected overlaps.

    When fix_minor is true, only overlaps <= tolerance are trimmed by moving
    the first segment's end back to the second start. Larger overlaps are
    preserved because they may represent genuine simultaneous speech.
    """
    issues = find_overlaps(segments, tolerance)
    result = [dict(segment) for segment in segments]
    for issue in issues:
        if not fix_minor or not issue.minor:
            continue
        first = next((item for item in result if int(item.get("id", 0)) == issue.first_id), None)
        second = next((item for item in result if int(item.get("id", 0)) == issue.second_id), None)
        if first is None or second is None:
            continue
        original_end = float(first["end"])
        first["end"] = round(float(second["start"]), 3)
        notes = list(first.get("boundary_adjustments") or [])
        notes.append(
            {
                "type": "minor_overlap_trim",
                "original_end": original_end,
                "new_end": first["end"],
                "overlap_seconds": issue.overlap_seconds,
            }
        )
        first["boundary_adjustments"] = notes
    return result, issues

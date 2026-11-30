"""Local subtitle timeline validation, independent of any model backend."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ValidationIssue:
    severity: str
    code: str
    segment_index: int
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": [issue.to_dict() for issue in self.errors],
            "warnings": [issue.to_dict() for issue in self.warnings],
        }


def validate_timestamps(
    segments: list[dict[str, Any]],
    audio_duration: float | None = None,
    tolerance: float = 0.05,
) -> ValidationResult:
    issues: list[ValidationIssue] = []

    def add(severity: str, code: str, index: int, message: str) -> None:
        issues.append(ValidationIssue(severity, code, index, message))

    for index, segment in enumerate(segments):
        try:
            start = float(segment["start"])
            end = float(segment["end"])
        except (KeyError, TypeError, ValueError):
            add("error", "INVALID_TIMESTAMP_TYPE", index, "start/end must be numbers")
            continue
        if not math.isfinite(start) or not math.isfinite(end):
            add("error", "NON_FINITE_TIMESTAMP", index, "start/end must be finite")
            continue
        if start < 0:
            add("error", "NEGATIVE_START", index, f"start is negative: {start}")
        if end < 0:
            add("error", "NEGATIVE_END", index, f"end is negative: {end}")
        if end <= start:
            add("error", "END_NOT_AFTER_START", index, f"end={end} must be greater than start={start}")
        if not str(segment.get("text") or "").strip():
            add("error", "EMPTY_TEXT", index, "subtitle text is empty")
        if audio_duration is not None:
            limit = float(audio_duration) + tolerance
            if end > limit:
                add(
                    "error",
                    "END_BEYOND_AUDIO",
                    index,
                    f"end={end} exceeds audio duration {audio_duration} (+tolerance {tolerance})",
                )
            if start > limit:
                add(
                    "error",
                    "START_BEYOND_AUDIO",
                    index,
                    f"start={start} exceeds audio duration {audio_duration} (+tolerance {tolerance})",
                )

    ordered = sorted(
        [
            (index, float(item["start"]), float(item["end"]))
            for index, item in enumerate(segments)
            if isinstance(item.get("start"), (int, float)) and isinstance(item.get("end"), (int, float))
        ],
        key=lambda entry: entry[1],
    )
    for (first_index, first_start, first_end), (_, second_start, _) in zip(ordered, ordered[1:]):
        overlap = first_end - second_start
        if overlap > tolerance:
            add(
                "warning",
                "OVERLAP",
                first_index,
                f"overlap {round(overlap, 3)}s exceeds tolerance {tolerance}s; may be genuine overlap",
            )
        elif overlap > 0:
            add(
                "warning",
                "MINOR_OVERLAP",
                first_index,
                f"minor overlap {round(overlap, 3)}s within tolerance {tolerance}s",
            )

    return ValidationResult(ok=not any(issue.severity == "error" for issue in issues), issues=issues)

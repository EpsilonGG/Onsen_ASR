"""Shared export validation."""

from __future__ import annotations

import math
from typing import Any


class ExportError(ValueError):
    """Raised when subtitle data cannot be exported."""


def validate_export_segments(segments: list[dict[str, Any]]) -> None:
    errors: list[str] = []
    for index, segment in enumerate(segments):
        identifier = segment.get("id", index + 1)
        text = str(segment.get("japanese") or segment.get("text") or "")
        if not text.strip():
            errors.append(f"segment {identifier}: empty text")
        try:
            start = float(segment["start"])
            end = float(segment["end"])
        except (KeyError, TypeError, ValueError):
            errors.append(f"segment {identifier}: start/end must be numbers")
            continue
        if not math.isfinite(start) or not math.isfinite(end):
            errors.append(f"segment {identifier}: start/end must be finite")
        elif start < 0 or end < 0:
            errors.append(f"segment {identifier}: negative timestamp")
        elif end <= start:
            errors.append(f"segment {identifier}: end must be greater than start")
    if errors:
        raise ExportError("Cannot export subtitles:\n  - " + "\n  - ".join(errors))

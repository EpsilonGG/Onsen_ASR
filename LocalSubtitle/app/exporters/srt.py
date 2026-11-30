"""SRT 1.0 export with stable segment IDs and strict validation."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .common import ExportError, validate_export_segments


def format_timestamp(seconds: float) -> str:
    """Format seconds as HH:MM:SS,mmm."""
    try:
        value = float(seconds)
    except (TypeError, ValueError) as exc:
        raise ExportError(f"Timestamp must be a number, got {seconds!r}") from exc
    if not math.isfinite(value) or value < 0:
        raise ExportError(f"Invalid SRT timestamp: {seconds}")
    total_ms = int(round(value * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def build_srt(segments: list[dict[str, Any]]) -> str:
    validate_export_segments(segments)
    blocks: list[str] = []
    for index, segment in enumerate(segments):
        identifier = int(segment.get("id", index + 1))
        text = str(segment.get("japanese") or segment.get("text") or "").strip()
        start = format_timestamp(segment["start"])
        end = format_timestamp(segment["end"])
        blocks.append(f"{identifier}\n{start} --> {end}\n{text}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def export_srt(segments: list[dict[str, Any]], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_srt(segments), encoding="utf-8", newline="\n")
    return output

"""UTF-8 JSON subtitle export. Module renamed to avoid stdlib json shadowing."""

from __future__ import annotations

import json as _json
from pathlib import Path
from typing import Any

from .common import validate_export_segments


def export_json(payload: dict[str, Any], path: str | Path) -> Path:
    segments = payload.get("segments")
    if not isinstance(segments, list):
        raise ValueError("JSON export payload must contain a 'segments' list")
    validate_export_segments(segments)
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        _json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return output

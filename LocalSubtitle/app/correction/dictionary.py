"""Load a plain-JSON Japanese term dictionary."""

from __future__ import annotations

import json
from pathlib import Path

from ..paths import PROJECT_ROOT


class DictionaryError(ValueError):
    """Raised when the correction dictionary is malformed."""


def dictionary_path(root: Path | None = None, name: str = "correction_dictionary.json") -> Path:
    return (root or PROJECT_ROOT) / "config" / name


def load_dictionary(path: str | Path | None = None) -> dict[str, str]:
    target = Path(path) if path is not None else dictionary_path()
    if not target.is_file():
        return {}
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DictionaryError(f"Invalid correction dictionary JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise DictionaryError("Correction dictionary must be a JSON object")
    terms = payload.get("terms", {})
    if not isinstance(terms, dict):
        raise DictionaryError("Correction dictionary 'terms' must be an object")
    result: dict[str, str] = {}
    for key, value in terms.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise DictionaryError("Correction dictionary keys and values must be strings")
        result[key] = value
    return result

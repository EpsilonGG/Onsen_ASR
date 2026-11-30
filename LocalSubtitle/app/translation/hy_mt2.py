"""Reserved adapter: Hy-MT2 1.8B GGUF (independent translation comparison)."""

from __future__ import annotations

from typing import Any

from .base import NotInstalledError, TranslationBackend


class HyMT2TranslationBackend(TranslationBackend):
    name = "hy-mt2"
    model_id = None
    is_mock = False

    def translate(self, segments: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
        raise NotInstalledError(
            "Hy-MT2 translation is reserved but not installed. MVP never copies Japanese "
            "text into Chinese fields. Install only after the disk and memory budget is verified."
        )

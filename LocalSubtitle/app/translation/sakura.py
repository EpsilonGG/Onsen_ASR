"""Reserved adapter: Sakura (Sakura 1.5B / 7B / 14B GGUF candidates).

Sakura model licensing is reported as CC BY-NC-SA 4.0 (non-commercial).
Verify the exact model version and license before installation or use.
"""

from __future__ import annotations

from typing import Any

from .base import NotInstalledError, TranslationBackend


class SakuraTranslationBackend(TranslationBackend):
    name = "sakura"
    model_id = None
    is_mock = False

    def translate(self, segments: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
        raise NotInstalledError(
            "Sakura translation is reserved but not installed. MVP never copies Japanese "
            "text into Chinese fields. Verify license and memory budget before installing "
            "a GGUF model under models/translator/sakura."
        )

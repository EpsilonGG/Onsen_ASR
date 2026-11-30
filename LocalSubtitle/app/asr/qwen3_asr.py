"""Reserved adapter: Qwen3-ASR (candidate ASR model).

Not installed in the MVP. No model is downloaded at runtime.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import ASRBackend, ASRResult, NotInstalledError


class Qwen3ASRBackend(ASRBackend):
    name = "qwen3-asr"
    model_id = None
    is_mock = False

    def transcribe(self, audio_path: str | Path, config: dict[str, Any]) -> ASRResult:
        raise NotInstalledError(
            "Qwen3-ASR is reserved but not installed. Verify actual memory use on this "
            "8GB RAM / no-AVX2 machine before installing. Runtime downloads are disabled."
        )

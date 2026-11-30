"""Reserved adapter: Cohere-ja (candidate ASR model).

Not installed in the MVP. No model is downloaded at runtime.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import ASRBackend, ASRResult, NotInstalledError


class CohereJaASRBackend(ASRBackend):
    name = "cohere-ja"
    model_id = None  # set after license, weights and CPU compatibility are verified
    is_mock = False

    def transcribe(self, audio_path: str | Path, config: dict[str, Any]) -> ASRResult:
        raise NotInstalledError(
            "Cohere-ja ASR is reserved but not installed. Place verified weights under "
            "models/asr/cohere-ja and implement this adapter in a dedicated install stage. "
            "Runtime downloads are disabled."
        )

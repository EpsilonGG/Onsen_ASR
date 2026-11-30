"""Reserved adapter: Kotoba-Whisper (candidate ASR model).

Not installed in the MVP. No model is downloaded at runtime.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import ASRBackend, ASRResult, NotInstalledError


class KotobaWhisperASRBackend(ASRBackend):
    name = "kotoba-whisper"
    model_id = None
    is_mock = False

    def transcribe(self, audio_path: str | Path, config: dict[str, Any]) -> ASRResult:
        raise NotInstalledError(
            "Kotoba-Whisper ASR is reserved but not installed. Place verified weights under "
            "models/asr/kotoba-whisper and implement this adapter in a dedicated install stage. "
            "Runtime downloads are disabled."
        )

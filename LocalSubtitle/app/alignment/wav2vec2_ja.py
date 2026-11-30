"""Reserved adapter: wav2vec2-aligner-ja (candidate forced aligner)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import AlignmentBackend, NotInstalledError


class Wav2Vec2JaAligner(AlignmentBackend):
    name = "wav2vec2-aligner-ja"
    model_id = None
    is_forced_alignment = True  # intended capability once installed

    def align(
        self,
        audio_path: str | Path,
        segments: list[dict[str, Any]],
        config: dict[str, Any],
    ) -> dict[str, Any]:
        raise NotInstalledError(
            "wav2vec2-aligner-ja is reserved but not installed. Place verified weights "
            "under models/aligner/wav2vec2-aligner-ja and implement this adapter in a "
            "dedicated install stage."
        )

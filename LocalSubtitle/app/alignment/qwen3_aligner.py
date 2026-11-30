"""Reserved adapter: Qwen3-ForcedAligner (candidate forced aligner)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import AlignmentBackend, NotInstalledError


class Qwen3ForcedAligner(AlignmentBackend):
    name = "qwen3-forced-aligner"
    model_id = None
    is_forced_alignment = True

    def align(
        self,
        audio_path: str | Path,
        segments: list[dict[str, Any]],
        config: dict[str, Any],
    ) -> dict[str, Any]:
        raise NotInstalledError(
            "Qwen3-ForcedAligner is reserved but not installed. Verify leading-silence "
            "and audio-boundary behaviour before installing."
        )

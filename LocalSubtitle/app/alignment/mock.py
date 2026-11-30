"""Mock aligner: copies ASR timestamps and labels them as mock."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .base import AlignmentBackend

MOCK_ALIGNMENT_WARNING = (
    "Mock alignment: timestamps copied from ASR; this is NOT forced alignment."
)


class MockAlignmentBackend(AlignmentBackend):
    name = "mock"
    model_id = None
    is_forced_alignment = False

    def align(
        self,
        audio_path: str | Path,
        segments: list[dict[str, Any]],
        config: dict[str, Any],
    ) -> dict[str, Any]:
        if not Path(audio_path).is_file():
            raise FileNotFoundError(f"Audio file does not exist: {audio_path}")
        aligned: list[dict[str, Any]] = []
        for index, segment in enumerate(segments):
            item = dict(segment)
            item.update(
                {
                    "alignment_source": "mock_passthrough",
                    "is_forced_alignment": False,
                    "original_asr_segment_id": int(segment.get("id", index + 1)),
                    "start": float(segment["start"]),
                    "end": float(segment["end"]),
                }
            )
            aligned.append(item)
        return {
            "segments": aligned,
            "metadata": {
                "backend": "mock",
                "model": None,
                "is_forced_alignment": False,
                "alignment_source": "mock_passthrough",
                "warning": MOCK_ALIGNMENT_WARNING,
            },
        }

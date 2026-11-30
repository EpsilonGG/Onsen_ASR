"""Alignment backend factory."""

from __future__ import annotations

from .base import AlignmentBackend


def create_alignment_backend(name: str) -> AlignmentBackend:
    normalized = (name or "mock").strip().lower()
    if normalized == "mock":
        from .mock import MockAlignmentBackend

        return MockAlignmentBackend()
    if normalized == "wav2vec2-aligner-ja":
        from .wav2vec2_ja import Wav2Vec2JaAligner

        return Wav2Vec2JaAligner()
    if normalized == "qwen3-forced-aligner":
        from .qwen3_aligner import Qwen3ForcedAligner

        return Qwen3ForcedAligner()
    raise ValueError(f"Unknown alignment backend: {name}")

"""ASR backend factory. Unknown or uninstalled backends fail explicitly."""

from __future__ import annotations

from .base import ASRBackend, NotInstalledError


def create_asr_backend(name: str) -> ASRBackend:
    normalized = (name or "mock").strip().lower()
    if normalized == "mock":
        from .mock import MockASRBackend

        return MockASRBackend()
    if normalized == "cohere-ja":
        from .cohere_ja import CohereJaASRBackend

        return CohereJaASRBackend()
    if normalized == "kotoba-whisper":
        from .kotoba_whisper import KotobaWhisperASRBackend

        return KotobaWhisperASRBackend()
    if normalized == "qwen3-asr":
        from .qwen3_asr import Qwen3ASRBackend

        return Qwen3ASRBackend()
    raise ValueError(f"Unknown ASR backend: {name}")

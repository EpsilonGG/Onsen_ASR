"""Translation backend factory (all real backends are reserved)."""

from __future__ import annotations

from .base import NotInstalledError, TranslationBackend


def create_translation_backend(name: str) -> TranslationBackend:
    normalized = (name or "none").strip().lower()
    if normalized == "sakura":
        from .sakura import SakuraTranslationBackend

        return SakuraTranslationBackend()
    if normalized in ("hy-mt2", "hy_mt2"):
        from .hy_mt2 import HyMT2TranslationBackend

        return HyMT2TranslationBackend()
    if normalized == "none":
        raise ValueError("Translation is disabled; no backend selected")
    raise ValueError(f"Unknown translation backend: {name}")

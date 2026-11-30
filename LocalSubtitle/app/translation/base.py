"""Translation backend contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class NotInstalledError(RuntimeError):
    """Raised when a translation model is reserved but not installed."""


class TranslationBackend(ABC):
    name: str = "base"
    model_id: str | None = None
    is_mock: bool = False

    @abstractmethod
    def translate(self, segments: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
        """Return translated segments. Never copy Japanese as a fake translation."""
        raise NotImplementedError

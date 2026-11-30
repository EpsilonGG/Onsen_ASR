"""Alignment backend contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class NotInstalledError(RuntimeError):
    """Raised when a real aligner is reserved but not installed."""


class AlignmentBackend(ABC):
    name: str = "base"
    model_id: str | None = None
    is_forced_alignment: bool = False

    @abstractmethod
    def align(
        self,
        audio_path: str | Path,
        segments: list[dict[str, Any]],
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """Return {'segments': [...], 'metadata': {...}}."""
        raise NotImplementedError

"""ASR backend contract. Models never write subtitle files directly."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


class NotInstalledError(RuntimeError):
    """Raised when a real model adapter is reserved but not installed."""


@dataclass(frozen=True)
class ASRSegment:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class ASRResult:
    language: str
    segments: list[ASRSegment] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "segments": [asdict(segment) for segment in self.segments],
            "metadata": dict(self.metadata),
        }


class ASRBackend(ABC):
    name: str = "base"
    model_id: str | None = None
    is_mock: bool = False

    @abstractmethod
    def transcribe(self, audio_path: str | Path, config: dict[str, Any]) -> ASRResult:
        """Return raw recognition segments; no subtitle export here."""
        raise NotImplementedError

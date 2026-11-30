"""Deterministic mock ASR for end-to-end pipeline testing.

The output is deliberately labeled as mock and must never be presented as
real Japanese transcription.
"""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

from .base import ASRBackend, ASRResult, ASRSegment

MOCK_TEXTS = (
    "これはモック認識結果です。",
    "実際の音声を認識したものではありません。",
    "パイプラインの動作確認用テキスト。",
)

MOCK_WARNING = "Mock output: for pipeline testing only; not a real Japanese transcription."


def _wave_duration(path: Path) -> float | None:
    try:
        with wave.open(str(path), "rb") as handle:
            frames = handle.getnframes()
            rate = handle.getframerate()
            if rate > 0:
                return frames / rate
    except (OSError, EOFError, wave.Error):
        return None
    return None


class MockASRBackend(ASRBackend):
    name = "mock"
    model_id = None
    is_mock = True

    def transcribe(self, audio_path: str | Path, config: dict[str, Any]) -> ASRResult:
        path = Path(audio_path)
        if not path.is_file():
            raise FileNotFoundError(f"Audio file does not exist: {path}")

        duration_source = "config"
        duration = (config.get("asr") or {}).get("duration_hint")
        if duration is None:
            hint = config.get("duration_hint")
            duration = hint.get("value") if isinstance(hint, dict) else hint
        if duration is None:
            duration = _wave_duration(path)
            duration_source = "wav_header"
        if duration is None:
            duration = 8.0
            duration_source = "fallback"

        try:
            duration = float(duration)
        except (TypeError, ValueError) as exc:
            raise ValueError("duration_hint must be a number") from exc
        if duration <= 0:
            duration = 0.5
            duration_source = "fallback_zero_duration"

        language = (config.get("asr") or {}).get("language") or "ja"
        chunk = 2.5
        segments: list[ASRSegment] = []
        start = 0.0
        index = 0
        while start < duration:
            end = min(start + chunk, duration)
            if end <= start:
                break
            segments.append(
                ASRSegment(
                    start=round(start, 3),
                    end=round(end, 3),
                    text=MOCK_TEXTS[index % len(MOCK_TEXTS)],
                )
            )
            start = end
            index += 1

        return ASRResult(
            language=language,
            segments=segments,
            metadata={
                "backend": self.name,
                "model": None,
                "is_mock": True,
                "mock_warning": MOCK_WARNING,
                "duration_source": duration_source,
                "audio_duration": round(duration, 3),
            },
        )

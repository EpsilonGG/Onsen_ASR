"""FFprobe wrapper: parse media/audio information into plain dictionaries."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .binaries import ToolNotFoundError, require_tool, run_tool


@dataclass(frozen=True)
class AudioStreamInfo:
    index: int
    codec_name: str | None
    codec_long_name: str | None
    sample_rate: int | None
    channels: int | None
    channel_layout: str | None
    bits_per_sample: int | None
    bits_per_raw_sample: int | None
    bit_rate: int | None
    duration: float | None
    sample_fmt: str | None

    @property
    def effective_bit_rate(self) -> int | None:
        """Estimated PCM bit rate for lossless streams; otherwise reported bit rate."""
        if self.bit_rate:
            return self.bit_rate
        if self.sample_rate and self.channels and self.bits_per_sample:
            return self.sample_rate * self.channels * self.bits_per_sample
        if self.sample_rate and self.channels and self.bits_per_raw_sample:
            return self.sample_rate * self.channels * self.bits_per_raw_sample
        return None


@dataclass(frozen=True)
class MediaInfo:
    source_path: str
    format_name: str | None
    duration: float | None
    size_bytes: int
    audio_streams: list[AudioStreamInfo] = field(default_factory=list)
    video_streams: list[dict[str, Any]] = field(default_factory=list)
    ffprobe_version: str | None = None

    @property
    def primary_audio(self) -> AudioStreamInfo | None:
        return self.audio_streams[0] if self.audio_streams else None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["primary_audio"] = (
            asdict(self.primary_audio) if self.primary_audio is not None else None
        )
        return payload


def _as_int(value: Any) -> int | None:
    if value is None or value == "N/A":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or value == "N/A":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_ffprobe_json(payload: dict[str, Any], source_path: str | Path) -> MediaInfo:
    """Parse raw ffprobe JSON. Pure function, usable in tests without FFmpeg."""
    if not isinstance(payload, dict):
        raise ValueError("ffprobe output must be a JSON object")

    audio_streams: list[AudioStreamInfo] = []
    video_streams: list[dict[str, Any]] = []
    for stream in payload.get("streams") or []:
        if not isinstance(stream, dict):
            continue
        if stream.get("codec_type") == "audio":
            audio_streams.append(
                AudioStreamInfo(
                    index=_as_int(stream.get("index")) or len(audio_streams),
                    codec_name=stream.get("codec_name"),
                    codec_long_name=stream.get("codec_long_name"),
                    sample_rate=_as_int(stream.get("sample_rate")),
                    channels=_as_int(stream.get("channels")),
                    channel_layout=stream.get("channel_layout"),
                    bits_per_sample=_as_int(stream.get("bits_per_sample")),
                    bits_per_raw_sample=_as_int(stream.get("bits_per_raw_sample")),
                    bit_rate=_as_int(stream.get("bit_rate")),
                    duration=_as_float(stream.get("duration")),
                    sample_fmt=stream.get("sample_fmt"),
                )
            )
        elif stream.get("codec_type") == "video":
            video_streams.append(
                {
                    "index": stream.get("index"),
                    "codec_name": stream.get("codec_name"),
                    "width": stream.get("width"),
                    "height": stream.get("height"),
                    "r_frame_rate": stream.get("r_frame_rate"),
                }
            )

    format_section = payload.get("format") or {}
    path = Path(source_path)
    return MediaInfo(
        source_path=str(path.resolve()),
        format_name=format_section.get("format_name"),
        duration=_as_float(format_section.get("duration")),
        size_bytes=_as_int(format_section.get("size")) or (path.stat().st_size if path.exists() else 0),
        audio_streams=audio_streams,
        video_streams=video_streams,
        ffprobe_version=(payload.get("program") or {}).get("ffprobe_version"),
    )


_CHANNEL_COUNTS = {
    "mono": 1,
    "stereo": 2,
    "3.0": 3,
    "4.0": 4,
    "5.0": 5,
    "5.1": 6,
    "6.1": 7,
    "7.1": 8,
}


def parse_ffmpeg_probe_text(text: str, source_path: str | Path) -> MediaInfo:
    """Parse `ffmpeg -i` stderr when ffprobe is unavailable.

    This is a clear fallback: ffprobe_version is set to a sentinel and the
    pipeline records a warning instead of pretending ffprobe was used.
    """
    duration: float | None = None
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
    if duration_match:
        hours, minutes, seconds = duration_match.groups()
        duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)

    audio_streams: list[AudioStreamInfo] = []
    video_streams: list[dict[str, Any]] = []
    in_input_section = False
    for line in text.splitlines():
        if line.startswith("Input #"):
            in_input_section = True
            continue
        if line.startswith("Output #") or line.startswith("Stream mapping:"):
            in_input_section = False
            continue
        if not in_input_section:
            continue
        if "Audio:" in line:
            parts = [part.strip() for part in line.split("Audio:", 1)[1].split(",")]
            codec = parts[0].split()[0] if parts and parts[0] else None
            sample_rate: int | None = None
            channels: int | None = None
            bit_rate: int | None = None
            sample_fmt: str | None = None
            for part in parts:
                rate_match = re.match(r"^(\d+)\s*Hz$", part)
                if rate_match:
                    sample_rate = int(rate_match.group(1))
                if part in _CHANNEL_COUNTS:
                    channels = _CHANNEL_COUNTS[part]
                rate_match = re.match(r"^(\d+)\s*kb/s$", part)
                if rate_match:
                    bit_rate = int(rate_match.group(1)) * 1000
                if part in ("s16", "s32", "fltp", "u8", "s24"):
                    sample_fmt = part
            audio_streams.append(
                AudioStreamInfo(
                    index=len(audio_streams),
                    codec_name=codec,
                    codec_long_name=None,
                    sample_rate=sample_rate,
                    channels=channels,
                    channel_layout=None,
                    bits_per_sample=None,
                    bits_per_raw_sample=None,
                    bit_rate=bit_rate,
                    duration=duration,
                    sample_fmt=sample_fmt,
                )
            )
        elif "Video:" in line:
            codec_match = re.search(r"Video:\s*([^,\s]+)", line)
            size_match = re.search(r"(\d+)x(\d+)", line)
            video_streams.append(
                {
                    "index": len(video_streams),
                    "codec_name": codec_match.group(1) if codec_match else None,
                    "width": int(size_match.group(1)) if size_match else None,
                    "height": int(size_match.group(2)) if size_match else None,
                }
            )

    path = Path(source_path)
    return MediaInfo(
        source_path=str(path.resolve()),
        format_name="ffmpeg-stderr-fallback",
        duration=duration,
        size_bytes=path.stat().st_size if path.exists() else 0,
        audio_streams=audio_streams,
        video_streams=video_streams,
        ffprobe_version="ffmpeg-stderr-fallback",
    )


def media_info_from_dict(payload: dict[str, Any]) -> MediaInfo:
    """Rebuild MediaInfo from a cached audio_info.json payload."""
    data = dict(payload)
    data.pop("_cache", None)
    data.pop("primary_audio", None)
    streams = [AudioStreamInfo(**item) for item in data.pop("audio_streams", [])]
    return MediaInfo(**data, audio_streams=streams)


def build_probe_command(path: str | Path, ffprobe: str) -> list[str]:
    return [
        ffprobe,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]


def probe_media(
    path: str | Path,
    ffprobe_path: str | None = None,
    root: Path | None = None,
) -> MediaInfo:
    media_path = Path(path).expanduser()
    if not media_path.is_file():
        raise FileNotFoundError(f"Input file does not exist: {media_path}")
    try:
        ffprobe = require_tool("ffprobe", ffprobe_path, root)
    except ToolNotFoundError:
        ffmpeg = require_tool("ffmpeg", root=root)
        command = [
            ffmpeg,
            "-hide_banner",
            "-nostdin",
            "-i",
            str(media_path),
            "-t",
            "0",
            "-f",
            "null",
            "-",
        ]
        completed = run_tool(command, "ffmpeg")
        info = parse_ffmpeg_probe_text(completed.stderr, media_path)
        if not info.audio_streams:
            raise ValueError(f"No audio stream found in {media_path}")
        return info

    command = build_probe_command(media_path, ffprobe)
    completed = run_tool(command, "ffprobe")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"ffprobe returned invalid JSON for {media_path}: {exc}") from exc
    info = parse_ffprobe_json(payload, media_path)
    if not info.audio_streams:
        raise ValueError(f"No audio stream found in {media_path}")
    return info

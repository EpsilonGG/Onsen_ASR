"""Safe FFmpeg audio extraction.

The original input is opened read-only. Existing work copies are never
overwritten; callers must delete their own generated copy explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .binaries import ToolExecutionError, require_tool, run_tool
from .probe import MediaInfo, probe_media

CODEC_EXTENSIONS = {
    "aac": ".m4a",
    "alac": ".m4a",
    "flac": ".flac",
    "mp3": ".mp3",
    "opus": ".ogg",
    "vorbis": ".ogg",
    "pcm_s16le": ".wav",
    "pcm_s24le": ".wav",
    "pcm_s32le": ".wav",
    "pcm_f32le": ".wav",
}


@dataclass(frozen=True)
class ExtractionResult:
    output_path: Path
    command: list[str]
    mode: str
    codec: str | None
    sample_rate: int | None
    channels: int | None
    size_bytes: int
    source_audio_reused: bool = False
    source_audio_path: Path | None = None


def codec_extension(codec_name: str | None) -> str:
    return CODEC_EXTENSIONS.get((codec_name or "").lower(), ".m4a")


def working_extension(config: dict[str, Any], media_info: MediaInfo) -> str:
    if config["audio"]["working_format"] == "copy":
        return codec_extension(media_info.primary_audio.codec_name if media_info.primary_audio else None)
    return ".wav"


def build_extract_command(
    input_path: str | Path,
    output_path: str | Path,
    mode: str,
    ffmpeg: str,
) -> list[str]:
    """Build an FFmpeg command that never overwrites an existing output."""
    if mode not in ("copy", "pcm"):
        raise ValueError(f"Unknown extraction mode: {mode}")
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-n",
        "-i",
        str(input_path),
        "-map",
        "0:a:0",
        "-vn",
        "-sn",
        "-dn",
        "-c:a",
        "copy" if mode == "copy" else "pcm_s16le",
        str(output_path),
    ]


def _verify_output(output_path: Path) -> int:
    if not output_path.is_file():
        raise ToolExecutionError(f"FFmpeg completed but output is missing: {output_path}")
    size = output_path.stat().st_size
    if size == 0:
        raise ToolExecutionError(f"FFmpeg produced an empty file: {output_path}")
    return size


def extract_audio(
    input_path: str | Path,
    output_path: str | Path,
    config: dict[str, Any],
    media_info: MediaInfo | None = None,
    ffmpeg_path: str | None = None,
    root: Path | None = None,
) -> ExtractionResult:
    """Extract a working audio copy. Source file is never modified."""
    source = Path(input_path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Input file does not exist: {source}")
    target = Path(output_path).expanduser()
    if target.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing work copy: {target}. "
            "Delete it explicitly or re-run the stage with force."
        )
    if media_info is None:
        media_info = probe_media(source, config["audio"].get("ffprobe_path"), root)

    mode = "copy" if config["audio"]["working_format"] == "copy" else "pcm"
    ffmpeg = require_tool("ffmpeg", ffmpeg_path or config["audio"].get("ffmpeg_path"), root)
    command = build_extract_command(source, target, mode, ffmpeg)
    target.parent.mkdir(parents=True, exist_ok=True)
    run_tool(command, "ffmpeg")
    size = _verify_output(target)

    audio = media_info.primary_audio
    return ExtractionResult(
        output_path=target,
        command=command,
        mode=mode,
        codec=audio.codec_name if mode == "copy" else "pcm_s16le",
        sample_rate=audio.sample_rate if audio else None,
        channels=audio.channels if audio else None,
        size_bytes=size,
    )


def extract_source_audio(
    input_path: str | Path,
    output_path: str | Path,
    config: dict[str, Any],
    media_info: MediaInfo,
    ffmpeg_path: str | None = None,
    root: Path | None = None,
) -> ExtractionResult | None:
    """Optionally demux source audio with stream copy.

    Returns None (reuse original audio file) when the input is already
    audio-only, or when save_source_audio is disabled.
    """
    if not config["audio"]["save_source_audio"]:
        return None
    source = Path(input_path).expanduser()
    if not media_info.video_streams:
        return None
    target = Path(output_path).expanduser()
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing source audio: {target}")
    audio = media_info.primary_audio
    extension = codec_extension(audio.codec_name if audio else None)
    target = target.with_suffix(extension)
    ffmpeg = require_tool("ffmpeg", ffmpeg_path or config["audio"].get("ffmpeg_path"), root)
    command = build_extract_command(source, target, "copy", ffmpeg)
    target.parent.mkdir(parents=True, exist_ok=True)
    run_tool(command, "ffmpeg")
    size = _verify_output(target)
    return ExtractionResult(
        output_path=target,
        command=command,
        mode="copy",
        codec=audio.codec_name if audio else None,
        sample_rate=audio.sample_rate if audio else None,
        channels=audio.channels if audio else None,
        size_bytes=size,
    )

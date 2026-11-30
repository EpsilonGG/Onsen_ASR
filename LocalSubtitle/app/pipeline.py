"""Stage-based transcription pipeline with cached intermediate results.

Every stage writes its own JSON. No stage downloads models or uploads files.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import wave
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .alignment.factory import create_alignment_backend
from .asr.base import ASRResult, ASRSegment
from .asr.factory import create_asr_backend
from .config import config_fingerprint, load_config
from .correction.text_corrector import create_corrector
from .exporters import json as json_exporter
from .exporters import srt as srt_exporter
from .paths import WorkspacePaths
from .preprocessing.binaries import find_tool
from .preprocessing.ffmpeg import ExtractionResult, extract_audio, extract_source_audio, working_extension
from .preprocessing.probe import (
    AudioStreamInfo,
    MediaInfo,
    media_info_from_dict,
    probe_media,
)
from .segmentation.boundary_manager import apply_sentence_boundaries
from .segmentation.overlap_resolver import resolve_overlaps
from .segmentation.timestamp_validator import validate_timestamps

SUPPORTED_SUFFIXES = {
    ".mp4", ".mkv", ".mov", ".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg",
}

STAGE_VERSIONS = {
    "metadata": 1,
    "probe": 1,
    "extract": 1,
    "asr": 1,
    "alignment": 1,
    "segmentation": 1,
    "correction": 1,
    "final": 1,
}


class PipelineError(RuntimeError):
    """Raised when a pipeline stage cannot safely continue."""


@dataclass
class PipelineResult:
    task_id: str
    task_dir: Path
    files: dict[str, Path] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    validation: dict[str, Any] = field(default_factory=dict)
    final_payload: dict[str, Any] = field(default_factory=dict)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise PipelineError(f"Expected JSON object in {path}")
    return payload


def _stage_fingerprint(*parts: Any) -> str:
    payload = "\x00".join(str(part) for part in parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _cached_payload(
    path: Path,
    stage: str,
    fingerprint: str,
    force: bool,
) -> dict[str, Any] | None:
    if force or not path.is_file():
        return None
    try:
        payload = _read_json(path)
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    cache = payload.get("_cache") or {}
    if (
        cache.get("stage") == stage
        and cache.get("version") == STAGE_VERSIONS.get(stage)
        and cache.get("fingerprint") == fingerprint
    ):
        return payload
    return None


def _with_cache(
    payload: dict[str, Any],
    stage: str,
    fingerprint: str,
    inputs: dict[str, Any],
) -> dict[str, Any]:
    result = dict(payload)
    result["_cache"] = {
        "stage": stage,
        "version": STAGE_VERSIONS[stage],
        "fingerprint": fingerprint,
        "app_version": __version__,
        "inputs": inputs,
    }
    return result


def _probe_wav_fallback(path: Path) -> MediaInfo:
    """Read WAV header only; used when ffprobe is unavailable (honest fallback)."""
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        rate = handle.getframerate()
        sample_width = handle.getsampwidth()
        frames = handle.getnframes()
    duration = frames / rate if rate > 0 else 0.0
    bits = sample_width * 8
    codec = "pcm_s16le" if bits == 16 else f"pcm_{bits}le"
    stream = AudioStreamInfo(
        index=0,
        codec_name=codec,
        codec_long_name="PCM (WAV header fallback)",
        sample_rate=rate,
        channels=channels,
        channel_layout=None,
        bits_per_sample=bits,
        bits_per_raw_sample=None,
        bit_rate=rate * channels * bits,
        duration=duration,
        sample_fmt="s16" if bits == 16 else None,
    )
    return MediaInfo(
        source_path=str(path.resolve()),
        format_name="wav",
        duration=duration,
        size_bytes=path.stat().st_size,
        audio_streams=[stream],
        video_streams=[],
        ffprobe_version=None,
    )


def _extraction_to_dict(result: ExtractionResult) -> dict[str, Any]:
    return {
        "output_path": str(result.output_path),
        "command": [str(part) for part in result.command],
        "mode": result.mode,
        "codec": result.codec,
        "sample_rate": result.sample_rate,
        "channels": result.channels,
        "size_bytes": result.size_bytes,
        "source_audio_reused": result.source_audio_reused,
        "source_audio_path": str(result.source_audio_path) if result.source_audio_path else None,
    }


def run_transcribe(
    input_path: str | Path,
    output_dir: str | Path | None = None,
    backend_name: str | None = None,
    config: dict[str, Any] | None = None,
    root: str | Path | None = None,
    task_id: str | None = None,
    force: bool = False,
) -> PipelineResult:
    paths = WorkspacePaths(root)
    paths.ensure_layout()
    cfg = copy.deepcopy(config or load_config(paths.root))
    if backend_name:
        cfg["asr"]["backend"] = backend_name

    source = Path(input_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Input file does not exist: {source}")
    if source.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError(
            f"Unsupported input extension {source.suffix!r}. "
            f"Supported: {', '.join(sorted(SUPPORTED_SUFFIXES))}"
        )

    resolved_task_id = task_id or paths.next_task_id()
    task_dir = paths.task_dir(resolved_task_id)
    task_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = task_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    input_hash = _sha256_file(source)
    config_fp = config_fingerprint(cfg)
    warnings: list[str] = []
    files: dict[str, Path] = {}

    # Stage 1: metadata
    metadata_path = task_dir / "metadata.json"
    if metadata_path.exists() and not force:
        existing = _read_json(metadata_path)
        existing_hash = (existing.get("input") or {}).get("sha256")
        if existing_hash and existing_hash != input_hash:
            raise PipelineError(
                f"Task {resolved_task_id} belongs to a different input file. "
                "Use a new --task-id or --force."
            )
    metadata_fp = _stage_fingerprint("metadata", input_hash, config_fp, __version__)
    cached_meta = _cached_payload(metadata_path, "metadata", metadata_fp, force)
    if cached_meta is None:
        metadata = {
            "task_id": resolved_task_id,
            "created_at": _utc_now(),
            "app_version": __version__,
            "input": {
                "path": str(source),
                "name": source.name,
                "suffix": source.suffix.lower(),
                "size_bytes": source.stat().st_size,
                "sha256": input_hash,
            },
            "config": cfg,
            "config_fingerprint": config_fp,
            "stage_versions": STAGE_VERSIONS,
        }
        _write_json(
            metadata_path,
            _with_cache(metadata, "metadata", metadata_fp, {"source_sha256": input_hash}),
        )
    files["metadata"] = metadata_path

    # Stage 2: probe
    probe_path = task_dir / "audio_info.json"
    probe_fp = _stage_fingerprint("probe", input_hash, config_fp, __version__)
    cached_probe = _cached_payload(probe_path, "probe", probe_fp, force)
    if cached_probe is not None:
        media = media_info_from_dict(cached_probe)
    else:
        try:
            media = probe_media(source, cfg["audio"].get("ffprobe_path"), paths.root)
        except Exception as exc:
            if (
                source.suffix.lower() == ".wav"
                and cfg["audio"]["allow_wav_passthrough_without_ffmpeg"]
                and type(exc).__name__ == "ToolNotFoundError"
            ):
                media = _probe_wav_fallback(source)
                warnings.append(
                    "ffprobe not found; audio parameters were read from the WAV header only."
                )
            else:
                raise
        _write_json(
            probe_path,
            _with_cache(
                media.to_dict(),
                "probe",
                probe_fp,
                {"source_sha256": input_hash},
            ),
        )
    files["audio_info"] = probe_path
    if media.ffprobe_version == "ffmpeg-stderr-fallback":
        warnings.append(
            "ffprobe not found; audio parameters were parsed from ffmpeg -i output."
        )

    # Stage 3: working audio extraction
    extension = working_extension(cfg, media)
    work_path = audio_dir / f"working{extension}"
    extract_path = task_dir / "extraction.json"
    extract_fp = _stage_fingerprint("extract", input_hash, config_fp, extension, __version__)
    cached_extract = _cached_payload(extract_path, "extract", extract_fp, force)
    if cached_extract is not None and work_path.is_file():
        extraction = {key: value for key, value in cached_extract.items() if key != "_cache"}
    else:
        if work_path.exists():
            if not force:
                raise PipelineError(
                    f"Work copy already exists but its cache is invalid: {work_path}. "
                    "Re-run with --force to replace it."
                )
            work_path.unlink()
        ffmpeg_path = find_tool("ffmpeg", cfg["audio"].get("ffmpeg_path"), paths.root)
        can_passthrough = (
            source.suffix.lower() == ".wav"
            and extension == ".wav"
            and cfg["audio"]["allow_wav_passthrough_without_ffmpeg"]
        )
        if ffmpeg_path is None and can_passthrough:
            shutil.copy2(source, work_path)
            extraction = {
                "output_path": str(work_path),
                "command": [],
                "mode": "wav_passthrough",
                "codec": media.primary_audio.codec_name if media.primary_audio else None,
                "sample_rate": media.primary_audio.sample_rate if media.primary_audio else None,
                "channels": media.primary_audio.channels if media.primary_audio else None,
                "size_bytes": work_path.stat().st_size,
                "source_audio_reused": False,
                "source_audio_path": None,
                "warning": "FFmpeg not found; WAV copied byte-for-byte as working audio.",
            }
            warnings.append(extraction["warning"])
        else:
            result = extract_audio(
                source,
                work_path,
                cfg,
                media_info=media,
                root=paths.root,
            )
            extraction = _extraction_to_dict(result)
        _write_json(
            extract_path,
            _with_cache(extraction, "extract", extract_fp, {"source_sha256": input_hash}),
        )
    files["extraction"] = extract_path
    files["working_audio"] = work_path

    if cfg["audio"]["save_source_audio"]:
        source_audio_path = audio_dir / f"source{extension}"
        if not source_audio_path.exists():
            source_result = extract_source_audio(
                source,
                source_audio_path,
                cfg,
                media,
                root=paths.root,
            )
            if source_result is not None:
                files["source_audio"] = source_result.output_path

    # Stage 4: ASR
    asr_path = task_dir / "asr_raw.json"
    duration = media.duration if media.duration is not None else 0.0
    runtime_cfg = copy.deepcopy(cfg)
    runtime_cfg["duration_hint"] = {"value": duration, "source": "ffprobe_or_wav_header"}
    asr_fp = _stage_fingerprint(
        "asr", input_hash, config_fp, cfg["asr"]["backend"], duration, __version__
    )
    cached_asr = _cached_payload(asr_path, "asr", asr_fp, force)
    if cached_asr is not None:
        asr_result = ASRResult(
            language=cached_asr["language"],
            segments=[ASRSegment(**item) for item in cached_asr["segments"]],
            metadata=cached_asr.get("metadata") or {},
        )
    else:
        asr_backend = create_asr_backend(cfg["asr"]["backend"])
        asr_result = asr_backend.transcribe(work_path, runtime_cfg)
        _write_json(
            asr_path,
            _with_cache(
                asr_result.to_dict(),
                "asr",
                asr_fp,
                {"source_sha256": input_hash, "backend": cfg["asr"]["backend"]},
            ),
        )
    files["asr_raw"] = asr_path
    asr_segments = [
        {"id": index + 1, "start": item.start, "end": item.end, "text": item.text}
        for index, item in enumerate(asr_result.segments)
    ]

    # Stage 5: alignment (mock is explicitly not forced alignment)
    alignment_path = task_dir / "aligned.json"
    alignment_fp = _stage_fingerprint(
        "alignment", input_hash, asr_fp, cfg["alignment"]["backend"], __version__
    )
    cached_alignment = _cached_payload(alignment_path, "alignment", alignment_fp, force)
    if cached_alignment is not None:
        alignment_segments = list(cached_alignment["segments"])
        alignment_metadata = cached_alignment.get("metadata") or {}
    else:
        alignment_backend = create_alignment_backend(cfg["alignment"]["backend"])
        alignment_payload = alignment_backend.align(work_path, asr_segments, cfg)
        alignment_segments = alignment_payload["segments"]
        alignment_metadata = alignment_payload["metadata"]
        _write_json(
            alignment_path,
            _with_cache(
                alignment_payload,
                "alignment",
                alignment_fp,
                {"source_sha256": input_hash, "asr_fingerprint": asr_fp},
            ),
        )
    files["aligned"] = alignment_path

    # Stage 6: sentence boundaries, overlap handling, validation
    segmentation_path = task_dir / "segmentation.json"
    segmentation_fp = _stage_fingerprint(
        "segmentation",
        alignment_fp,
        config_fp,
        cfg["segmentation"]["split_on_punctuation"],
        cfg["segmentation"]["fix_minor_overlaps"],
        __version__,
    )
    cached_segmentation = _cached_payload(
        segmentation_path, "segmentation", segmentation_fp, force
    )
    if cached_segmentation is not None:
        subtitle_segments = list(cached_segmentation["segments"])
        validation = cached_segmentation["validation"]
    else:
        bounded = apply_sentence_boundaries(
            alignment_segments, cfg["segmentation"]["split_on_punctuation"]
        )
        tolerance = cfg["segmentation"]["tolerance_ms"] / 1000.0
        resolved, overlaps = resolve_overlaps(
            bounded.segments,
            tolerance=tolerance,
            fix_minor=cfg["segmentation"]["fix_minor_overlaps"],
        )
        validation_result = validate_timestamps(
            resolved, audio_duration=duration or None, tolerance=tolerance
        )
        subtitle_segments = resolved
        validation = validation_result.to_dict()
        _write_json(
            segmentation_path,
            _with_cache(
                {
                    "segments": subtitle_segments,
                    "decisions": bounded.to_dict()["decisions"],
                    "overlaps": [issue.to_dict() for issue in overlaps],
                    "validation": validation,
                },
                "segmentation",
                segmentation_fp,
                {"alignment_fingerprint": alignment_fp},
            ),
        )
    files["segmentation"] = segmentation_path
    if not validation.get("ok", True):
        raise PipelineError(
            "Timestamp validation failed; no final subtitles written. "
            + "; ".join(
                f"{item['code']} (segment {item['segment_index']})"
                for item in validation.get("errors", [])
            )
        )

    # Stage 7: Japanese correction (original ASR text stays in asr_raw.json)
    correction_path = task_dir / "corrected.json"
    correction_fp = _stage_fingerprint("correction", segmentation_fp, config_fp, __version__)
    cached_correction = _cached_payload(correction_path, "correction", correction_fp, force)
    if cached_correction is not None:
        corrected_segments = list(cached_correction["segments"])
    else:
        corrector = create_corrector(cfg, paths.root)
        correction_payload = corrector.correct_segments(subtitle_segments)
        corrected_segments = correction_payload["segments"]
        _write_json(
            correction_path,
            _with_cache(
                correction_payload,
                "correction",
                correction_fp,
                {"segmentation_fingerprint": segmentation_fp},
            ),
        )
    files["corrected"] = correction_path

    # Translation is disabled in the MVP; no translated.json is created.
    asr_text_by_id = {item["id"]: item["text"] for item in asr_segments}
    is_mock_asr = bool(asr_result.metadata.get("is_mock"))
    has_forced_alignment = bool(alignment_metadata.get("is_forced_alignment"))
    review_required = is_mock_asr or not has_forced_alignment or bool(validation.get("warnings"))
    final_segments: list[dict[str, Any]] = []
    for segment in corrected_segments:
        source_id = int(segment.get("source_segment_id") or segment.get("id") or 0)
        final_segments.append(
            {
                "id": int(segment.get("id") or 0),
                "start": float(segment["start"]),
                "end": float(segment["end"]),
                "japanese": str(segment.get("japanese") or ""),
                "asr_source_text": asr_text_by_id.get(source_id),
                "chinese": None,
                "speaker": None,
                "review_required": review_required,
                "alignment_source": segment.get("alignment_source"),
                "is_forced_alignment": bool(segment.get("is_forced_alignment", False)),
                "boundary_method": segment.get("boundary_method"),
                "boundary_adjustments": segment.get("boundary_adjustments") or [],
            }
        )

    # Stage 8: final JSON
    final_path = task_dir / "final.json"
    final_fp = _stage_fingerprint("final", correction_fp, config_fp, __version__)
    final_payload = {
        "task_id": resolved_task_id,
        "language": asr_result.language,
        "app_version": __version__,
        "generated_at": _utc_now(),
        "source": {
            "path": str(source),
            "sha256": input_hash,
            "audio_duration": round(duration, 3),
        },
        "asr": {
            "backend": cfg["asr"]["backend"],
            "metadata": asr_result.metadata,
        },
        "alignment": {
            "backend": cfg["alignment"]["backend"],
            "metadata": alignment_metadata,
        },
        "translation": {
            "enabled": False,
            "status": "disabled",
            "note": "No translation model ran; Chinese fields are null, never copied from Japanese.",
        },
        "validation": validation,
        "warnings": warnings,
        "segments": final_segments,
    }
    _write_json(final_path, _with_cache(final_payload, "final", final_fp, {"correction_fingerprint": correction_fp}))
    files["final"] = final_path

    # Stage 9: SRT / JSON exports
    export_segments = [
        {
            "id": item["id"],
            "start": item["start"],
            "end": item["end"],
            "japanese": item["japanese"],
        }
        for item in final_segments
    ]
    task_srt = task_dir / "output.srt"
    task_json = task_dir / "output.json"
    srt_exporter.export_srt(export_segments, task_srt)
    json_exporter.export_json(final_payload, task_json)
    files["srt"] = task_srt
    files["json_export"] = task_json

    if output_dir is not None:
        destination = Path(output_dir).expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=True)
        files["exported_srt"] = srt_exporter.export_srt(
            export_segments, destination / f"{resolved_task_id}.srt"
        )
        files["exported_json"] = json_exporter.export_json(
            final_payload, destination / f"{resolved_task_id}.json"
        )

    return PipelineResult(
        task_id=resolved_task_id,
        task_dir=task_dir,
        files=files,
        warnings=warnings,
        validation=validation,
        final_payload=final_payload,
    )

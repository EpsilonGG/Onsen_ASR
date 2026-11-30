"""Command-line interface for the local-first MVP."""

from __future__ import annotations

import argparse
import ctypes
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .config import ConfigError, load_config
from .paths import PROJECT_ROOT
from .pipeline import PipelineError, _probe_wav_fallback, run_transcribe
from .preprocessing.binaries import find_tool
from .preprocessing.probe import probe_media
from .storage import (
    budget_problems,
    cache_directories,
    clean_project_caches,
    directory_size,
    format_bytes,
    project_usage,
    total_usage,
)


def _fail(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 1


def cmd_transcribe(args: argparse.Namespace) -> int:
    try:
        config = load_config(PROJECT_ROOT)
        result = run_transcribe(
            args.input,
            output_dir=args.output_dir,
            backend_name=args.backend,
            config=config,
            task_id=args.task_id,
            force=args.force,
        )
    except Exception as exc:
        return _fail(f"{type(exc).__name__}: {exc}")

    print(f"task_id: {result.task_id}")
    print("generated files:")
    for key in (
        "metadata",
        "audio_info",
        "extraction",
        "asr_raw",
        "aligned",
        "segmentation",
        "corrected",
        "final",
        "srt",
    ):
        if key in result.files:
            print(f"  {key}: {result.files[key]}")
    for key in ("exported_srt", "exported_json"):
        if key in result.files:
            print(f"  {key}: {result.files[key]}")
    for warning in result.warnings:
        print(f"warning: {warning}")
    metadata = (result.final_payload.get("asr") or {}).get("metadata") or {}
    if metadata.get("is_mock"):
        print("NOTE: Mock ASR output is for pipeline testing only; it is NOT real transcription.")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    path = Path(args.input).expanduser().resolve()
    if not path.is_file():
        return _fail(f"Input file does not exist: {path}")
    try:
        config = load_config(PROJECT_ROOT)
        info = probe_media(path, config["audio"].get("ffprobe_path"), PROJECT_ROOT)
    except Exception as exc:
        if type(exc).__name__ == "ToolNotFoundError" and path.suffix.lower() == ".wav":
            info = _probe_wav_fallback(path)
            print("warning: ffprobe not found; using WAV header fallback.")
        else:
            return _fail(f"{type(exc).__name__}: {exc}")

    print(f"file: {info.source_path}")
    print(f"format: {info.format_name}")
    print(f"duration: {info.duration} s")
    print(f"size: {format_bytes(info.size_bytes)}")
    print(f"audio streams: {len(info.audio_streams)}")
    for stream in info.audio_streams:
        print(
            f"  [{stream.index}] codec={stream.codec_name} "
            f"sample_rate={stream.sample_rate}Hz channels={stream.channels} "
            f"layout={stream.channel_layout} bits={stream.bits_per_sample or stream.bits_per_raw_sample} "
            f"bit_rate={stream.effective_bit_rate}"
        )
    print(f"video streams: {len(info.video_streams)}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    try:
        config = load_config(PROJECT_ROOT)
    except ConfigError as exc:
        return _fail(str(exc))

    print(f"LocalSubtitle {__version__}")
    print(f"Python: {platform.python_version()} ({sys.executable})")
    print(f"OS: {platform.platform()}")
    print(f"CPU: {platform.processor() or 'unknown'}")
    if os.name == "nt":
        avx2 = bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(42))
        print(f"AVX2: {'available' if avx2 else 'NOT available (prefer lightweight models)'}")
    else:
        print("AVX2: not checked on this platform")

    for tool in ("ffmpeg", "ffprobe"):
        found = find_tool(tool, config["audio"].get(f"{tool}_path"), PROJECT_ROOT)
        if found:
            print(f"{tool}: {found}")
        else:
            print(f"{tool}: MISSING - place it in tools/ or add it to PATH")

    model_root = PROJECT_ROOT / "models"
    installed = 0
    for category in ("asr", "aligner", "vad", "translator"):
        directory = model_root / category
        size = directory_size(directory)
        file_count = sum(1 for path in directory.rglob("*") if path.is_file())
        installed += file_count
        print(f"models/{category}: {file_count} file(s), {format_bytes(size)}")
    if installed == 0:
        print("models: no weights installed (expected in the MVP)")

    print(f"backend.mode: {config['backend']['mode']}")
    print(f"asr.backend: {config['asr']['backend']}")
    print(f"offline.enabled: {config['offline']['enabled']}")
    print(f"offline.allow_runtime_download: {config['offline']['allow_runtime_download']}")
    print(f"offline.allow_cloud_fallback: {config['offline']['allow_cloud_fallback']}")

    usage = project_usage(PROJECT_ROOT)
    free = shutil.disk_usage(PROJECT_ROOT).free
    print(f"project usage: {format_bytes(total_usage(usage))}")
    print(f"free disk space: {format_bytes(free)}")
    for problem in budget_problems(usage, config, free):
        print(f"warning: {problem}")
    return 0


def cmd_storage(args: argparse.Namespace) -> int:
    try:
        config = load_config(PROJECT_ROOT)
    except ConfigError as exc:
        return _fail(str(exc))
    usage = project_usage(PROJECT_ROOT)
    free = shutil.disk_usage(PROJECT_ROOT).free
    target = int(config["storage"]["target_gb"]) * 1024**3
    hard = int(config["storage"]["hard_limit_gb"]) * 1024**3
    total = total_usage(usage)

    print("project disk usage:")
    for name, size in usage.items():
        print(f"  {name:18} {format_bytes(size)}")
    print(f"  {'TOTAL':18} {format_bytes(total)}")
    print(f"target: {format_bytes(target)} | hard limit: {format_bytes(hard)}")
    print(f"free space on disk: {format_bytes(free)}")

    problems = budget_problems(usage, config, free)
    if args.check:
        if problems:
            print("BUDGET CHECK FAILED:")
            for problem in problems:
                print(f"  - {problem}")
            return 1
        print("BUDGET CHECK OK")
    else:
        for problem in problems:
            print(f"warning: {problem}")
    return 0


def cmd_cache_list(args: argparse.Namespace) -> int:
    print("cache directories:")
    for entry in cache_directories(PROJECT_ROOT):
        flag = "cleanable" if entry.cleanable else "read-only"
        print(f"  [{flag}] {format_bytes(entry.size_bytes):>12}  {entry.path}  ({entry.description})")
    return 0


def cmd_cache_clean(args: argparse.Namespace) -> int:
    entries = [entry for entry in cache_directories(PROJECT_ROOT) if entry.cleanable]
    print("cache clean scope:")
    for entry in entries:
        print(f"  {format_bytes(entry.size_bytes):>12}  {entry.path}")
    print("This command never deletes models, workspace/tasks, input media, or logs/*.log.")
    try:
        answer = input("Type 'yes' to continue: ").strip().lower()
    except EOFError:
        print("Confirmation required; nothing was deleted.")
        return 0
    if answer != "yes":
        print("Cancelled; nothing was deleted.")
        return 0
    removed = clean_project_caches(PROJECT_ROOT)
    print(f"Removed {len(removed)} cache entry(ies).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="localsubtitle",
        description="Local-first Japanese audio/video transcription toolkit (MVP)",
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    transcribe = subparsers.add_parser("transcribe", help="Transcribe a local audio/video file")
    transcribe.add_argument("input", help="Input audio or video file")
    transcribe.add_argument("--backend", default=None, help="ASR backend (currently: mock)")
    transcribe.add_argument("--output-dir", default=None, help="Directory for exported subtitles")
    transcribe.add_argument("--task-id", default=None, help="Reuse a specific task directory")
    transcribe.add_argument("--force", action="store_true", help="Re-run all stages instead of using cache")
    transcribe.set_defaults(handler=cmd_transcribe)

    inspect = subparsers.add_parser("inspect", help="Show media stream information")
    inspect.add_argument("input", help="Input audio or video file")
    inspect.set_defaults(handler=cmd_inspect)

    doctor = subparsers.add_parser("doctor", help="Check runtime environment")
    doctor.set_defaults(handler=cmd_doctor)

    storage = subparsers.add_parser("storage", help="Report project disk usage")
    storage.add_argument("--check", action="store_true", help="Fail if disk budget is exceeded")
    storage.set_defaults(handler=cmd_storage)

    cache = subparsers.add_parser("cache", help="Inspect or clean allowed caches")
    cache_sub = cache.add_subparsers(dest="cache_command", required=True)
    cache_list = cache_sub.add_parser("list", help="List cache directories and sizes")
    cache_list.set_defaults(handler=cmd_cache_list)
    cache_clean = cache_sub.add_parser("clean", help="Clean allowed caches after confirmation")
    cache_clean.set_defaults(handler=cmd_cache_clean)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 2
    return int(handler(args) or 0)

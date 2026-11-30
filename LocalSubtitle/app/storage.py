"""Disk-budget accounting and conservative cache cleanup."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CacheEntry:
    path: Path
    size_bytes: int
    cleanable: bool
    description: str


def format_bytes(value: int | float) -> str:
    number = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(number) < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(number)} {unit}"
            return f"{number:.2f} {unit}"
        number /= 1024
    return f"{number:.2f} TB"


def directory_size(path: str | Path) -> int:
    target = Path(path)
    if not target.exists():
        return 0
    if target.is_file():
        try:
            return target.stat().st_size
        except OSError:
            return 0
    total = 0
    for directory, _, files in os.walk(target):
        for name in files:
            try:
                total += (Path(directory) / name).stat().st_size
            except OSError:
                continue
    return total


def project_usage(root: str | Path) -> dict[str, int]:
    root_path = Path(root).resolve()
    return {
        ".venv": directory_size(root_path / ".venv"),
        "models": directory_size(root_path / "models"),
        "cache": directory_size(root_path / "cache"),
        "workspace": directory_size(root_path / "workspace"),
        "logs": directory_size(root_path / "logs"),
        "tools": directory_size(root_path / "tools"),
        "code_and_config": sum(
            directory_size(root_path / name)
            for name in ("app", "config", "tests")
        )
        + sum(
            (root_path / name).stat().st_size
            for name in ("main.py", "requirements.txt", ".gitignore")
            if (root_path / name).is_file()
        ),
    }


def total_usage(usage: dict[str, int]) -> int:
    return sum(usage.values())


def budget_problems(
    usage: dict[str, int],
    config: dict[str, Any],
    free_bytes: int,
) -> list[str]:
    storage = config["storage"]
    target = int(storage["target_gb"]) * 1024**3
    hard = int(storage["hard_limit_gb"]) * 1024**3
    reserve = int(storage["reserve_gb"]) * 1024**3
    total = total_usage(usage)
    problems: list[str] = []
    if total >= target:
        problems.append(
            f"Project uses {format_bytes(total)}, at or above the {format_bytes(target)} target."
        )
    if total >= hard:
        problems.append(
            f"HARD LIMIT EXCEEDED: project uses {format_bytes(total)} >= {format_bytes(hard)}."
        )
    if free_bytes < reserve:
        problems.append(
            f"Only {format_bytes(free_bytes)} free on disk; reserve is {format_bytes(reserve)}."
        )
    return problems


def cache_directories(root: str | Path) -> list[CacheEntry]:
    root_path = Path(root).resolve()
    entries = [
        CacheEntry(
            root_path / "cache",
            directory_size(root_path / "cache"),
            True,
            "project cache (cleanable)",
        )
    ]
    logs = root_path / "logs"
    tmp_size = sum(path.stat().st_size for path in logs.glob("*.tmp") if path.is_file())
    entries.append(CacheEntry(logs, tmp_size, True, "logs/*.tmp files (cleanable)"))

    external: list[tuple[Path | None, str]] = [
        (Path(os.environ["HF_HOME"]) if os.environ.get("HF_HOME") else None, "HF_HOME cache"),
        (Path.home() / ".cache" / "huggingface", "Hugging Face cache (read-only check)"),
        (Path.home() / ".cache" / "torch", "Torch cache (read-only check)"),
        (Path.home() / ".cache" / "pip", "pip cache (read-only check)"),
    ]
    seen: set[Path] = set()
    for path, description in external:
        if path is None:
            continue
        resolved = path.resolve()
        if resolved in seen or not resolved.exists():
            continue
        seen.add(resolved)
        entries.append(CacheEntry(resolved, directory_size(resolved), False, description))
    return entries


def clean_project_caches(root: str | Path) -> list[str]:
    """Delete only explicitly allowed cache files. Never touch tasks or models."""
    root_path = Path(root).resolve()
    removed: list[str] = []

    cache_dir = root_path / "cache"
    if cache_dir.is_dir():
        for entry in sorted(cache_dir.iterdir()):
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
                removed.append(str(entry))
            elif entry.is_file() or entry.is_symlink():
                entry.unlink()
                removed.append(str(entry))

    logs = root_path / "logs"
    if logs.is_dir():
        for entry in sorted(logs.glob("*.tmp")):
            if entry.is_file() and not entry.is_symlink():
                entry.unlink()
                removed.append(str(entry))
    return removed

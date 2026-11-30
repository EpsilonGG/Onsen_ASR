"""Locate and execute external tools without ever downloading them.

Search order: explicit config path -> environment variable -> project tools
directory -> parent workspace tools directory -> PATH.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from ..paths import PROJECT_ROOT

ENV_KEYS = {
    "ffmpeg": ("LOCALSUBTITLE_FFMPEG", "FFMPEG_BINARY"),
    "ffprobe": ("LOCALSUBTITLE_FFPROBE", "FFPROBE_BINARY"),
}


class ToolNotFoundError(FileNotFoundError):
    """Raised when a required external tool cannot be found."""


class ToolExecutionError(RuntimeError):
    """Raised when an external tool exits with a failure."""


def binary_name(tool: str) -> str:
    return f"{tool}.exe" if os.name == "nt" else tool


def candidate_paths(tool: str, explicit: str | None = None, root: Path | None = None) -> list[Path]:
    project_root = Path(root).resolve() if root is not None else PROJECT_ROOT
    workspace_root = project_root.parent
    name = binary_name(tool)
    candidates: list[Path] = []

    def add(path: Path | str | None) -> None:
        if path:
            candidate = Path(path).expanduser()
            if candidate not in candidates:
                candidates.append(candidate)

    add(explicit)
    for key in ENV_KEYS.get(tool, ()):
        add(os.environ.get(key))
    for base in (project_root, workspace_root):
        add(base / "tools" / tool / "bin" / name)
        add(base / "tools" / tool / name)
        add(base / "tools" / "bin" / name)
        add(base / "tools" / name)
        add(base / name)
        # User-supplied portable bundle: <root>/ffmpeg/ffmpeg.exe
        add(base / "ffmpeg" / "bin" / name)
        add(base / "ffmpeg" / name)
        add(base / "ffmpeg" / "Streamlink" / "ffmpeg" / name)
    return candidates


def find_tool(tool: str, explicit: str | None = None, root: Path | None = None) -> str | None:
    for candidate in candidate_paths(tool, explicit, root):
        if candidate.is_file():
            return str(candidate.resolve())
    return shutil.which(tool)


def require_tool(tool: str, explicit: str | None = None, root: Path | None = None) -> str:
    found = find_tool(tool, explicit, root)
    if found is None:
        searched = "\n".join(f"  - {path}" for path in candidate_paths(tool, explicit, root))
        raise ToolNotFoundError(
            f"{tool} not found. Place {binary_name(tool)} in the project tools/ "
            f"or parent workspace tools/ directory, add it to PATH, or set "
            f"{ENV_KEYS.get(tool, ('LOCALSUBTITLE_' + tool.upper(),))[0]}.\nSearched:\n{searched}"
        )
    return found


def run_tool(
    command: list[str],
    tool_name: str,
    timeout: int | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run an external tool with captured UTF-8 output and explicit errors."""
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ToolNotFoundError(f"Cannot execute {tool_name}: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ToolExecutionError(f"{tool_name} timed out after {timeout}s") from exc
    if completed.returncode != 0:
        tail = (completed.stderr or "").strip()[-2000:]
        raise ToolExecutionError(
            f"{tool_name} failed with exit code {completed.returncode}.\n{tail}"
        )
    return completed

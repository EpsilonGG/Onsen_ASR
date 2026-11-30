"""Path layout and safe task-directory helpers."""

from __future__ import annotations

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class PathError(ValueError):
    """Raised when a path or task id is unsafe."""


def validate_task_id(task_id: str) -> str:
    if not isinstance(task_id, str) or not TASK_ID_RE.match(task_id):
        raise PathError(
            "Invalid task id; use 1-64 ASCII letters/digits/._- starting with alphanumeric"
        )
    return task_id


class WorkspacePaths:
    """All project paths, derived from a single root."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root).resolve() if root is not None else PROJECT_ROOT
        self.workspace = self.root / "workspace"
        self.tasks = self.workspace / "tasks"
        self.cache = self.root / "cache"
        self.logs = self.root / "logs"
        self.models = self.root / "models"
        self.config = self.root / "config"
        self.tools = self.root / "tools"

    @property
    def input(self) -> Path:
        return self.workspace / "input"

    @property
    def source_audio(self) -> Path:
        return self.workspace / "source_audio"

    @property
    def working_audio(self) -> Path:
        return self.workspace / "working_audio"

    @property
    def transcripts(self) -> Path:
        return self.workspace / "transcripts"

    @property
    def aligned(self) -> Path:
        return self.workspace / "aligned"

    @property
    def corrected(self) -> Path:
        return self.workspace / "corrected"

    @property
    def translated(self) -> Path:
        return self.workspace / "translated"

    @property
    def output(self) -> Path:
        return self.workspace / "output"

    def task_dir(self, task_id: str) -> Path:
        return self.tasks / validate_task_id(task_id)

    def next_task_id(self) -> str:
        self.tasks.mkdir(parents=True, exist_ok=True)
        index = 1
        while True:
            candidate = f"task-{index:03d}"
            if not self.task_dir(candidate).exists():
                return candidate
            index += 1

    def ensure_layout(self) -> None:
        directories = [
            self.workspace,
            self.tasks,
            self.input,
            self.source_audio,
            self.working_audio,
            self.transcripts,
            self.aligned,
            self.corrected,
            self.translated,
            self.output,
            self.cache,
            self.logs,
            self.tools,
            self.models / "asr",
            self.models / "aligner",
            self.models / "vad",
            self.models / "translator",
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    def resolve_inside(self, path: Path | str, base: Path | None = None) -> Path:
        """Resolve a path and ensure it stays inside base (default: project root)."""
        base_path = (base or self.root).resolve()
        resolved = Path(path).resolve() if Path(path).is_absolute() else (base_path / path).resolve()
        try:
            resolved.relative_to(base_path)
        except ValueError as exc:
            raise PathError(f"Path escapes project directory: {path}") from exc
        return resolved

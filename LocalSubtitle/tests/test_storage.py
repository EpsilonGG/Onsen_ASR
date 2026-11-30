"""Disk budget and conservative cache cleanup tests."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from app.config import load_config
from app.paths import PROJECT_ROOT, WorkspacePaths
from app.storage import (
    budget_problems,
    cache_directories,
    clean_project_caches,
    directory_size,
    format_bytes,
    project_usage,
    total_usage,
)


class StorageTests(unittest.TestCase):
    def test_format_bytes(self) -> None:
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(2 * 1024**2), "2.00 MB")

    def test_directory_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a").write_bytes(b"1234")
            (root / "sub").mkdir()
            (root / "sub" / "b").write_bytes(b"123456")
            self.assertEqual(directory_size(root), 10)
            self.assertEqual(directory_size(root / "missing"), 0)

    def test_budget_problems(self) -> None:
        config = load_config(PROJECT_ROOT)
        self.assertEqual(
            budget_problems({"models": 100}, config, free_bytes=10 * 1024**3), []
        )
        problems = budget_problems(
            {"models": 16 * 1024**3}, config, free_bytes=10 * 1024**3
        )
        self.assertTrue(any("HARD LIMIT EXCEEDED" in item for item in problems))

    def test_cache_clean_does_not_touch_tasks_or_logs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            WorkspacePaths(root).ensure_layout()
            shutil.copytree(PROJECT_ROOT / "config", root / "config")

            (root / "cache" / "junk.bin").write_bytes(b"x" * 100)
            (root / "cache" / "nested").mkdir()
            (root / "cache" / "nested" / "more.bin").write_bytes(b"y" * 100)
            (root / "logs" / "scratch.tmp").write_bytes(b"z" * 10)
            (root / "logs" / "app.log").write_text("keep me", encoding="utf-8")
            (root / "workspace" / "tasks" / "task-001").mkdir()
            (root / "workspace" / "tasks" / "task-001" / "final.json").write_text(
                "{}", encoding="utf-8"
            )

            entries = [entry for entry in cache_directories(root) if entry.cleanable]
            self.assertTrue(entries)
            removed = clean_project_caches(root)

            self.assertTrue(any("junk.bin" in item for item in removed))
            self.assertTrue(any("scratch.tmp" in item for item in removed))
            self.assertFalse((root / "cache" / "junk.bin").exists())
            self.assertFalse((root / "cache" / "nested").exists())
            self.assertTrue((root / "logs" / "app.log").exists())
            self.assertTrue(
                (root / "workspace" / "tasks" / "task-001" / "final.json").exists()
            )

    def test_project_usage_has_expected_categories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            WorkspacePaths(root).ensure_layout()
            usage = project_usage(root)
            self.assertIn("models", usage)
            self.assertIn("workspace", usage)
            self.assertGreaterEqual(total_usage(usage), 0)


if __name__ == "__main__":
    unittest.main()

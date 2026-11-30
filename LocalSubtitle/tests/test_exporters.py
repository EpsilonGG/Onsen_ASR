"""JSON and SRT export tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.exporters.common import ExportError
from app.exporters.json import export_json
from app.exporters.srt import build_srt, export_srt, format_timestamp

SEGMENTS = [
    {"id": 1, "start": 0.52, "end": 2.81, "japanese": "日本語の原文。"},
    {"id": 2, "start": 3.0, "end": 5.123, "japanese": "二つ目の文！"},
]


class TimestampFormatTests(unittest.TestCase):
    def test_format_timestamp(self) -> None:
        self.assertEqual(format_timestamp(0), "00:00:00,000")
        self.assertEqual(format_timestamp(61.234), "00:01:01,234")
        self.assertEqual(format_timestamp(3661.5), "01:01:01,500")

    def test_invalid_timestamp(self) -> None:
        for value in (-1, float("nan"), float("inf"), "abc"):
            with self.assertRaises(ExportError):
                format_timestamp(value)


class ExportTests(unittest.TestCase):
    def test_json_utf8_and_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = export_json({"task_id": "t1", "segments": SEGMENTS}, Path(tmp) / "out.json")
            text = path.read_text(encoding="utf-8")
            self.assertIn("日本語の原文。", text)
            self.assertNotIn("\\u65e5", text)
            payload = json.loads(text)
            self.assertEqual(payload["segments"][0]["id"], 1)

    def test_srt_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = export_srt(SEGMENTS, Path(tmp) / "out.srt")
            text = path.read_text(encoding="utf-8")
            self.assertIn("00:00:00,520 --> 00:00:02,810", text)
            self.assertIn("日本語の原文。", text)
            self.assertIn("2\n00:00:03,000 --> 00:00:05,123\n二つ目の文！", text)

    def test_json_and_srt_are_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            json_path = export_json({"segments": SEGMENTS}, Path(tmp) / "out.json")
            srt_path = export_srt(SEGMENTS, Path(tmp) / "out.srt")
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            blocks = srt_path.read_text(encoding="utf-8").strip().split("\n\n")
            self.assertEqual(len(blocks), len(payload["segments"]))
            for block, segment in zip(blocks, payload["segments"]):
                lines = block.split("\n")
                self.assertEqual(int(lines[0]), segment["id"])
                self.assertEqual(lines[2], segment["japanese"])
                self.assertEqual(format_timestamp(segment["start"]), lines[1].split(" --> ")[0])

    def test_empty_text_rejected(self) -> None:
        with self.assertRaises(ExportError):
            build_srt([{"id": 1, "start": 0.0, "end": 1.0, "japanese": "  "}])

    def test_invalid_timestamps_rejected(self) -> None:
        for start, end in ((-1.0, 1.0), (1.0, 1.0), (2.0, 1.0), (float("nan"), 1.0)):
            with self.assertRaises(ExportError):
                build_srt([{"id": 1, "start": start, "end": end, "japanese": "テスト"}])


if __name__ == "__main__":
    unittest.main()

"""Full mock-pipeline and intermediate-cache tests."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

from app.asr.mock import MockASRBackend
from app.config import load_config
from app.paths import PROJECT_ROOT, WorkspacePaths
from app.pipeline import PipelineError, run_transcribe


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        shutil.copytree(PROJECT_ROOT / "config", self.root / "config")
        WorkspacePaths(self.root).ensure_layout()
        self.source = self.root / "input.wav"
        with wave.open(str(self.source), "wb") as handle:
            handle.setnchannels(2)
            handle.setsampwidth(2)
            handle.setframerate(16000)
            handle.writeframes(b"\x00\x00" * 16000 * 4)
        self.before_hash = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.config = load_config(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_pipeline(self, **kwargs):
        return run_transcribe(
            self.source,
            config=self.config,
            root=self.root,
            **kwargs,
        )

    def test_full_mock_pipeline(self) -> None:
        result = self.run_pipeline(output_dir=self.root / "exports")
        for key in (
            "metadata",
            "audio_info",
            "asr_raw",
            "aligned",
            "corrected",
            "final",
            "srt",
        ):
            self.assertTrue(result.files[key].is_file(), key)
        self.assertFalse((result.task_dir / "translated.json").exists())
        self.assertTrue((result.task_dir / "audio" / "working.wav").is_file())
        self.assertTrue(result.files["exported_srt"].is_file())
        self.assertTrue(result.files["exported_json"].is_file())

        payload = result.final_payload
        self.assertEqual(payload["language"], "ja")
        self.assertTrue(payload["asr"]["metadata"]["is_mock"])
        self.assertFalse(payload["alignment"]["metadata"]["is_forced_alignment"])
        self.assertTrue(payload["segments"])
        for segment in payload["segments"]:
            self.assertIsNone(segment["chinese"])
            self.assertTrue(segment["review_required"])
            self.assertNotIn("confidence", segment)

        srt_text = result.files["srt"].read_text(encoding="utf-8")
        self.assertIn("これはモック認識結果です。", srt_text)
        self.assertEqual(
            hashlib.sha256(self.source.read_bytes()).hexdigest(),
            self.before_hash,
            "original input was modified",
        )

    def test_intermediate_cache_is_reused(self) -> None:
        first = self.run_pipeline(task_id="task-cached")
        self.assertTrue(first.files["asr_raw"].is_file())
        with mock.patch.object(
            MockASRBackend,
            "transcribe",
            side_effect=AssertionError("ASR should not run again from cache"),
        ):
            second = self.run_pipeline(task_id="task-cached")
        self.assertEqual(second.task_id, first.task_id)
        self.assertTrue(second.files["final"].is_file())

    def test_force_rebuilds_stages(self) -> None:
        self.run_pipeline(task_id="task-force")
        with mock.patch.object(
            MockASRBackend, "transcribe", wraps=MockASRBackend().transcribe
        ) as spy:
            self.run_pipeline(task_id="task-force", force=True)
        self.assertEqual(spy.call_count, 1)

    def test_task_id_cannot_be_reused_for_other_input(self) -> None:
        self.run_pipeline(task_id="task-locked")
        other = self.root / "other.wav"
        shutil.copy2(self.source, other)
        other.write_bytes(other.read_bytes() + b"extra")
        with self.assertRaises(PipelineError):
            run_transcribe(
                other,
                config=self.config,
                root=self.root,
                task_id="task-locked",
            )

    def test_non_wav_without_ffmpeg_fails_clearly(self) -> None:
        fake_video = self.root / "movie.mp4"
        fake_video.write_bytes(b"not a real mp4")
        with mock.patch("app.pipeline.find_tool", return_value=None):
            with self.assertRaises(Exception) as ctx:
                run_transcribe(
                    fake_video,
                    config=self.config,
                    root=self.root,
                    task_id="task-no-ffmpeg",
                )
        self.assertIn("not found", str(ctx.exception).lower())

    def test_invalid_task_id(self) -> None:
        with self.assertRaises(ValueError):
            self.run_pipeline(task_id="../escape")


if __name__ == "__main__":
    unittest.main()

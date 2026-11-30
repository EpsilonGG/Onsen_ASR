"""ASR interface and mock backend tests."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path

from app.asr import NotInstalledError
from app.asr.factory import create_asr_backend
from app.asr.mock import MOCK_WARNING, MockASRBackend
from app.config import load_config


class MockASRTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config()

    def _make_wave(self, directory: Path, seconds: float = 4.0) -> Path:
        path = directory / "audio.wav"
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(2)
            handle.setsampwidth(2)
            handle.setframerate(16000)
            handle.writeframes(b"\x00\x00" * int(16000 * seconds))
        return path

    def test_mock_result_shape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audio = self._make_wave(Path(tmp))
            backend = MockASRBackend()
            result = backend.transcribe(audio, self.config)
            payload = result.to_dict()
            self.assertEqual(payload["language"], "ja")
            self.assertIsInstance(payload["segments"], list)
            self.assertTrue(payload["segments"])
            self.assertEqual(payload["metadata"]["backend"], "mock")
            self.assertIsNone(payload["metadata"]["model"])
            self.assertTrue(payload["metadata"]["is_mock"])
            self.assertIn("Mock output", payload["metadata"]["mock_warning"])
            for segment in payload["segments"]:
                self.assertIn("text", segment)
                self.assertGreater(segment["end"], segment["start"])
                self.assertNotIn("confidence", segment)

    def test_mock_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audio = self._make_wave(Path(tmp))
            config = dict(self.config)
            first = MockASRBackend().transcribe(audio, config).to_dict()
            second = MockASRBackend().transcribe(audio, config).to_dict()
            self.assertEqual(first, second)

    def test_mock_duration_from_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audio = self._make_wave(Path(tmp), seconds=1.0)
            config = {"asr": {"language": "ja", "duration_hint": 6.0}}
            result = MockASRBackend().transcribe(audio, config)
            self.assertEqual(result.metadata["duration_source"], "config")
            self.assertAlmostEqual(result.segments[-1].end, 6.0, places=3)

    def test_mock_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                MockASRBackend().transcribe(Path(tmp) / "missing.wav", self.config)


class FactoryTests(unittest.TestCase):
    def test_factory_mock(self) -> None:
        backend = create_asr_backend("mock")
        self.assertTrue(backend.is_mock)

    def test_factory_rejects_unknown(self) -> None:
        with self.assertRaises(ValueError):
            create_asr_backend("does-not-exist")

    def test_reserved_adapters_do_not_download(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "audio.wav"
            audio.write_bytes(b"stub")
            for name in ("cohere-ja", "kotoba-whisper", "qwen3-asr"):
                backend = create_asr_backend(name)
                self.assertFalse(backend.is_mock)
                with self.assertRaises(NotInstalledError):
                    backend.transcribe(audio, {})


if __name__ == "__main__":
    unittest.main()

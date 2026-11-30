"""Preprocessing tests. No FFmpeg installation is required for the core tests."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.config import load_config
from app.preprocessing import binaries, ffmpeg, probe

SAMPLE_PROBE = {
    "program": {"ffprobe_version": "7.0"},
    "streams": [
        {
            "index": 0,
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
            "r_frame_rate": "30/1",
        },
        {
            "index": 1,
            "codec_type": "audio",
            "codec_name": "flac",
            "sample_rate": "48000",
            "channels": 2,
            "channel_layout": "stereo",
            "bits_per_raw_sample": "24",
            "duration": "12.5",
        },
    ],
    "format": {"format_name": "matroska,webm", "duration": "12.5", "size": "123456"},
}


class ProbeTests(unittest.TestCase):
    def test_parse_ffprobe_json(self) -> None:
        info = probe.parse_ffprobe_json(SAMPLE_PROBE, "sample.mkv")
        self.assertEqual(info.format_name, "matroska,webm")
        self.assertEqual(info.duration, 12.5)
        self.assertEqual(len(info.audio_streams), 1)
        self.assertEqual(len(info.video_streams), 1)
        audio = info.primary_audio
        self.assertIsNotNone(audio)
        self.assertEqual(audio.codec_name, "flac")
        self.assertEqual(audio.sample_rate, 48000)
        self.assertEqual(audio.channels, 2)
        self.assertEqual(audio.effective_bit_rate, 48000 * 2 * 24)
        self.assertEqual(info.to_dict()["primary_audio"]["codec_name"], "flac")

    def test_probe_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.mp4"
            with self.assertRaises(FileNotFoundError):
                probe.probe_media(missing)

    def test_build_probe_command(self) -> None:
        command = probe.build_probe_command("a b.mp4", "ffprobe.exe")
        self.assertIn("-print_format", command)
        self.assertIn("json", command)
        self.assertEqual(command[-1], "a b.mp4")

    def test_parse_ffmpeg_probe_fallback(self) -> None:
        text = (
            "Input #0, wav, from 'clip.mp4':\n"
            "  Duration: 00:00:08.00, start: 0.000000, bitrate: 520 kb/s\n"
            "  Stream #0:0: Video: h264, yuv420p, 1280x720, 30 fps\n"
            "  Stream #0:1: Audio: pcm_s16le, 16000 Hz, stereo, s16, 512 kb/s\n"
            "Output #0, null, to 'pipe:':\n"
            "  Stream #0:0: Audio: pcm_s16le, 16000 Hz, stereo, s16, 512 kb/s\n"
        )
        info = probe.parse_ffmpeg_probe_text(text, "clip.mp4")
        self.assertEqual(info.duration, 8.0)
        self.assertEqual(info.ffprobe_version, "ffmpeg-stderr-fallback")
        self.assertEqual(len(info.video_streams), 1)
        self.assertEqual(info.video_streams[0]["width"], 1280)
        audio = info.primary_audio
        self.assertIsNotNone(audio)
        self.assertEqual(audio.codec_name, "pcm_s16le")
        self.assertEqual(audio.sample_rate, 16000)
        self.assertEqual(audio.channels, 2)
        self.assertEqual(audio.bit_rate, 512000)


class BinaryDiscoveryTests(unittest.TestCase):
    def test_missing_ffmpeg_error(self) -> None:
        with mock.patch.object(binaries, "find_tool", return_value=None):
            with self.assertRaises(binaries.ToolNotFoundError) as ctx:
                binaries.require_tool("ffmpeg")
        self.assertIn("ffmpeg not found", str(ctx.exception))

    def test_explicit_executable_wins(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / binaries.binary_name("ffmpeg")
            fake.write_text("stub", encoding="utf-8")
            found = binaries.find_tool("ffmpeg", explicit=str(fake))
            self.assertEqual(found, str(fake.resolve()))

    def test_project_ffmpeg_folder_is_discovered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle = root / "ffmpeg"
            bundle.mkdir()
            fake = bundle / binaries.binary_name("ffmpeg")
            fake.write_text("stub", encoding="utf-8")
            found = binaries.find_tool("ffmpeg", root=root)
            self.assertEqual(found, str(fake.resolve()))


class ExtractionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_config()
        self.info = probe.parse_ffprobe_json(SAMPLE_PROBE, "sample.mkv")

    def test_build_extract_command_never_overwrites(self) -> None:
        command = ffmpeg.build_extract_command("in.mp4", "out.wav", "pcm", "ffmpeg.exe")
        self.assertIn("-n", command)
        self.assertIn("pcm_s16le", command)
        self.assertEqual(command[-1], "out.wav")
        self.assertEqual(command[-3:], ["-c:a", "pcm_s16le", "out.wav"])

    def test_working_extension_copy_mode(self) -> None:
        self.config["audio"]["working_format"] = "copy"
        self.assertEqual(ffmpeg.working_extension(self.config, self.info), ".flac")

    def test_refuses_existing_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in.wav"
            source.write_bytes(b"fake")
            target = Path(tmp) / "out.wav"
            target.write_bytes(b"already here")
            with self.assertRaises(FileExistsError):
                ffmpeg.extract_audio(source, target, self.config, media_info=self.info)

    @unittest.skipUnless(
        binaries.find_tool("ffmpeg"),
        "requires FFmpeg in PATH or workspace tools/",
    )
    def test_real_extraction_preserves_original(self) -> None:
        import wave

        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "input.wav"
            with wave.open(str(source), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(16000)
                handle.writeframes(b"\x00\x00" * 1600)
            before = hashlib.sha256(source.read_bytes()).hexdigest()

            info = probe.probe_media(source)
            target = Path(tmp) / "work.wav"
            result = ffmpeg.extract_audio(source, target, self.config, media_info=info)
            self.assertTrue(target.exists())
            self.assertGreater(result.size_bytes, 0)
            self.assertEqual(
                hashlib.sha256(source.read_bytes()).hexdigest(),
                before,
                "original audio was modified",
            )
            self.assertTrue(result.command[0])


if __name__ == "__main__":
    unittest.main()

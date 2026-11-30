"""Segmentation, alignment, correction and translation-stub tests."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path

from app.alignment.factory import create_alignment_backend
from app.correction.text_corrector import TextCorrector
from app.segmentation.boundary_manager import apply_sentence_boundaries
from app.segmentation.overlap_resolver import find_overlaps, resolve_overlaps
from app.segmentation.sentence_splitter import split_sentences
from app.translation import NotInstalledError
from app.translation.factory import create_translation_backend
from app.translation.translation_checker import compare_translations


class SentenceSplitterTests(unittest.TestCase):
    def test_full_width_punctuation(self) -> None:
        self.assertEqual(
            split_sentences("こんにちは。ありがとう！本当？"),
            ["こんにちは。", "ありがとう！", "本当？"],
        )

    def test_half_width_punctuation(self) -> None:
        self.assertEqual(split_sentences("Really? Yes!"), ["Really?", "Yes!"])

    def test_no_punctuation_and_empty(self) -> None:
        self.assertEqual(split_sentences("日本語の文"), ["日本語の文"])
        self.assertEqual(split_sentences("   "), [])

    def test_newline_is_not_sentence_end(self) -> None:
        self.assertEqual(split_sentences("一行目\n二行目。"), ["一行目 二行目。"])


class BoundaryManagerTests(unittest.TestCase):
    def test_single_sentence_keeps_asr_range(self) -> None:
        result = apply_sentence_boundaries(
            [{"id": 1, "start": 0.5, "end": 2.8, "text": "原文。"}]
        )
        self.assertEqual(len(result.segments), 1)
        self.assertEqual(result.segments[0]["start"], 0.5)
        self.assertEqual(result.segments[0]["end"], 2.8)
        self.assertEqual(result.segments[0]["boundary_method"], "original_asr_range")
        self.assertTrue(result.decisions[0].split is False)

    def test_multi_sentence_split_is_proportional(self) -> None:
        result = apply_sentence_boundaries(
            [{"id": 3, "start": 0.0, "end": 4.0, "text": "短い。長い文章です。"}]
        )
        self.assertEqual(len(result.segments), 2)
        self.assertEqual(result.segments[0]["source_segment_id"], 3)
        self.assertLess(result.segments[0]["start"], result.segments[0]["end"])
        self.assertLess(result.segments[0]["end"], result.segments[1]["end"])
        self.assertEqual(result.segments[-1]["end"], 4.0)
        self.assertTrue(result.decisions[0].split)

    def test_gaps_are_not_closed(self) -> None:
        result = apply_sentence_boundaries(
            [
                {"id": 1, "start": 0.0, "end": 1.0, "text": "一つ。"},
                {"id": 2, "start": 3.0, "end": 4.0, "text": "二つ。"},
            ]
        )
        self.assertEqual(result.segments[0]["end"], 1.0)
        self.assertEqual(result.segments[1]["start"], 3.0)


class OverlapResolverTests(unittest.TestCase):
    def test_report_only_by_default(self) -> None:
        segments = [
            {"id": 1, "start": 0.0, "end": 1.02, "text": "A"},
            {"id": 2, "start": 1.0, "end": 2.0, "text": "B"},
        ]
        fixed, issues = resolve_overlaps(segments, tolerance=0.05)
        self.assertEqual(fixed[0]["end"], 1.02)
        self.assertEqual(len(issues), 1)
        self.assertTrue(issues[0].minor)

    def test_minor_overlap_can_be_trimmed(self) -> None:
        segments = [
            {"id": 1, "start": 0.0, "end": 1.02, "text": "A"},
            {"id": 2, "start": 1.0, "end": 2.0, "text": "B"},
        ]
        fixed, _ = resolve_overlaps(segments, tolerance=0.05, fix_minor=True)
        self.assertEqual(fixed[0]["end"], 1.0)
        self.assertEqual(fixed[0]["boundary_adjustments"][0]["type"], "minor_overlap_trim")

    def test_large_overlap_is_preserved(self) -> None:
        segments = [
            {"id": 1, "start": 0.0, "end": 2.0, "text": "A"},
            {"id": 2, "start": 1.0, "end": 3.0, "text": "B"},
        ]
        fixed, issues = resolve_overlaps(segments, tolerance=0.05, fix_minor=True)
        self.assertEqual(fixed[0]["end"], 2.0)
        self.assertFalse(issues[0].minor)
        self.assertEqual(len(find_overlaps(fixed)), 1)


class AlignmentTests(unittest.TestCase):
    def test_mock_alignment_is_not_forced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "a.wav"
            with wave.open(str(audio), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(8000)
                handle.writeframes(b"\x00\x00" * 800)
            backend = create_alignment_backend("mock")
            result = backend.align(
                audio,
                [{"id": 1, "start": 0.0, "end": 0.5, "text": "テスト。"}],
                {},
            )
            self.assertFalse(result["metadata"]["is_forced_alignment"])
            self.assertEqual(result["metadata"]["backend"], "mock")
            self.assertEqual(
                result["segments"][0]["alignment_source"], "mock_passthrough"
            )
            self.assertFalse(backend.is_forced_alignment)

    def test_real_aligners_are_not_installed(self) -> None:
        for name in ("wav2vec2-aligner-ja", "qwen3-forced-aligner"):
            backend = create_alignment_backend(name)
            with self.assertRaises(Exception):
                backend.align("missing.wav", [], {})


class CorrectionTests(unittest.TestCase):
    def test_exact_replacement_preserves_original(self) -> None:
        corrector = TextCorrector({"間違い": "正しい"})
        result = corrector.correct_segments(
            [{"id": 1, "start": 0.0, "end": 1.0, "japanese": "これは間違いです。"}]
        )
        segment = result["segments"][0]
        self.assertEqual(segment["japanese"], "これは正しいです。")
        self.assertEqual(segment["original_japanese"], "これは間違いです。")
        self.assertEqual(result["metadata"]["changes"][0]["segment_id"], 1)


class TranslationStubTests(unittest.TestCase):
    def test_no_fake_translation(self) -> None:
        for name in ("sakura", "hy-mt2"):
            backend = create_translation_backend(name)
            self.assertFalse(backend.is_mock)
            with self.assertRaises(NotInstalledError):
                backend.translate([{"id": 1, "japanese": "原文", "chinese": None}], {})

    def test_compare_translations(self) -> None:
        differences = compare_translations(
            [{"id": 1, "chinese": "甲"}, {"id": 2, "chinese": "乙"}],
            [{"id": 1, "chinese": "甲"}, {"id": 2, "chinese": "丙"}],
        )
        self.assertEqual(len(differences), 1)
        self.assertEqual(differences[0]["id"], 2)
        self.assertTrue(differences[0]["review_required"])


if __name__ == "__main__":
    unittest.main()

"""Timestamp validation tests."""

from __future__ import annotations

import unittest

from app.segmentation.timestamp_validator import validate_timestamps


def segment(start: float, end: float, text: str = "日本語。", **extra):
    return {"id": 1, "start": start, "end": end, "text": text, **extra}


class TimestampValidatorTests(unittest.TestCase):
    def test_valid_timeline(self) -> None:
        result = validate_timestamps(
            [segment(0.0, 1.0), segment(1.5, 3.0)], audio_duration=5.0
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.issues, [])

    def test_negative_start(self) -> None:
        result = validate_timestamps([segment(-0.1, 1.0)])
        self.assertFalse(result.ok)
        self.assertIn("NEGATIVE_START", [issue.code for issue in result.errors])

    def test_negative_end(self) -> None:
        result = validate_timestamps([segment(-2.0, -1.0)])
        self.assertFalse(result.ok)
        self.assertIn("NEGATIVE_END", [issue.code for issue in result.errors])

    def test_end_not_after_start(self) -> None:
        self.assertIn(
            "END_NOT_AFTER_START",
            [issue.code for issue in validate_timestamps([segment(1.0, 0.9)]).errors],
        )
        self.assertIn(
            "END_NOT_AFTER_START",
            [issue.code for issue in validate_timestamps([segment(1.0, 1.0)]).errors],
        )

    def test_beyond_audio_duration(self) -> None:
        result = validate_timestamps(
            [segment(9.0, 12.0), segment(12.0, 13.0)], audio_duration=10.0
        )
        self.assertFalse(result.ok)
        codes = [issue.code for issue in result.errors]
        self.assertIn("END_BEYOND_AUDIO", codes)
        self.assertIn("START_BEYOND_AUDIO", codes)

    def test_tolerance_allows_small_overshoot(self) -> None:
        result = validate_timestamps(
            [segment(0.0, 10.02)], audio_duration=10.0, tolerance=0.05
        )
        self.assertTrue(result.ok)

    def test_overlap_is_warning_not_error(self) -> None:
        result = validate_timestamps(
            [
                {"id": 1, "start": 0.0, "end": 2.0, "text": "A"},
                {"id": 2, "start": 1.0, "end": 3.0, "text": "B"},
            ],
            audio_duration=4.0,
        )
        self.assertTrue(result.ok)
        self.assertEqual([issue.code for issue in result.warnings], ["OVERLAP"])

    def test_empty_text(self) -> None:
        result = validate_timestamps([segment(0.0, 1.0, "")])
        self.assertIn("EMPTY_TEXT", [issue.code for issue in result.errors])

    def test_non_finite(self) -> None:
        result = validate_timestamps([segment(float("nan"), 1.0)])
        self.assertIn("NON_FINITE_TIMESTAMP", [issue.code for issue in result.errors])

    def test_to_dict(self) -> None:
        payload = validate_timestamps([segment(-1.0, 0.0)]).to_dict()
        self.assertFalse(payload["ok"])
        self.assertEqual(len(payload["errors"]), 1)
        self.assertEqual(payload["errors"][0]["severity"], "error")


if __name__ == "__main__":
    unittest.main()

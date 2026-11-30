"""Configuration loading, defaults and validation tests."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from app.config import ConfigError, config_fingerprint, load_config, parse_yaml
from app.paths import PROJECT_ROOT


class ConfigTests(unittest.TestCase):
    def test_parse_yaml_subset(self) -> None:
        parsed = parse_yaml(
            "# comment\n"
            "enabled: true\n"
            "name: \"none\"\n"
            "count: 12\n"
            "ratio: 0.5\n"
            "empty: null\n"
            "section:\n"
            "  value: false\n"
            "items:\n"
            "  - one\n"
            "  - two\n"
        )
        self.assertEqual(
            parsed,
            {
                "enabled": True,
                "name": "none",
                "count": 12,
                "ratio": 0.5,
                "empty": None,
                "section": {"value": False},
                "items": ["one", "two"],
            },
        )

    def test_defaults_load(self) -> None:
        config = load_config(PROJECT_ROOT)
        self.assertEqual(config["backend"]["mode"], "local")
        self.assertEqual(config["asr"]["backend"], "mock")
        self.assertFalse(config["translation"]["enabled"])
        self.assertTrue(config["offline"]["enabled"])

    def test_dotted_override(self) -> None:
        config = load_config(PROJECT_ROOT, overrides={"asr.backend": "cohere-ja"})
        self.assertEqual(config["asr"]["backend"], "cohere-ja")

    def test_fingerprint_changes_with_config(self) -> None:
        first = config_fingerprint(load_config(PROJECT_ROOT))
        second = config_fingerprint(load_config(PROJECT_ROOT, overrides={"asr.language": "en"}))
        self.assertNotEqual(first, second)

    def test_cloud_mode_rejected(self) -> None:
        with self.assertRaises(ConfigError) as ctx:
            load_config(PROJECT_ROOT, overrides={"backend.mode": "cloud"})
        self.assertIn("local only", str(ctx.exception))

    def test_runtime_download_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            load_config(PROJECT_ROOT, overrides={"offline.allow_runtime_download": True})

    def test_translation_enabled_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            load_config(PROJECT_ROOT, overrides={"translation.enabled": True})

    def test_missing_type_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(PROJECT_ROOT / "config", root / "config")
            (root / "config" / "storage.yaml").write_text("target_gb: ten\n", encoding="utf-8")
            with self.assertRaises(ConfigError) as ctx:
                load_config(root)
            self.assertIn("storage.target_gb", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

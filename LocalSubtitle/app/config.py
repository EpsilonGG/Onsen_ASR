"""Configuration loading with a small stdlib-only YAML subset parser.

Supported YAML: indentation-based mappings, scalar values, and simple lists.
No third-party dependency is required; the MVP must run fully offline.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from .paths import PROJECT_ROOT

DEFAULT_CONFIG: dict[str, Any] = {
    "backend": {"mode": "local"},
    "asr": {
        "backend": "mock",
        "language": "ja",
        "duration_hint": None,
    },
    "alignment": {"backend": "mock"},
    "audio": {
        "preserve_original": True,
        "working_format": "wav",
        "preserve_channels": True,
        "sample_rate_strategy": "source",
        "sample_rate": None,
        "channels_strategy": "source",
        "channels": None,
        "bitrate_strategy": "source",
        "bitrate_kbps": None,
        "save_source_audio": False,
        "allow_wav_passthrough_without_ffmpeg": True,
        "ffmpeg_path": None,
        "ffprobe_path": None,
    },
    "segmentation": {
        "split_on_punctuation": True,
        "tolerance_ms": 50,
        "fix_minor_overlaps": False,
        "min_segment_chars": 1,
    },
    "correction": {"dictionary": "correction_dictionary.json", "enabled": True},
    "translation": {"enabled": False, "backend": "none"},
    "offline": {
        "enabled": True,
        "allow_runtime_download": False,
        "allow_cloud_fallback": False,
    },
    "storage": {"target_gb": 10, "hard_limit_gb": 15, "reserve_gb": 1},
    "logging": {"level": "INFO"},
}

CONFIG_FILES = (
    "backend",
    "audio",
    "asr",
    "alignment",
    "segmentation",
    "translation",
    "offline",
    "storage",
    "logging",
)

ALLOWED_ASR_BACKENDS = {"mock", "cohere-ja", "kotoba-whisper", "qwen3-asr"}
ALLOWED_ALIGNMENT_BACKENDS = {"mock", "wav2vec2-aligner-ja", "qwen3-forced-aligner"}


class ConfigError(ValueError):
    """Raised for malformed or unsupported configuration."""


def _strip_comment(line: str) -> str:
    quote: str | None = None
    for index, char in enumerate(line):
        if char in ("'", '"'):
            if quote is None:
                quote = char
            elif quote == char:
                quote = None
        elif char == "#" and quote is None:
            return line[:index]
    return line


def _parse_scalar(raw: str) -> Any:
    text = raw.strip()
    if not text:
        return None
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1]
    lowered = text.lower()
    if lowered in ("true", "yes", "on"):
        return True
    if lowered in ("false", "no", "off"):
        return False
    if lowered in ("null", "none", "~"):
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return text


def _tokenize(text: str) -> list[tuple[int, str]]:
    tokens: list[tuple[int, str]] = []
    for raw_line in text.splitlines():
        line = _strip_comment(raw_line).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        tokens.append((indent, line.strip()))
    return tokens


def parse_yaml(text: str) -> dict[str, Any]:
    """Parse the tiny YAML subset used by this project."""
    tokens = _tokenize(text)
    if not tokens:
        return {}

    def parse_block(index: int, indent: int) -> tuple[Any, int]:
        if index >= len(tokens):
            return None, index
        if tokens[index][1].startswith("- "):
            items: list[Any] = []
            while index < len(tokens) and tokens[index][0] == indent and tokens[index][1].startswith("- "):
                items.append(_parse_scalar(tokens[index][1][2:]))
                index += 1
            return items, index

        result: dict[str, Any] = {}
        while index < len(tokens) and tokens[index][0] == indent:
            line = tokens[index][1]
            if line.startswith("- "):
                break
            key, separator, value = line.partition(":")
            if not separator or not key.strip():
                raise ConfigError(f"Invalid YAML line: {line!r}")
            key = key.strip()
            index += 1
            if value.strip():
                result[key] = _parse_scalar(value)
            elif index < len(tokens) and tokens[index][0] > indent:
                child, index = parse_block(index, tokens[index][0])
                result[key] = child
            else:
                result[key] = None
        return result, index

    parsed, position = parse_block(0, tokens[0][0])
    if position != len(tokens):
        raise ConfigError(f"Could not parse YAML near line {tokens[position][1]!r}")
    if not isinstance(parsed, dict):
        raise ConfigError("Top-level YAML value must be a mapping")
    return parsed


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> None:
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value


def apply_overrides(config: dict[str, Any], overrides: dict[str, Any] | None) -> None:
    """Apply dotted-key overrides, e.g. {'asr.backend': 'mock'}."""
    for dotted_key, value in (overrides or {}).items():
        parts = dotted_key.split(".")
        cursor = config
        for part in parts[:-1]:
            if not isinstance(cursor.get(part), dict):
                cursor[part] = {}
            cursor = cursor[part]
        cursor[parts[-1]] = value


def validate_config(config: dict[str, Any]) -> None:
    errors: list[str] = []

    def check(path: str, expected: type) -> None:
        cursor: Any = config
        for part in path.split("."):
            if not isinstance(cursor, dict) or part not in cursor:
                errors.append(f"missing config key: {path}")
                return
            cursor = cursor[part]
        if expected is int and isinstance(cursor, bool):
            errors.append(f"{path} must be an integer")
        elif not isinstance(cursor, expected):
            errors.append(f"{path} must be {expected.__name__}")

    for path, expected in (
        ("backend.mode", str),
        ("asr.backend", str),
        ("asr.language", str),
        ("alignment.backend", str),
        ("audio.preserve_original", bool),
        ("audio.working_format", str),
        ("audio.preserve_channels", bool),
        ("audio.sample_rate_strategy", str),
        ("audio.channels_strategy", str),
        ("audio.bitrate_strategy", str),
        ("audio.save_source_audio", bool),
        ("audio.allow_wav_passthrough_without_ffmpeg", bool),
        ("segmentation.split_on_punctuation", bool),
        ("segmentation.tolerance_ms", int),
        ("segmentation.fix_minor_overlaps", bool),
        ("correction.enabled", bool),
        ("translation.enabled", bool),
        ("offline.enabled", bool),
        ("offline.allow_runtime_download", bool),
        ("offline.allow_cloud_fallback", bool),
        ("storage.target_gb", int),
        ("storage.hard_limit_gb", int),
        ("storage.reserve_gb", int),
        ("logging.level", str),
    ):
        check(path, expected)

    if errors:
        raise ConfigError("; ".join(errors))

    if config["backend"]["mode"] != "local":
        raise ConfigError("MVP supports backend.mode: local only; cloud is not implemented")
    if config["asr"]["backend"] not in ALLOWED_ASR_BACKENDS:
        raise ConfigError(f"Unsupported asr.backend: {config['asr']['backend']}")
    if config["alignment"]["backend"] not in ALLOWED_ALIGNMENT_BACKENDS:
        raise ConfigError(f"Unsupported alignment.backend: {config['alignment']['backend']}")
    if config["audio"]["working_format"] not in ("wav", "copy"):
        raise ConfigError("audio.working_format must be wav or copy")
    for key in ("sample_rate_strategy", "channels_strategy", "bitrate_strategy"):
        if config["audio"][key] != "source":
            raise ConfigError(f"MVP supports {key}: source only; fixed values are not implemented")
    if config["translation"]["enabled"]:
        raise ConfigError("translation.enabled=true is not implemented in the MVP")
    if not config["offline"]["enabled"]:
        raise ConfigError("MVP requires offline.enabled=true (no network mode is implemented)")
    if config["offline"]["allow_runtime_download"] or config["offline"]["allow_cloud_fallback"]:
        raise ConfigError("Runtime downloads and cloud fallback are disabled in this MVP")
    if config["storage"]["target_gb"] > config["storage"]["hard_limit_gb"]:
        raise ConfigError("storage.target_gb cannot exceed hard_limit_gb")
    if config["segmentation"]["tolerance_ms"] < 0:
        raise ConfigError("segmentation.tolerance_ms cannot be negative")


def load_config(
    root: str | Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    root_path = Path(root).resolve() if root is not None else PROJECT_ROOT
    config = copy.deepcopy(DEFAULT_CONFIG)
    for name in CONFIG_FILES:
        path = root_path / "config" / f"{name}.yaml"
        if not path.exists():
            continue
        parsed = parse_yaml(path.read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise ConfigError(f"{path.name}: top-level value must be a mapping")
        # A file may either contain section fields directly, or wrap them
        # in a single key matching the file/section name.
        if set(parsed) == {name} and isinstance(parsed[name], dict):
            parsed = parsed[name]
        target = config.setdefault(name, {})
        if not isinstance(target, dict):
            raise ConfigError(f"{path.name}: section {name!r} is not a mapping")
        _deep_merge(target, parsed)
    apply_overrides(config, overrides)
    validate_config(config)
    return config


def config_fingerprint(config: dict[str, Any]) -> str:
    payload = json.dumps(config, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

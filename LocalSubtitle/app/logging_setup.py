"""Simple file + console logging setup."""

from __future__ import annotations

import logging
from pathlib import Path

_CONFIGURED = False


def configure_logging(root: Path, level: str = "INFO") -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger("localsubtitle")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    if _CONFIGURED:
        return logger

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)

    log_dir = Path(root) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_dir / "app.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    _CONFIGURED = True
    return logger

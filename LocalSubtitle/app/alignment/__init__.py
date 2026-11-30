"""Forced-alignment backends. Mock timestamps are never labelled as alignment."""

from .base import AlignmentBackend, NotInstalledError

__all__ = ["AlignmentBackend", "NotInstalledError"]

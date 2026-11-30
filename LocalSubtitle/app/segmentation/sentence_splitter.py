"""Deterministic Japanese sentence splitter.

This module owns sentence boundaries; it does not trust ASR default splits.
"""

from __future__ import annotations

SENTENCE_ENDINGS = "。！？!?"


def split_sentences(text: str) -> list[str]:
    """Split on Japanese full-width and half-width sentence-ending marks."""
    if not isinstance(text, str) or not text.strip():
        return []
    normalized = text.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    sentences: list[str] = []
    buffer: list[str] = []
    for char in normalized:
        buffer.append(char)
        if char in SENTENCE_ENDINGS:
            sentence = "".join(buffer).strip()
            if sentence:
                sentences.append(sentence)
            buffer = []
    tail = "".join(buffer).strip()
    if tail:
        sentences.append(tail)
    return sentences

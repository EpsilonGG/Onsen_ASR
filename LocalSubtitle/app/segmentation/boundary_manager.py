"""Map sentence boundaries onto ASR segment time ranges.

Rules: keep original start/end for a single sentence; distribute time
proportionally when one ASR segment contains several sentences; never force
neighbouring subtitles to touch each other.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .sentence_splitter import split_sentences


@dataclass(frozen=True)
class BoundaryDecision:
    source_segment_id: int
    original_start: float
    original_end: float
    split: bool
    resulting_ids: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class BoundaryResult:
    segments: list[dict[str, Any]]
    decisions: list[BoundaryDecision]

    def to_dict(self) -> dict[str, Any]:
        return {
            "segments": self.segments,
            "decisions": [asdict(decision) for decision in self.decisions],
        }


def apply_sentence_boundaries(
    segments: list[dict[str, Any]],
    enabled: bool = True,
) -> BoundaryResult:
    output: list[dict[str, Any]] = []
    decisions: list[BoundaryDecision] = []
    next_id = 1

    for source_index, segment in enumerate(segments):
        text = str(segment.get("text") or "")
        start = float(segment["start"])
        end = float(segment["end"])
        source_id = int(segment.get("id", source_index + 1))
        sentences = split_sentences(text) if enabled else ([text] if text else [])
        if not sentences:
            sentences = [text]

        ids: list[int] = []
        if len(sentences) == 1:
            item = dict(segment)
            item.update(
                {
                    "id": next_id,
                    "start": start,
                    "end": end,
                    "text": sentences[0],
                    "source_segment_id": source_id,
                    "boundary_method": "original_asr_range",
                }
            )
            output.append(item)
            ids.append(next_id)
            next_id += 1
        else:
            weights = [max(len(value), 1) for value in sentences]
            total_weight = sum(weights)
            cursor = start
            for sentence_index, (sentence, weight) in enumerate(zip(sentences, weights)):
                if sentence_index == len(sentences) - 1:
                    sentence_end = end
                else:
                    sentence_end = min(end, cursor + (end - start) * weight / total_weight)
                item = dict(segment)
                item.update(
                    {
                        "id": next_id,
                        "start": round(cursor, 3),
                        "end": round(sentence_end, 3),
                        "text": sentence,
                        "source_segment_id": source_id,
                        "boundary_method": "proportional_sentence_split",
                    }
                )
                output.append(item)
                ids.append(next_id)
                next_id += 1
                cursor = sentence_end

        decisions.append(
            BoundaryDecision(
                source_segment_id=source_id,
                original_start=start,
                original_end=end,
                split=len(sentences) > 1,
                resulting_ids=ids,
            )
        )

    return BoundaryResult(segments=output, decisions=decisions)

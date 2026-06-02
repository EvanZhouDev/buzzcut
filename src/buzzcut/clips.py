from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

from buzzcut.matcher import Match, match_to_dict


@dataclass(slots=True)
class ClipBuildOptions:
    source_path: Path
    duration: float
    padding_before: float
    padding_after: float
    merge_gap: float
    max_clips: int | None
    order: str


def build_clips(matches: list[Match], options: ClipBuildOptions) -> list[dict]:
    spans = _merge_match_spans(matches, options)
    if options.max_clips is not None:
        spans = spans[: options.max_clips]

    clips = []
    for index, span in enumerate(spans, start=1):
        span_matches = span["matches"]
        primary = span_matches[0]
        clips.append(
            {
                "id": f"clip_{index:03d}",
                "sourcePath": str(options.source_path),
                "sourceStart": round(span["start"], 3),
                "sourceEnd": round(span["end"], 3),
                "query": primary.query,
                "matchedText": " / ".join(" ".join(word.text for word in match.words) for match in span_matches),
                "transcriptText": _transcript_text(span_matches),
                "matches": [match_to_dict(match) for match in span_matches],
                "clipIndex": index,
                "counterValue": None,
                "playbackRate": 1.0,
                "include": True,
                "overlays": [],
            }
        )

    if options.order == "random":
        random.Random(0).shuffle(clips)
        for index, clip in enumerate(clips, start=1):
            clip["clipIndex"] = index
            clip["id"] = f"clip_{index:03d}"

    return clips


def _merge_match_spans(matches: list[Match], options: ClipBuildOptions) -> list[dict]:
    spans = []
    for match in sorted(matches, key=lambda item: item.start):
        start = max(0.0, match.start - options.padding_before)
        end = min(options.duration, match.end + options.padding_after)
        if end <= start:
            continue
        spans.append({"start": start, "end": end, "matches": [match]})

    merged: list[dict] = []
    for span in spans:
        if not merged:
            merged.append(span)
            continue
        previous = merged[-1]
        if span["start"] <= previous["end"] + options.merge_gap or _spans_are_word_adjacent(previous, span):
            previous["end"] = max(previous["end"], span["end"])
            previous["matches"].extend(span["matches"])
        else:
            merged.append(span)
    return merged


def _spans_are_word_adjacent(left: dict, right: dict) -> bool:
    left_end = _max_word_end_index(left["matches"])
    right_start = _min_word_start_index(right["matches"])
    if left_end is None or right_start is None:
        return False
    return right_start <= left_end + 1


def _max_word_end_index(matches: list[Match]) -> int | None:
    indexes = [match.word_end_index for match in matches if match.word_end_index is not None]
    return max(indexes) if indexes else None


def _min_word_start_index(matches: list[Match]) -> int | None:
    indexes = [match.word_start_index for match in matches if match.word_start_index is not None]
    return min(indexes) if indexes else None


def _transcript_text(matches: list[Match]) -> str:
    words = []
    seen = set()
    for match in matches:
        for word in match.words:
            key = (word.start, word.end, word.text)
            if key in seen:
                continue
            seen.add(key)
            words.append(word.text)
    return " ".join(words)

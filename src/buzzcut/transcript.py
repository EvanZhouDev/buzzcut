from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

TOKEN_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)


@dataclass(slots=True)
class TranscriptWord:
    text: str
    normalized: str
    start: float
    end: float
    confidence: float | None = None
    segment_id: str | None = None


@dataclass(slots=True)
class TranscriptSegment:
    id: str
    text: str
    start: float
    end: float
    words: list[TranscriptWord]


@dataclass(slots=True)
class TranscriptionResult:
    engine: str
    model: str
    language: str | None
    duration: float
    segments: list[TranscriptSegment]


def normalize_token(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).lower().strip()
    normalized = normalized.replace("’", "'")
    matches = TOKEN_RE.findall(normalized)
    return "".join(matches)


def normalize_query(query: str) -> list[str]:
    return [normalize_token(part) for part in TOKEN_RE.findall(query) if normalize_token(part)]


def flatten_words(transcript: TranscriptionResult) -> list[TranscriptWord]:
    return [word for segment in transcript.segments for word in segment.words]


def load_transcript_json(path: Path) -> TranscriptionResult:
    with path.open("r", encoding="utf-8") as handle:
        return transcript_from_dict(json.load(handle), engine="json", model=str(path))


def write_transcript_json(path: Path, transcript: TranscriptionResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(transcript_to_dict(transcript), handle, indent=2)
        handle.write("\n")


def transcript_to_dict(transcript: TranscriptionResult) -> dict[str, Any]:
    return asdict(transcript)


def transcript_from_dict(
    data: dict[str, Any],
    *,
    engine: str,
    model: str,
    language: str | None = None,
) -> TranscriptionResult:
    if "transcript" in data and isinstance(data["transcript"], dict):
        data = data["transcript"]

    raw_segments = data.get("segments") or []
    segments = [_segment_from_dict(raw, index) for index, raw in enumerate(raw_segments)]
    duration = _coerce_float(data.get("duration"), default=_duration_from_segments(segments))
    return TranscriptionResult(
        engine=str(data.get("engine") or engine),
        model=str(data.get("model") or model),
        language=data.get("language") or language,
        duration=duration,
        segments=segments,
    )


def _segment_from_dict(raw: dict[str, Any], index: int) -> TranscriptSegment:
    segment_id = str(raw.get("id") or raw.get("seek") or f"segment_{index:04d}")
    text = str(raw.get("text") or "").strip()
    start = _coerce_float(raw.get("start"), default=0.0)
    end = _coerce_float(raw.get("end"), default=start)
    words = list(_words_from_segment(raw, segment_id, start, end, text))
    if words:
        start = min(start, words[0].start)
        end = max(end, words[-1].end)
    return TranscriptSegment(id=segment_id, text=text, start=start, end=end, words=words)


def _words_from_segment(
    raw: dict[str, Any],
    segment_id: str,
    start: float,
    end: float,
    text: str,
) -> Iterable[TranscriptWord]:
    raw_words = raw.get("words") or []
    if raw_words:
        for item in raw_words:
            word_text = str(item.get("text") or item.get("word") or "").strip()
            if not word_text:
                continue
            word_start = _coerce_float(item.get("start"), default=start)
            word_end = _coerce_float(item.get("end"), default=word_start)
            confidence = item.get("confidence", item.get("probability"))
            yield TranscriptWord(
                text=word_text,
                normalized=normalize_token(word_text),
                start=word_start,
                end=word_end,
                confidence=_optional_float(confidence),
                segment_id=segment_id,
            )
        return

    tokens = TOKEN_RE.findall(text)
    if not tokens:
        return
    duration = max(end - start, 0.001)
    step = duration / len(tokens)
    for index, token in enumerate(tokens):
        word_start = start + step * index
        word_end = start + step * (index + 1)
        yield TranscriptWord(
            text=token,
            normalized=normalize_token(token),
            start=word_start,
            end=word_end,
            segment_id=segment_id,
        )


def _duration_from_segments(segments: list[TranscriptSegment]) -> float:
    if not segments:
        return 0.0
    return max(segment.end for segment in segments)


def _coerce_float(value: Any, *, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


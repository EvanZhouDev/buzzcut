from __future__ import annotations

import sys
from pathlib import Path

from buzzcut.stt.base import SpeechToTextEngine
from buzzcut.transcript import TranscriptSegment, TranscriptWord, TranscriptionResult, normalize_token


class FasterWhisperEngine(SpeechToTextEngine):
    def __init__(self, model: str | None) -> None:
        self.model = model or "small"

    def transcribe(self, audio_path: Path | None, *, language: str | None) -> TranscriptionResult:
        if audio_path is None:
            raise ValueError("faster-whisper transcription requires an audio path.")
        try:
            from faster_whisper import WhisperModel
        except ModuleNotFoundError as exc:
            raise RuntimeError("faster-whisper is not installed. Run `python3 -m pip install '.[faster-whisper]'`.") from exc

        _status(f"loading faster-whisper model: {self.model}")
        model = WhisperModel(self.model, device="auto", compute_type="auto")
        raw_segments, info = model.transcribe(str(audio_path), language=language, word_timestamps=True)

        duration_hint = _duration_hint(info)
        _status("transcription started")
        segments: list[TranscriptSegment] = []
        for index, segment in enumerate(raw_segments):
            words = []
            for word in segment.words or []:
                text = word.word.strip()
                words.append(
                    TranscriptWord(
                        text=text,
                        normalized=normalize_token(text),
                        start=float(word.start),
                        end=float(word.end),
                        confidence=float(word.probability) if word.probability is not None else None,
                        segment_id=f"segment_{index:04d}",
                    )
                )
            segments.append(
                TranscriptSegment(
                    id=f"segment_{index:04d}",
                    text=segment.text.strip(),
                    start=float(segment.start),
                    end=float(segment.end),
                    words=words,
                )
            )
            _status(_segment_progress(index + 1, float(segment.end), duration_hint))

        detected_language = getattr(info, "language", None) or language
        duration = max((segment.end for segment in segments), default=0.0)
        word_count = sum(len(segment.words) for segment in segments)
        _status(f"transcription complete: {len(segments)} segments, {word_count} words")
        return TranscriptionResult(
            engine="faster-whisper",
            model=self.model,
            language=detected_language,
            duration=duration,
            segments=segments,
        )


def _status(message: str) -> None:
    print(f"transcription: {message}", file=sys.stderr, flush=True)


def _duration_hint(info: object) -> float | None:
    try:
        duration = float(getattr(info, "duration", 0.0))
    except (TypeError, ValueError):
        return None
    return duration if duration > 0 else None


def _segment_progress(segment_number: int, end: float, duration: float | None) -> str:
    if duration:
        percent = min(100.0, max(0.0, end / duration * 100))
        return f"segment {segment_number}: {_format_time(end)} / {_format_time(duration)} ({percent:.1f}%)"
    return f"segment {segment_number}: {_format_time(end)}"


def _format_time(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    minutes, secs = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:d}:{secs:02d}"

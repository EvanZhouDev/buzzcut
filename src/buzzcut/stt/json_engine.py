from __future__ import annotations

import sys
from pathlib import Path

from buzzcut.stt.base import SpeechToTextEngine
from buzzcut.transcript import TranscriptionResult, load_transcript_json


class JsonTranscriptEngine(SpeechToTextEngine):
    def __init__(self, transcript_path: Path) -> None:
        self.transcript_path = transcript_path

    def transcribe(self, audio_path: Path | None, *, language: str | None) -> TranscriptionResult:
        print(f"transcription: loading transcript JSON: {self.transcript_path}", file=sys.stderr, flush=True)
        transcript = load_transcript_json(self.transcript_path)
        if language and transcript.language is None:
            transcript.language = language
        word_count = sum(len(segment.words) for segment in transcript.segments)
        print(f"transcription: loaded {len(transcript.segments)} segments, {word_count} words", file=sys.stderr, flush=True)
        return transcript

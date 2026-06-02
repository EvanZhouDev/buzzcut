from __future__ import annotations

import sys
from pathlib import Path

from buzzcut.stt.base import SpeechToTextEngine
from buzzcut.transcript import TranscriptionResult, transcript_from_dict


class MlxWhisperEngine(SpeechToTextEngine):
    def __init__(self, model: str | None) -> None:
        self.model = model or "mlx-community/whisper-medium-mlx"

    def transcribe(self, audio_path: Path | None, *, language: str | None) -> TranscriptionResult:
        if audio_path is None:
            raise ValueError("mlx-whisper transcription requires an audio path.")
        try:
            import mlx_whisper
        except ModuleNotFoundError as exc:
            raise RuntimeError("mlx-whisper is not installed. Run `python3 -m pip install '.[mlx]'`.") from exc

        kwargs = {
            "path_or_hf_repo": self.model,
            "word_timestamps": True,
            "verbose": True,
        }
        if language:
            kwargs["language"] = language
        print(f"transcription: loading mlx-whisper model: {self.model}", file=sys.stderr, flush=True)
        print("transcription: mlx-whisper verbose output enabled", file=sys.stderr, flush=True)
        raw = mlx_whisper.transcribe(str(audio_path), **kwargs)
        transcript = transcript_from_dict(raw, engine="mlx-whisper", model=self.model, language=language)
        word_count = sum(len(segment.words) for segment in transcript.segments)
        print(f"transcription: complete: {len(transcript.segments)} segments, {word_count} words", file=sys.stderr, flush=True)
        return transcript

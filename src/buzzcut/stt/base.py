from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from buzzcut.transcript import TranscriptionResult


class SpeechToTextEngine(ABC):
    @abstractmethod
    def transcribe(self, audio_path: Path | None, *, language: str | None) -> TranscriptionResult:
        raise NotImplementedError


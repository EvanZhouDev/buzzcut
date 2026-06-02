from __future__ import annotations

import importlib.util
from pathlib import Path

from buzzcut.stt.base import SpeechToTextEngine
from buzzcut.stt.faster_whisper_engine import FasterWhisperEngine
from buzzcut.stt.json_engine import JsonTranscriptEngine
from buzzcut.stt.mlx_whisper_engine import MlxWhisperEngine


def select_stt_engine(
    backend: str,
    *,
    model: str | None,
    transcript_path: Path | None,
) -> SpeechToTextEngine:
    if transcript_path is not None or backend == "json":
        if transcript_path is None:
            raise ValueError("--transcript is required when --backend json is used.")
        return JsonTranscriptEngine(transcript_path)

    if backend == "mlx-whisper":
        return MlxWhisperEngine(model)
    if backend == "faster-whisper":
        return FasterWhisperEngine(model)
    if backend != "auto":
        raise ValueError(f"Unknown STT backend: {backend}")

    if importlib.util.find_spec("mlx_whisper") is not None:
        return MlxWhisperEngine(model)
    if importlib.util.find_spec("faster_whisper") is not None:
        return FasterWhisperEngine(model)
    raise RuntimeError(
        "No local STT backend is installed. Install one with "
        "`python3 -m pip install '.[mlx]'` or `python3 -m pip install '.[faster-whisper]'`, "
        "or pass --transcript transcript.json."
    )


__all__ = ["SpeechToTextEngine", "select_stt_engine"]


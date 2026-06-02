from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from buzzcut.transcript import TranscriptionResult


def build_manifest(
    *,
    input_path: Path,
    output_path: Path,
    duration: float,
    media: dict[str, Any] | None = None,
    transcript: TranscriptionResult,
    options: dict[str, Any],
    clips: list[dict],
) -> dict[str, Any]:
    return {
        "version": 1,
        "input": str(input_path),
        "output": str(output_path),
        "duration": duration,
        "media": media or {},
        "engine": {
            "name": transcript.engine,
            "model": transcript.model,
            "language": transcript.language,
        },
        "options": options,
        "clips": clips,
    }


def read_manifest(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")

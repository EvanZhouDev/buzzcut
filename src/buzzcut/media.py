from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class MediaInfo:
    duration: float
    has_audio: bool
    has_video: bool
    width: int | None
    height: int | None
    frame_rate: float | None


def require_media_tools() -> None:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if missing:
        raise RuntimeError(f"Missing required media tool(s): {', '.join(missing)}")


def probe_media(path: Path) -> MediaInfo:
    if not path.exists():
        raise FileNotFoundError(path)

    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-of",
        "json",
        str(path),
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio_stream = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    duration = _duration_from_probe(data, video_stream, audio_stream)
    return MediaInfo(
        duration=duration,
        has_audio=audio_stream is not None,
        has_video=video_stream is not None,
        width=int(video_stream["width"]) if video_stream and video_stream.get("width") else None,
        height=int(video_stream["height"]) if video_stream and video_stream.get("height") else None,
        frame_rate=_frame_rate(video_stream),
    )


def extract_audio(input_path: Path, audio_path: Path) -> Path:
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(audio_path),
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return audio_path


def _duration_from_probe(data: dict, video_stream: dict | None, audio_stream: dict | None) -> float:
    for source in (data.get("format"), video_stream, audio_stream):
        if not source:
            continue
        try:
            return float(source["duration"])
        except (KeyError, TypeError, ValueError):
            continue
    raise RuntimeError("Could not determine media duration.")


def _frame_rate(video_stream: dict | None) -> float | None:
    if not video_stream:
        return None
    for key in ("avg_frame_rate", "r_frame_rate"):
        value = video_stream.get(key)
        if not value or value == "0/0":
            continue
        try:
            numerator, denominator = value.split("/", 1)
            rate = float(numerator) / float(denominator)
        except (ValueError, ZeroDivisionError):
            continue
        if rate > 0:
            return rate
    return None

from __future__ import annotations

import os
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

STAGED_RENDER_THRESHOLD = 25
SEGMENT_SEEK_PREROLL = 2.0
SEGMENT_READ_PAD = 0.25
COUNTER_FONT_CANDIDATES = [
    Path("/Users/evan/Library/Fonts/InterDisplay-SemiBold.otf"),
    Path("/Users/evan/Library/Fonts/InterDisplay-SemiBold.ttf"),
    Path("/Users/evan/Library/Fonts/Inter-SemiBold.otf"),
    Path("/Users/evan/Library/Fonts/Inter-SemiBold.ttf"),
    Path("/Library/Fonts/SF-Pro-Display-Semibold.otf"),
]


def render_manifest_video(manifest: dict, output_path: Path | None = None) -> Path:
    clips = [clip for clip in manifest.get("clips", []) if clip.get("include", True)]
    if not clips:
        raise RuntimeError("Manifest has no included clips to render.")

    input_path = Path(manifest["input"])
    output = output_path or Path(manifest["output"])
    output.parent.mkdir(parents=True, exist_ok=True)

    if len(clips) > STAGED_RENDER_THRESHOLD:
        return _render_staged_manifest(manifest, clips, input_path, output)

    filter_complex = _build_filter_complex(clips, frame_rate=_manifest_frame_rate(manifest))
    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-filter_complex",
        filter_complex,
        "-map",
        "[outv]",
        "-map",
        "[outa]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(output),
    ]
    subprocess.run(command, check=True)
    return output


def _render_staged_manifest(manifest: dict, clips: list[dict], input_path: Path, output: Path) -> Path:
    frame_rate = _manifest_frame_rate(manifest)
    stage_dir = output.parent / f"{output.stem}.segments"
    stage_dir.mkdir(parents=True, exist_ok=True)

    segment_paths = [stage_dir / f"{index:05d}-{_safe_name(clip['query'])}.mkv" for index, clip in enumerate(clips, start=1)]
    jobs = min(int(os.environ.get("BUZZCUT_RENDER_JOBS", "4")), len(clips))
    print(f"render strategy: staged ({len(clips)} clips, {jobs} workers)", flush=True)

    completed = 0
    with ThreadPoolExecutor(max_workers=max(jobs, 1)) as executor:
        futures = [
            executor.submit(_render_segment, input_path, clip, segment_path, frame_rate)
            for clip, segment_path in zip(clips, segment_paths, strict=True)
        ]
        for future in as_completed(futures):
            future.result()
            completed += 1
            if completed == 1 or completed == len(clips) or completed % 25 == 0:
                print(f"rendered segments: {completed}/{len(clips)}", flush=True)

    concat_list = stage_dir / "concat.txt"
    _write_concat_list(concat_list, segment_paths)
    command = [
        "ffmpeg",
        "-y",
        "-fflags",
        "+genpts",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(output),
    ]
    subprocess.run(command, check=True)
    return output


def _render_segment(input_path: Path, clip: dict, output: Path, frame_rate: float | None) -> Path:
    start = float(clip["sourceStart"])
    duration = float(clip["sourceEnd"]) - start
    rate = float(clip.get("playbackRate") or 1.0)
    if duration <= 0:
        raise ValueError(f"Clip has invalid duration: {clip['id']}")

    seek_start, trim_start, read_duration = _segment_seek_window(start, duration)
    trim_end = trim_start + duration
    target_duration = duration / rate

    video_filter = f"trim=start={trim_start:.6f}:end={trim_end:.6f},setpts=(PTS-STARTPTS)/{rate:.6f}"
    for overlay in clip.get("overlays", []):
        if overlay.get("text"):
            video_filter += "," + _drawtext_filter(overlay)
    if frame_rate:
        video_filter += f",fps=fps={frame_rate:.6f}"

    audio_filter = f"atrim=start={trim_start:.6f}:end={trim_end:.6f},asetpts=PTS-STARTPTS"
    for tempo in _atempo_chain(rate):
        audio_filter += f",atempo={tempo:.6f}"
    audio_filter += (
        f",atrim=duration={target_duration:.6f},asetpts=PTS-STARTPTS,"
        "aformat=sample_fmts=s16:sample_rates=44100:channel_layouts=stereo"
    )

    command = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{seek_start:.3f}",
        "-t",
        f"{read_duration:.3f}",
        "-i",
        str(input_path),
        "-vf",
        video_filter,
        "-af",
        audio_filter,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "flac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-f",
        "matroska",
        str(output),
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return output


def _segment_seek_window(start: float, duration: float, *, preroll: float = SEGMENT_SEEK_PREROLL) -> tuple[float, float, float]:
    seek_start = max(0.0, start - preroll)
    trim_start = start - seek_start
    read_duration = trim_start + duration + SEGMENT_READ_PAD
    return seek_start, trim_start, read_duration


def _write_concat_list(path: Path, segment_paths: list[Path]) -> None:
    lines = [f"file '{_escape_concat_path(segment)}'" for segment in segment_paths]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_individual_clips(manifest: dict, project_dir: Path) -> list[Path]:
    input_path = Path(manifest["input"])
    clips_dir = project_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    outputs = []

    for clip in manifest.get("clips", []):
        if not clip.get("include", True):
            continue
        output = clips_dir / f"{clip['id']}-{_safe_name(clip['query'])}.mp4"
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-ss",
            f"{float(clip['sourceStart']):.3f}",
            "-t",
            f"{float(clip['sourceEnd']) - float(clip['sourceStart']):.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-c:a",
            "aac",
            str(output),
        ]
        subprocess.run(command, check=True, capture_output=True, text=True)
        outputs.append(output)

    return outputs


def write_captions_vtt(manifest: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cursor = 0.0
    lines = ["WEBVTT", ""]
    for clip in manifest.get("clips", []):
        if not clip.get("include", True):
            continue
        duration = (float(clip["sourceEnd"]) - float(clip["sourceStart"])) / float(clip.get("playbackRate") or 1.0)
        text = _clip_caption_text(clip)
        if text:
            lines.append(f"{_vtt_time(cursor)} --> {_vtt_time(cursor + duration)}")
            lines.append(text)
            lines.append("")
        cursor += duration
    path.write_text("\n".join(lines), encoding="utf-8")


def _build_filter_complex(clips: list[dict], *, frame_rate: float | None) -> str:
    filters = []
    labels = []
    for index, clip in enumerate(clips):
        start = float(clip["sourceStart"])
        end = float(clip["sourceEnd"])
        rate = float(clip.get("playbackRate") or 1.0)
        video_chain = f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=(PTS-STARTPTS)/{rate:.6f}"
        for overlay in clip.get("overlays", []):
            if overlay.get("text"):
                video_chain += "," + _drawtext_filter(overlay)
        if frame_rate:
            video_chain += f",fps=fps={frame_rate:.6f}"
        video_chain += f"[v{index}]"

        audio_chain = f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS"
        for tempo in _atempo_chain(rate):
            audio_chain += f",atempo={tempo:.6f}"
        audio_chain += f"[a{index}]"

        filters.extend([video_chain, audio_chain])
        labels.append(f"[v{index}][a{index}]")

    filters.append(f"{''.join(labels)}concat=n={len(clips)}:v=1:a=1[outv][outa]")
    return ";".join(filters)


def _drawtext_filter(overlay: dict) -> str:
    position = overlay.get("position") or "top-right"
    x, y = _drawtext_position(position)
    text = _escape_drawtext(str(overlay["text"]))
    options = ["drawtext="]
    fontfile = _counter_fontfile()
    if fontfile:
        options.append(f"fontfile='{_escape_drawtext(str(fontfile))}':")
    options.extend(
        [
            f"text='{text}':",
            "fontcolor=white:",
            "fontsize=120:",
            "shadowcolor=black@0.55:",
            "shadowx=0:",
            "shadowy=4:",
            f"x={x}:",
            f"y={y}",
        ]
    )
    return "".join(options)


def _drawtext_position(position: str) -> tuple[str, str]:
    positions = {
        "top-left": ("56", "44"),
        "top-right": ("w-tw-56", "44"),
        "bottom-left": ("56", "h-th-56"),
        "bottom-right": ("w-tw-56", "h-th-56"),
        "center": ("(w-tw)/2", "(h-th)/2"),
        "bottom": ("(w-tw)/2", "h-th-60"),
        "top": ("(w-tw)/2", "44"),
    }
    return positions.get(position, positions["top-right"])


def _counter_fontfile() -> Path | None:
    for path in COUNTER_FONT_CANDIDATES:
        if path.exists():
            return path
    return None


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace(":", "\\:")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def _atempo_chain(rate: float) -> list[float]:
    if rate <= 0 or not math.isfinite(rate):
        raise ValueError(f"Invalid playback rate: {rate}")
    chain = []
    remaining = rate
    while remaining > 2.0:
        chain.append(2.0)
        remaining /= 2.0
    while remaining < 0.5:
        chain.append(0.5)
        remaining /= 0.5
    chain.append(remaining)
    return chain


def _clip_caption_text(clip: dict) -> str:
    overlays = clip.get("overlays", [])
    if overlays:
        return str(overlays[0].get("text") or "")
    return str(clip.get("matchedText") or "")


def _vtt_time(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, remainder = divmod(millis, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def _safe_name(value: str) -> str:
    safe = "".join(char.lower() if char.isalnum() else "-" for char in value).strip("-")
    return safe or "clip"


def _escape_concat_path(path: Path) -> str:
    return str(path).replace("'", "'\\''")


def _manifest_frame_rate(manifest: dict) -> float | None:
    try:
        rate = float((manifest.get("media") or {}).get("frameRate"))
    except (TypeError, ValueError):
        return None
    return rate if rate > 0 else None

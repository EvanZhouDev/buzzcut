from __future__ import annotations

import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from buzzcut.clips import ClipBuildOptions, build_clips
from buzzcut.compositor import apply_compositor_mode
from buzzcut.manifest import build_manifest, read_manifest, write_manifest
from buzzcut.matcher import find_matches
from buzzcut.media import extract_audio, probe_media, require_media_tools
from buzzcut.render import export_individual_clips, render_manifest_video, write_captions_vtt
from buzzcut.stt import select_stt_engine
from buzzcut.transcript import write_transcript_json


@dataclass(slots=True)
class BuzzcutOptions:
    input_path: Path
    words: list[str] | None
    output_path: Path | None
    output_dir: Path
    project_dir: Path | None
    transcript_path: Path | None
    backend: str
    model: str | None
    language: str | None
    padding_before: float
    padding_after: float
    merge_gap: float
    max_clips: int | None
    order: str
    title: str | None
    counter: str | None
    caption: str | None
    mode: str
    speed_step: float
    max_speed: float
    export_clips: bool
    dry_run: bool
    keep_temp: bool


@dataclass(slots=True)
class RenderOptions:
    manifest_path: Path
    output_path: Path | None
    export_clips: bool


@dataclass(slots=True)
class PipelineResult:
    manifest_path: Path
    output_path: Path | None
    project_dir: Path
    clip_count: int
    summary_lines: list[str]


def run_buzzcut(options: BuzzcutOptions) -> PipelineResult:
    if not options.input_path:
        raise ValueError("Input video is required.")
    if not options.words:
        raise ValueError("--words is required.")
    if options.padding_before < 0 or options.padding_after < 0 or options.merge_gap < 0:
        raise ValueError("Padding and merge-gap values must be non-negative.")

    require_media_tools()
    _status(f"probing media: {options.input_path}")
    media = probe_media(options.input_path)
    if not media.has_video:
        raise RuntimeError("Input does not contain a video stream.")
    if not media.has_audio and not options.transcript_path:
        raise RuntimeError("Input does not contain an audio stream and no transcript was provided.")

    output_path = options.output_path or _default_output_path(options.input_path, options.output_dir)
    project_dir = options.project_dir or _default_project_dir(options.input_path, options.output_dir)
    project_dir.mkdir(parents=True, exist_ok=True)

    temp_dir = project_dir / "temp" if options.keep_temp else Path(tempfile.mkdtemp(prefix="buzzcut-"))
    temp_dir.mkdir(parents=True, exist_ok=True)
    try:
        audio_path = None
        if not options.transcript_path:
            _status("extracting audio for transcription")
            audio_path = extract_audio(options.input_path, temp_dir / "audio.wav")
        engine = select_stt_engine(options.backend, model=options.model, transcript_path=options.transcript_path)
        transcript = engine.transcribe(audio_path, language=options.language)
        _status(f"transcript ready: {sum(len(segment.words) for segment in transcript.segments)} words")
        if transcript.duration <= 0:
            transcript.duration = media.duration

        _status(f"matching words: {', '.join(options.words)}")
        matches = find_matches(transcript, options.words)
        clips = build_clips(
            matches,
            ClipBuildOptions(
                source_path=options.input_path,
                duration=media.duration,
                padding_before=options.padding_before,
                padding_after=options.padding_after,
                merge_gap=options.merge_gap,
                max_clips=options.max_clips,
                order=options.order,
            ),
        )
        clips = apply_compositor_mode(
            clips,
            mode=options.mode,
            counter_label=options.counter,
            caption_template=options.caption,
            speed_step=options.speed_step,
            max_speed=options.max_speed,
        )

        manifest = build_manifest(
            input_path=options.input_path,
            output_path=output_path,
            duration=media.duration,
            media={
                "width": media.width,
                "height": media.height,
                "frameRate": media.frame_rate,
            },
            transcript=transcript,
            options={
                "words": options.words,
                "paddingBefore": options.padding_before,
                "paddingAfter": options.padding_after,
                "mergeGap": options.merge_gap,
                "maxClips": options.max_clips,
                "order": options.order,
                "title": options.title,
                "counter": options.counter,
                "caption": options.caption,
                "mode": options.mode,
                "speedStep": options.speed_step,
                "maxSpeed": options.max_speed,
            },
            clips=clips,
        )

        manifest_path = project_dir / "manifest.json"
        write_manifest(manifest_path, manifest)
        write_transcript_json(project_dir / "transcript.json", transcript)
        write_captions_vtt(manifest, project_dir / "captions.vtt")

        exported = []
        if options.export_clips or options.mode == "isolated-clips":
            _status("exporting individual clips")
            exported = export_individual_clips(manifest, project_dir) if not options.dry_run else []

        rendered_output = None
        if not options.dry_run and options.mode != "isolated-clips" and clips:
            _status(f"rendering {len(clips)} clips")
            rendered_output = render_manifest_video(manifest, output_path)

        return PipelineResult(
            manifest_path=manifest_path,
            output_path=rendered_output,
            project_dir=project_dir,
            clip_count=len(clips),
            summary_lines=_summary_lines(manifest_path, rendered_output, project_dir, len(clips), len(exported), options.dry_run),
        )
    finally:
        if not options.keep_temp and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)


def render_existing_manifest(options: RenderOptions) -> PipelineResult:
    require_media_tools()
    manifest = read_manifest(options.manifest_path)
    project_dir = options.manifest_path.parent
    exported = []
    if options.export_clips:
        exported = export_individual_clips(manifest, project_dir)
    output = render_manifest_video(manifest, options.output_path)
    write_captions_vtt(manifest, project_dir / "captions.vtt")
    return PipelineResult(
        manifest_path=options.manifest_path,
        output_path=output,
        project_dir=project_dir,
        clip_count=len([clip for clip in manifest.get("clips", []) if clip.get("include", True)]),
        summary_lines=_summary_lines(options.manifest_path, output, project_dir, len(manifest.get("clips", [])), len(exported), False),
    )


def _summary_lines(
    manifest_path: Path,
    output_path: Path | None,
    project_dir: Path,
    clip_count: int,
    exported_count: int,
    dry_run: bool,
) -> list[str]:
    lines = [
        f"clips: {clip_count}",
        f"manifest: {manifest_path}",
        f"project: {project_dir}",
    ]
    if exported_count:
        lines.append(f"exported clips: {exported_count}")
    if output_path:
        lines.append(f"output: {output_path}")
    elif dry_run:
        lines.append("output: skipped (--dry-run)")
    else:
        lines.append("output: skipped (no clips)")
    return lines


def _default_output_path(input_path: Path, output_dir: Path) -> Path:
    return output_dir / f"{input_path.stem}.buzzcut.mp4"


def _default_project_dir(input_path: Path, output_dir: Path) -> Path:
    return output_dir / f"{input_path.stem}.buzzcut"


def _status(message: str) -> None:
    print(f"buzzcut: {message}", file=sys.stderr, flush=True)

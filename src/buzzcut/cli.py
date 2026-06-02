from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from buzzcut.pipeline import BuzzcutOptions, RenderOptions, render_existing_manifest, run_buzzcut


def main(argv: Sequence[str] | None = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    is_render = bool(raw_args and raw_args[0] == "render")
    parser = build_render_parser() if is_render else build_parser()
    args = parser.parse_args(raw_args[1:] if is_render else raw_args)

    try:
        if is_render:
            result = render_existing_manifest(
                RenderOptions(
                    manifest_path=Path(args.manifest),
                    output_path=Path(args.output) if args.output else None,
                    export_clips=args.export_clips,
                )
            )
        else:
            result = run_buzzcut(
                BuzzcutOptions(
                    input_path=Path(args.input),
                    words=args.words,
                    output_path=Path(args.output) if args.output else None,
                    output_dir=Path(args.output_dir),
                    project_dir=Path(args.project_dir) if args.project_dir else None,
                    transcript_path=Path(args.transcript) if args.transcript else None,
                    backend=args.backend,
                    model=args.model,
                    language=args.language,
                    padding_before=args.padding_before,
                    padding_after=args.padding_after,
                    merge_gap=args.merge_gap,
                    max_clips=args.max_clips,
                    order=args.order,
                    title=args.title,
                    counter=args.counter,
                    caption=args.caption,
                    mode=args.mode,
                    speed_step=args.speed_step,
                    max_speed=args.max_speed,
                    export_clips=args.export_clips,
                    dry_run=args.dry_run,
                    keep_temp=args.keep_temp,
                )
            )
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        parser.exit(1, f"buzzcut: error: {exc}\n")

    for line in result.summary_lines:
        print(line)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="buzzcut",
        description="Create local transcript-driven supercuts from video files.",
    )
    parser.add_argument("input", help="Input video path.")
    parser.add_argument("--words", nargs="+", help="Words or quoted phrases to include.")
    parser.add_argument("--output", help="Output video path.")
    parser.add_argument("--output-dir", default="outputs", help="Default directory for generated videos and projects.")
    parser.add_argument("--project-dir", help="Directory for manifest, transcript, clips, and thumbnails.")
    parser.add_argument("--transcript", help="Use an existing Buzzcut/Whisper-style transcript JSON.")
    parser.add_argument(
        "--backend",
        choices=["auto", "mlx-whisper", "faster-whisper", "json"],
        default="auto",
        help="Speech-to-text backend.",
    )
    parser.add_argument("--model", default=None, help="Model name or local model path.")
    parser.add_argument("--language", help="Optional language hint.")
    parser.add_argument("--padding-before", type=float, default=0.0)
    parser.add_argument("--padding-after", type=float, default=0.0)
    parser.add_argument("--merge-gap", type=float, default=0.15)
    parser.add_argument("--max-clips", type=int)
    parser.add_argument("--order", choices=["chronological", "random"], default="chronological")
    parser.add_argument("--title")
    parser.add_argument("--counter", help='Counter label, for example "AI Counter".')
    parser.add_argument("--caption", help='Caption template, for example "{count}".')
    parser.add_argument(
        "--mode",
        choices=["normal", "faster", "scoreboard", "isolated-clips"],
        default="normal",
    )
    parser.add_argument("--speed-step", type=float, default=1.04)
    parser.add_argument("--max-speed", type=float, default=3.0)
    parser.add_argument("--export-clips", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keep-temp", action="store_true")

    return parser


def build_render_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="buzzcut render",
        description="Re-render an existing Buzzcut manifest.",
    )
    parser.add_argument("manifest", help="Path to manifest.json.")
    parser.add_argument("--output", help="Override output video path.")
    parser.add_argument("--export-clips", action="store_true", help="Export individual clips.")
    return parser

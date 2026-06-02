# Buzzcut

> See what Buzzcut can make: [Microsoft Build 2026 but every time they say AI it gets faster](https://www.youtube.com/watch?v=-k0HapUzDJc)

Buzzcut is a local-first CLI for making transcript-driven video supercuts. It transcribes a source video with a local Whisper-family model, finds spoken keywords or phrases, writes an editable project manifest, and renders a finished video with counters, captions, speed ramps, and other compositing modes.

Example:

```sh
buzzcut keynote.mp4 --words ai agent agents agentic --caption '{count}' --mode faster
```

By default, generated videos and project files are written under `outputs/`, which is gitignored:

```text
outputs/
  keynote.buzzcut.mp4
  keynote.buzzcut/
    manifest.json
    transcript.json
    captions.vtt
```

## Install From A Clone

Buzzcut requires Python 3.11+ and `ffmpeg`/`ffprobe` on your `PATH`.

Clone the repo, then install it in editable mode with the backend you want.

For Apple Silicon with MLX Whisper:

```sh
python3 -m pip install -e '.[mlx,dev]'
```

For faster-whisper:

```sh
python3 -m pip install -e '.[faster-whisper,dev]'
```

You can also run directly without installing while working in the repo:

```sh
PYTHONPATH=src python3 -m buzzcut input.mp4 --words ai agent
```

## Usage

```sh
buzzcut input.mp4 --words ai agent copilot
buzzcut input.mp4 --words ai --caption '{count}'
buzzcut input.mp4 --words ai --counter 'AI Counter'
buzzcut input.mp4 --words ai --mode faster --speed-step 1.01 --max-speed 2.0
buzzcut input.mp4 --words ai --dry-run
buzzcut render outputs/input.buzzcut/manifest.json
```

Useful flags:

- `--words`: words or quoted phrases to include.
- `--output-dir`: default directory for generated videos and projects. Defaults to `outputs`.
- `--output`: explicit output video path.
- `--project-dir`: explicit editable project directory.
- `--transcript`: reuse a Buzzcut or Whisper-style transcript JSON.
- `--backend`: `auto`, `mlx-whisper`, `faster-whisper`, or `json`.
- `--model`: local model name or path.
- `--padding-before` / `--padding-after`: seconds around each matched word. Defaults to `0.0`.
- `--merge-gap`: merge close spans.
- `--caption`: overlay template such as `{count}` or `{word} #{count}`.
- `--mode faster`: speed up each successive clip.
- `--export-clips`: export individual clips into the project directory.

During transcription, Buzzcut prints progress to stderr. `faster-whisper` reports segment-by-segment timestamps; `mlx-whisper` runs with verbose output enabled.

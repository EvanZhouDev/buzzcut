from pathlib import Path

from buzzcut.manifest import build_manifest
from buzzcut.transcript import TranscriptionResult


def test_manifest_keeps_clip_objects_as_product_boundary():
    manifest = build_manifest(
        input_path=Path("build.mp4"),
        output_path=Path("build.buzzcut.mp4"),
        duration=10.0,
        media={"frameRate": 30.0},
        transcript=TranscriptionResult(engine="test", model="test", language="en", duration=10.0, segments=[]),
        options={"words": ["ai"], "mode": "faster"},
        clips=[{"id": "clip_001", "sourceStart": 1.0, "sourceEnd": 2.0}],
    )

    assert manifest["version"] == 1
    assert manifest["clips"][0]["id"] == "clip_001"
    assert manifest["options"]["mode"] == "faster"

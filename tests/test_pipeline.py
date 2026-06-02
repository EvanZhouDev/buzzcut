from pathlib import Path

from buzzcut.pipeline import _default_output_path, _default_project_dir


def test_default_outputs_go_under_output_dir():
    input_path = Path("/tmp/keynote.mp4")
    output_dir = Path("outputs")

    assert _default_output_path(input_path, output_dir) == Path("outputs/keynote.buzzcut.mp4")
    assert _default_project_dir(input_path, output_dir) == Path("outputs/keynote.buzzcut")

from pathlib import Path

import buzzcut.render as render
from buzzcut.render import _drawtext_filter, _segment_seek_window


def test_segment_seek_window_uses_preroll_for_precise_local_trim():
    seek_start, trim_start, read_duration = _segment_seek_window(10.0, 0.5, preroll=2.0)

    assert seek_start == 8.0
    assert trim_start == 2.0
    assert read_duration == 2.75


def test_segment_seek_window_clamps_preroll_at_start_of_video():
    seek_start, trim_start, read_duration = _segment_seek_window(0.2, 0.5, preroll=2.0)

    assert seek_start == 0.0
    assert trim_start == 0.2
    assert read_duration == 0.95


def test_counter_drawtext_uses_large_unboxed_display_font(monkeypatch):
    monkeypatch.setattr(render, "_counter_fontfile", lambda: Path("/tmp/InterDisplay-SemiBold.otf"))

    filter_text = _drawtext_filter({"text": "272", "position": "top-right"})

    assert "fontfile='/tmp/InterDisplay-SemiBold.otf'" in filter_text
    assert "fontsize=120" in filter_text
    assert "box=1" not in filter_text
    assert "shadowcolor=black@0.55" in filter_text

from buzzcut.compositor import apply_compositor_mode


def test_faster_mode_adds_rates_and_numeric_caption():
    clips = [
        {"id": "clip_001", "query": "ai", "matchedText": "AI", "include": True, "overlays": []},
        {"id": "clip_002", "query": "ai", "matchedText": "AI", "include": True, "overlays": []},
        {"id": "clip_003", "query": "ai", "matchedText": "AI", "include": True, "overlays": []},
    ]

    rendered = apply_compositor_mode(
        clips,
        mode="faster",
        counter_label=None,
        caption_template="{count}",
        speed_step=1.5,
        max_speed=2.0,
    )

    assert [clip["playbackRate"] for clip in rendered] == [1.0, 1.5, 2.0]
    assert [clip["overlays"][0]["text"] for clip in rendered] == ["1", "2", "3"]


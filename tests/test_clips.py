from pathlib import Path

from buzzcut.clips import ClipBuildOptions, build_clips
from buzzcut.compositor import apply_compositor_mode
from buzzcut.matcher import Match
from buzzcut.matcher import find_matches
from buzzcut.transcript import TranscriptSegment, TranscriptWord, TranscriptionResult, normalize_token


def make_match(query: str, start: float, end: float, index: int | None = None) -> Match:
    return Match(
        query=query,
        words=[TranscriptWord(text=query, normalized=normalize_token(query), start=start, end=end)],
        start=start,
        end=end,
        word_start_index=index,
        word_end_index=index,
    )


def test_build_clips_pads_and_merges_nearby_matches():
    clips = build_clips(
        [make_match("ai", 1.0, 1.1), make_match("ai", 1.35, 1.5), make_match("ai", 4.0, 4.1)],
        ClipBuildOptions(
            source_path=Path("input.mp4"),
            duration=10.0,
            padding_before=0.2,
            padding_after=0.2,
            merge_gap=0.1,
            max_clips=None,
            order="chronological",
        ),
    )

    assert len(clips) == 2
    assert clips[0]["sourceStart"] == 0.8
    assert clips[0]["sourceEnd"] == 1.7
    assert len(clips[0]["matches"]) == 2


def test_adjacent_target_words_become_one_countable_clip_even_without_padding_overlap():
    clips = build_clips(
        [make_match("ai", 1.0, 1.1, 0), make_match("agent", 1.4, 1.6, 1), make_match("ai", 4.0, 4.1, 3)],
        ClipBuildOptions(
            source_path=Path("input.mp4"),
            duration=10.0,
            padding_before=0.0,
            padding_after=0.0,
            merge_gap=0.0,
            max_clips=None,
            order="chronological",
        ),
    )

    assert len(clips) == 2
    assert clips[0]["matchedText"] == "ai / agent"
    assert [match["query"] for match in clips[0]["matches"]] == ["ai", "agent"]


def test_ai_agent_counts_once_then_later_ai_counts_next():
    words = [
        TranscriptWord(text="AI", normalized="ai", start=1.0, end=1.1),
        TranscriptWord(text="agent", normalized="agent", start=1.3, end=1.5),
        TranscriptWord(text="shipping", normalized="shipping", start=2.0, end=2.4),
        TranscriptWord(text="AI", normalized="ai", start=4.0, end=4.1),
    ]
    transcript = TranscriptionResult(
        engine="test",
        model="test",
        language="en",
        duration=5.0,
        segments=[TranscriptSegment(id="s0", text="", start=0.0, end=5.0, words=words)],
    )
    matches = find_matches(transcript, ["ai", "agent"])
    clips = build_clips(
        matches,
        ClipBuildOptions(
            source_path=Path("input.mp4"),
            duration=5.0,
            padding_before=0.0,
            padding_after=0.0,
            merge_gap=0.0,
            max_clips=None,
            order="chronological",
        ),
    )

    rendered = apply_compositor_mode(
        clips,
        mode="normal",
        counter_label=None,
        caption_template="{count}",
        speed_step=1.04,
        max_speed=3.0,
    )

    assert len(rendered) == 2
    assert rendered[0]["matchedText"] == "AI / agent"
    assert [clip["overlays"][0]["text"] for clip in rendered] == ["1", "2"]

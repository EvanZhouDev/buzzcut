from buzzcut.matcher import find_matches
from buzzcut.transcript import TranscriptSegment, TranscriptWord, TranscriptionResult, normalize_token


def make_transcript(words: list[tuple[str, float, float]]) -> TranscriptionResult:
    transcript_words = [
        TranscriptWord(text=text, normalized=normalize_token(text), start=start, end=end)
        for text, start, end in words
    ]
    return TranscriptionResult(
        engine="test",
        model="test",
        language="en",
        duration=words[-1][2],
        segments=[TranscriptSegment(id="s0", text="", start=0, end=words[-1][2], words=transcript_words)],
    )


def test_exact_word_matching_does_not_match_prefixes():
    transcript = make_transcript([("AI", 0.1, 0.2), ("agentic", 0.3, 0.7), ("agent", 0.8, 1.0)])

    matches = find_matches(transcript, ["ai", "agent"])

    assert [match.query for match in matches] == ["ai", "agent"]
    assert [match.start for match in matches] == [0.1, 0.8]


def test_phrase_matching():
    transcript = make_transcript([("AI", 0.1, 0.2), ("agent", 0.3, 0.5), ("era", 0.6, 0.9)])

    matches = find_matches(transcript, ["ai agent"])

    assert len(matches) == 1
    assert matches[0].start == 0.1
    assert matches[0].end == 0.5


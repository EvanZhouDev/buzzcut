from __future__ import annotations

from dataclasses import asdict, dataclass

from buzzcut.transcript import TranscriptWord, TranscriptionResult, flatten_words, normalize_query


@dataclass(slots=True)
class Match:
    query: str
    words: list[TranscriptWord]
    start: float
    end: float
    confidence: float | None = None
    word_start_index: int | None = None
    word_end_index: int | None = None


def find_matches(transcript: TranscriptionResult, queries: list[str]) -> list[Match]:
    words = [word for word in flatten_words(transcript) if word.normalized]
    compiled = [(query, normalize_query(query)) for query in queries]
    compiled = [(query, tokens) for query, tokens in compiled if tokens]

    matches: list[Match] = []
    for position in range(len(words)):
        for query, tokens in compiled:
            candidate = words[position : position + len(tokens)]
            if len(candidate) != len(tokens):
                continue
            if [word.normalized for word in candidate] != tokens:
                continue
            confidences = [word.confidence for word in candidate if word.confidence is not None]
            matches.append(
                Match(
                    query=query,
                    words=candidate,
                    start=candidate[0].start,
                    end=candidate[-1].end,
                    confidence=sum(confidences) / len(confidences) if confidences else None,
                    word_start_index=position,
                    word_end_index=position + len(tokens) - 1,
                )
            )

    return sorted(matches, key=lambda match: (match.start, match.end, match.query))


def match_to_dict(match: Match) -> dict:
    data = asdict(match)
    data["text"] = " ".join(word.text for word in match.words)
    return data

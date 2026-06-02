from __future__ import annotations

from collections import Counter
from copy import deepcopy
from string import Formatter


def apply_compositor_mode(
    clips: list[dict],
    *,
    mode: str,
    counter_label: str | None,
    caption_template: str | None,
    speed_step: float,
    max_speed: float,
) -> list[dict]:
    rendered = deepcopy([clip for clip in clips if clip.get("include", True)])
    scoreboard = Counter()

    for index, clip in enumerate(rendered, start=1):
        clip["clipIndex"] = index
        clip["counterValue"] = index
        clip["overlays"] = []

        if mode == "faster":
            clip["playbackRate"] = round(min(pow(speed_step, index - 1), max_speed), 4)
        else:
            clip["playbackRate"] = float(clip.get("playbackRate") or 1.0)

        if mode == "scoreboard":
            scoreboard[clip["query"]] += 1
            text = " | ".join(f"{query}: {scoreboard[query]}" for query in sorted(scoreboard))
            clip["overlays"].append(_counter_overlay(text, index))
            continue

        if caption_template is not None or counter_label is not None:
            template = caption_template or "{label}: {count}"
            text = _render_template(
                template,
                count=index,
                label=counter_label or clip["query"],
                word=clip["query"],
                text=clip["matchedText"],
            )
            clip["overlays"].append(_counter_overlay(text, index))

    return rendered


def _counter_overlay(text: str, value: int) -> dict:
    return {
        "type": "counter",
        "text": text,
        "value": value,
        "position": "top-right",
        "style": "default",
    }


def _render_template(template: str, **values: object) -> str:
    allowed = set(values)
    for _, field_name, _, _ in Formatter().parse(template):
        if field_name and field_name not in allowed:
            raise ValueError(f"Unknown caption template field: {field_name}")
    return template.format(**values)


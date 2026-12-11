"""Render the brief that tells the content writer what to produce.

Each ActivityKind has a template in briefs/<kind>.md; briefs/_contract.md is
appended to every brief and says what to pass to tutor_register_item.
Placeholders use {name}; unknown names render as "(none)".
cf. engine/service.py for where briefs are attached to an ActivitySpec.
"""

from __future__ import annotations

from importlib.resources import files

from learnharness.model.activities import ActivityKind
from learnharness.model.topics import Topic
from learnharness.pedagogy.thresholds import MAX_FADE


class _Defaults(dict):
    def __missing__(self, key: str) -> str:
        return "(none)"


def _template(name: str) -> str:
    return files("learnharness.pedagogy").joinpath("briefs", f"{name}.md").read_text(encoding="utf-8")


def render_brief(
    kind: ActivityKind,
    topic: Topic,
    fade_level: int = 0,
    prereq_titles: list[str] | None = None,
    context: dict | None = None,
) -> str:
    values = _Defaults(
        topic_title=topic.title,
        topic_summary=topic.summary or "(no summary given)",
        prereqs=", ".join(prereq_titles or []) or "(none)",
        fade_level=fade_level,
        max_fade=MAX_FADE,
        sources="; ".join(topic.sources) or "(none)",
    )
    values.update(context or {})
    body = _template(kind.value).format_map(values)
    contract = _template("_contract").format_map(values)
    return body.rstrip() + "\n\n" + contract

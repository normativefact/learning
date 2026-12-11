"""Render the brief that tells the content writer what to produce.

Each ActivityKind has a template in briefs/<kind>.md; briefs/_contract.md is
appended to every brief and says what to pass to tutor_register_item.
For one-shot generation (cf. engine/generate.py), render_writer_prompt appends
briefs/_contract_oneshot.md instead, which asks for one JSON object, and lists
unused question-bank entries; render_check_script_prompt asks for a checker.
Placeholders use {name}; unknown names render as "(none)".
cf. engine/service.py for where briefs are attached to an ActivitySpec.
"""

from __future__ import annotations

from importlib.resources import files

from learnharness.model.activities import ActivityKind
from learnharness.model.sources import BankEntry
from learnharness.model.topics import Topic
from learnharness.pedagogy.thresholds import MAX_FADE


class _Defaults(dict):
    def __missing__(self, key: str) -> str:
        return "(none)"


def _template(name: str) -> str:
    return files("learnharness.pedagogy").joinpath("briefs", f"{name}.md").read_text(encoding="utf-8")


def _values(topic: Topic, fade_level: int, prereq_titles: list[str] | None, context: dict | None) -> _Defaults:
    values = _Defaults(
        topic_title=topic.title,
        topic_summary=topic.summary or "(no summary given)",
        prereqs=", ".join(prereq_titles or []) or "(none)",
        fade_level=fade_level,
        max_fade=MAX_FADE,
        sources="; ".join(topic.sources) or "(none)",
    )
    values.update(context or {})
    return values


def render_brief(
    kind: ActivityKind,
    topic: Topic,
    fade_level: int = 0,
    prereq_titles: list[str] | None = None,
    context: dict | None = None,
    contract: str | None = "_contract",
    extra: dict | None = None,
) -> str:
    """contract=None renders the brief alone (cf. proto/writer.py, which adds its own wrapper)."""
    values = _values(topic, fade_level, prereq_titles, context)
    values.update(extra or {})
    body = _template(kind.value).format_map(values).rstrip()
    return body + "\n" if contract is None else body + "\n\n" + _template(contract).format_map(values)


def _bank_block(entries: list[BankEntry]) -> str:
    if not entries:
        return "(no entries; write a new question)"
    out = []
    for e in entries:
        src = e.sources[0]
        out.append(f"### id: {e.id}  (tier {e.tier}, from {src.title or src.url})\n"
                   f"Question:\n{e.question}\n\nMark scheme / solution:\n{e.answer_material}")
    return "\n\n".join(out)


bank_block = _bank_block  # public name for proto/writer.py


def render_writer_prompt(
    kind: ActivityKind,
    topic: Topic,
    fade_level: int,
    prereq_titles: list[str],
    context: dict,
    bank: list[BankEntry],
) -> str:
    types = "\n".join(f"- `{q.id}`: {q.description}" for q in topic.question_types) or "(none given; use \"\")"
    return render_brief(kind, topic, fade_level, prereq_titles, context, "_contract_oneshot",
                        {"question_types": types, "bank": _bank_block(bank)})


def render_check_script_prompt(reference: str, description: str, wrong_answers: list[str], failure: str | None = None) -> str:
    return _template("_check_script").format(
        reference=reference,
        description=description or "equivalent ways of writing the same value",
        wrong_answers="\n".join(f"- {w}" for w in wrong_answers) or "(none given)",
        failure=f"\nYour previous attempt was rejected: {failure}\nFix it.\n" if failure else "",
    )

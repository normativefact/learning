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

import json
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


def _tier_block(tier_view: dict, with_probe_field: bool) -> str:
    tier = tier_view.get("tier") or {}
    lines = [
        "## Tier context (knowledge database)",
        "",
        f"You are writing for tier {tier.get('level')} of this concept. Stay strictly inside this tier's "
        "`preserves`: do not ask about properties listed under `omits`, and do not use answers from other tiers.",
    ]
    bridge = tier.get("bridge")
    if bridge:
        values = " and ".join(str(v) for v in bridge.get("witness_values") or [])
        lines.append(
            f"Bridge: use the bridge property `{bridge.get('property_id')}` and its witness pair "
            f"(differing values: {values}) to expose the distinction the next tier resolves."
        )
    else:
        lines.append("This is the finest tier, so it has no bridge.")
    lines.append(
        "Probe seeds: prefer one of the probes listed under `probes` as the starting point "
        "(each seed has an `id` and its `properties`)."
    )
    if with_probe_field:
        lines.append(
            "If you build on a probe seed, set `probe_id` to that probe's `id`; otherwise set `probe_id` to null."
        )
    lines += ["", "```json", json.dumps(tier_view, indent=2, ensure_ascii=False), "```"]
    return "\n".join(lines)


def render_brief(
    kind: ActivityKind,
    topic: Topic,
    fade_level: int = 0,
    prereq_titles: list[str] | None = None,
    context: dict | None = None,
    contract: str | None = "_contract",
    extra: dict | None = None,
    tier_view: dict | None = None,
) -> str:
    """contract=None renders the brief alone (cf. proto/writer.py, which adds its own wrapper)."""
    values = _values(topic, fade_level, prereq_titles, context)
    values.update(extra or {})
    body = _template(kind.value).format_map(values).rstrip()
    if contract is None:
        text = body + "\n"
    else:
        text = body + "\n\n" + _template(contract).format_map(values)
    if tier_view is not None:
        block = _tier_block(tier_view, contract == "_contract_oneshot")
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    return text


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
    tier_view: dict | None = None,
) -> str:
    types = "\n".join(f"- `{q.id}`: {q.description}" for q in topic.question_types) or "(none given; use \"\")"
    return render_brief(kind, topic, fade_level, prereq_titles, context, "_contract_oneshot",
                        {"question_types": types, "bank": _bank_block(bank)}, tier_view=tier_view)


def render_check_script_prompt(reference: str, description: str, wrong_answers: list[str], failure: str | None = None) -> str:
    return _template("_check_script").format(
        reference=reference,
        description=description or "equivalent ways of writing the same value",
        wrong_answers="\n".join(f"- {w}" for w in wrong_answers) or "(none given)",
        failure=f"\nYour previous attempt was rejected: {failure}\nFix it.\n" if failure else "",
    )

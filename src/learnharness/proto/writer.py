"""`learn proto writer`: build the three-turn writer prompt, copy it, start the activity.

The brief comes from pedagogy/briefs.py (without the MCP contract, which is
for the tutoring agent); the wrapper is templates/writer_manual.md.
"""

from __future__ import annotations

import re
from importlib.resources import files
from pathlib import Path

from learnharness.model.activities import ActivityKind
from learnharness.pedagogy.briefs import bank_block, render_brief
from learnharness.pedagogy.thresholds import MAX_FADE
from learnharness.proto import clip, clock, state
from learnharness.proto.activities import sheet_label

from learnharness.proto.errors import ProtoError
from learnharness.proto.session_note import append_section, section
from learnharness.proto.workspace import Workspace
from learnharness.store.config import load_config
from learnharness.store.paths import StatePaths
from learnharness.store.repo import StateRepo

NO_TYPES = "none listed: propose one and name it in the KEY reply"


def template(name: str) -> str:
    return files("learnharness.proto").joinpath("templates", name).read_text(encoding="utf-8")


def fill(text: str, values: dict[str, str]) -> str:
    """Replace <name> placeholders in one pass, so inserted text is never re-scanned."""
    return re.sub(r"<(" + "|".join(re.escape(k) for k in values) + r")>", lambda m: values[m.group(1)], text)


def _read(path: str | None, what: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8").strip() if path else ""
    except OSError as exc:
        raise ProtoError(f"cannot read {what} {path}: {exc}") from None


def build_prompt(ws: Workspace, topic_id: str, kind: ActivityKind, fade: int,
                 prior_item: str | None = None, prior_attempt: str | None = None) -> str:
    if not 0 <= fade <= MAX_FADE:
        raise ProtoError(f"--fade must be between 0 and {MAX_FADE}")
    topic = ws.topic(topic_id)
    context = {}
    if kind is ActivityKind.CONSOLIDATION:
        if not (prior_item and prior_attempt):
            raise ProtoError("consolidation needs --prior-item FILE and --prior-attempt FILE")
        context = {"prior_item": _read(prior_item, "prior item"), "prior_attempt": _read(prior_attempt, "prior attempt")}
    prereqs = [ws.topic(p).title for p in topic.prereqs]
    brief = render_brief(kind, topic, fade, prereqs, context, contract=None)
    types = "".join(f"\n- `{q.id}`: {q.description}" for q in topic.question_types) or NO_TYPES
    bank = []
    if ws.vault is not None:
        bank = StateRepo(StatePaths(load_config(ws.vault).state_dir)).unused_bank(ws.course_id, topic_id)
    return fill(template("writer_manual.md"), {
        "question types": types,
        "bank entries": "\n\n" + bank_block(bank) if bank else "none",
        "brief": brief.rstrip(),
    })


def start(ws: Workspace, topic_id: str, kind: ActivityKind, fade: int, prior_item: str | None = None,
          prior_attempt: str | None = None, force: bool = False) -> str:
    prompt = build_prompt(ws, topic_id, kind, fade, prior_item, prior_attempt)
    if state.exists(ws) and not force:
        cur = state.load(ws)
        raise ProtoError(f"activity {cur['id']} ({cur['topic']}, {cur['activity']}) is still open. "
                         "Finish it with `learn proto log`, or start this one anyway with --force.")
    t = clock.now()
    activity_id = f"p{t:%Y%m%d-%H%M%S}"
    topic = ws.topic(topic_id)
    note = ws.sessions / f"{t:%Y-%m-%d}.md"
    heading = f"{t:%H:%M} · {topic.title} · {sheet_label(kind)} · fade {fade}"
    append_section(note, f"{t:%Y-%m-%d}", section(activity_id, kind.value, topic_id, heading))
    state.save(ws, {"id": activity_id, "topic": topic_id, "activity": kind.value, "fade": fade,
                    "note": note.relative_to(ws.root).as_posix(), "started_at": t.isoformat(),
                    "answered_at": None, "hints": 0})
    clip.deliver(prompt, "the writer prompt")
    print(f"Started {activity_id}: paste the writer's reply into the Question block of {note}")
    return activity_id

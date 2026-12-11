"""`learn proto cards`: an Anki import file with one note per question type of a topic."""

from __future__ import annotations

from pathlib import Path

from learnharness.proto.errors import ProtoError
from learnharness.proto.workspace import Workspace
from learnharness.store.jsonio import write_text_atomic

HEADER = ["#separator:tab", "#html:false", "#deck:LH::Question types", "#notetype:Basic"]


def _field(text: str) -> str:
    return " ".join(text.split())


def write_cards(ws: Workspace, topic_id: str) -> tuple[Path, int]:
    topic = ws.topic(topic_id)
    if not topic.question_types:
        raise ProtoError(f"topic {topic_id!r} lists no question types, so there are no cards to make")
    rows = [f"{_field(f'Practice: {topic.title} — {q.id}')}\t{_field(q.description or q.id)}" for q in topic.question_types]
    path = ws.work / f"anki-{topic_id}.txt"
    write_text_atomic(path, "\n".join([*HEADER, *rows]) + "\n")
    return path, len(rows)

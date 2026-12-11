"""The day's session note: append an activity section, read it back, add feedback.

Each section has hidden markers (cf. notes/markers.py) so the question and the
learner's answer can be found by activity id, wherever the learner typed.
"""

from __future__ import annotations

from pathlib import Path

from learnharness.notes.markers import (answer_end, answer_start, item_marker, question_end, question_region,
                                        question_start)
from learnharness.notes.parse import extract_answer
from learnharness.proto.errors import ProtoError
from learnharness.store.jsonio import write_text_atomic


def section(activity_id: str, kind: str, topic_id: str, heading: str) -> str:
    return (
        f"\n---\n\n## {heading}\n{item_marker(activity_id, kind, topic_id)}\n\n"
        f"### Question\n{question_start(activity_id)}\n\n\n{question_end(activity_id)}\n\n"
        f"### Your answer\n{answer_start(activity_id)}\n\n\n{answer_end(activity_id)}\n"
    )


def append_section(path: Path, date: str, text: str) -> None:
    old = path.read_text(encoding="utf-8") if path.exists() else f"# Session {date}\n"
    write_text_atomic(path, old.rstrip("\n") + "\n" + text)


def read(path: Path, activity_id: str) -> str:
    if not path.exists():
        raise ProtoError(f"session note {path} not found")
    return path.read_text(encoding="utf-8")


def read_blocks(note: str, activity_id: str) -> tuple[str, str]:
    """(question, answer) of the activity, stripped. Raises if a marker is gone."""
    m = question_region(activity_id).search(note)
    answer = extract_answer(note, activity_id)
    if m is None or answer is None:
        raise ProtoError(f"markers for activity {activity_id} are missing from the note; do not delete the <!-- --> lines")
    return m.group(1).strip(), answer


def insert_after_answer(path: Path, activity_id: str, block: str) -> None:
    from learnharness.notes.render import insert_after_answer as insert

    write_text_atomic(path, insert(read(path, activity_id), activity_id, block))

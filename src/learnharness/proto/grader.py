"""`learn proto grader`: save the KEY, read question and answer from the note, build the grader prompt."""

from __future__ import annotations

import sys
from datetime import datetime

from learnharness.proto import clip, clock, session_note, state
from learnharness.proto.activities import is_graded, parse_kind, sheet_label

from learnharness.proto.errors import ProtoError
from learnharness.proto.keyparse import parse_key
from learnharness.proto.workspace import Workspace
from learnharness.proto.writer import fill, template
from learnharness.store.jsonio import write_text_atomic


def minutes_between(started_at: str, answered_at: str) -> float:
    return (datetime.fromisoformat(answered_at) - datetime.fromisoformat(started_at)).total_seconds() / 60


def _record_answered(ws: Workspace, cur: dict) -> None:
    if not cur.get("answered_at"):  # keep the first time; re-running must not stretch it
        cur["answered_at"] = clock.now().isoformat()
        cur["minutes"] = round(minutes_between(cur["started_at"], cur["answered_at"]), 2)
        state.save(ws, cur)


def prepare(ws: Workspace, key_file: str | None = None) -> None:
    cur = state.load(ws)
    kind = parse_kind(cur["activity"])
    if not is_graded(kind):
        _record_answered(ws, cur)
        print(f"{sheet_label(kind)} is not graded: grading skipped, answer time recorded.")
        return
    key_text = clip.read_input(key_file, "KEY reply")
    note = session_note.read(ws.root / cur["note"], cur["id"])
    question, answer = session_note.read_blocks(note, cur["id"])
    if not question:
        raise ProtoError("the Question block in today's note is empty: paste the writer's turn-1 reply into it")
    if not answer:
        raise ProtoError("the Your answer block in today's note is empty: write your answer first")
    write_text_atomic(ws.work / f"{cur['id']}.key.md", key_text)
    key, missing = parse_key(key_text)
    if missing:
        print("Warning: the KEY reply has no: " + ", ".join(missing), file=sys.stderr)
    _record_answered(ws, cur)
    prompt = fill(template("grader_manual.md"), {
        "activity": sheet_label(kind),
        "question": question,
        "reference solution": key.reference_solution or "(missing from the KEY reply)",
        "rubric": key.rubric or "(missing from the KEY reply)",
        "final answer, or none": key.final_answer or "none",
        "answer": answer,
    })
    clip.deliver(prompt, "the grader prompt")
    print(f"Answered after {cur['minutes']:.0f} min. Paste it into the grader chat, then copy the reply and run `learn proto log`.")

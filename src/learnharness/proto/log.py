"""`learn proto log`: put the grade into the note, build the sheet row, close the activity."""

from __future__ import annotations

from collections.abc import Callable

from learnharness.notes.render import callout
from learnharness.proto import clip, clock, logrow, session_note, state
from learnharness.proto.activities import is_graded, parse_kind, sheet_label

from learnharness.proto.errors import ProtoError
from learnharness.proto.grader import minutes_between
from learnharness.proto.keyparse import Key, ParsedGrade, parse_grade, parse_key
from learnharness.proto.workspace import Workspace

FAIR = {"yes": "Yes", "no": "No", "unsure": "Unsure"}


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:  # stdin was used up reading the grader's reply
        return ""


def _fair(value: str | None) -> str:
    if not value:
        return ""
    if value.strip().lower() not in FAIR:
        raise ProtoError("--fair must be yes, no or unsure")
    return FAIR[value.strip().lower()]


def _feedback_blocks(grade: ParsedGrade, key: Key) -> str:
    parts = [grade.feedback]
    if grade.first_error and grade.first_error.lower() != "none":
        parts.append(f"**First error:** {grade.first_error}")
    if grade.misconceptions and grade.misconceptions.lower() != "none":
        parts.append(f"**Watch for:** {grade.misconceptions}")
    text = callout("feedback", f"Score {grade.score:g} · {grade.verdict or 'no verdict'}", "\n\n".join(p for p in parts if p))
    if key.reference_solution:
        text += "\n" + callout("example", "Reference solution", key.reference_solution, folded=True)
    return text


def build_row(cur: dict, grade: ParsedGrade | None, key: Key, minutes: float, tangent: str, fair: str, friction: str) -> dict:
    kind = parse_kind(cur["activity"])
    return {
        "Date": cur["started_at"][:10], "Topic": cur["topic"], "Activity": sheet_label(kind), "Fade": cur["fade"],
        "Score": "" if grade is None else f"{grade.score:g}", "Hints": cur.get("hints", 0),
        "Minutes": round(minutes), "Question type": key.question_type, "SOLO": key.solo, "Transfer": key.transfer,
        "Rubric tier": key.tier, "Tangent min": tangent, "Grade fair?": fair, "Friction": friction,
    }


def run(ws: Workspace, grade_file: str | None = None, tangent: str | None = None, fair: str | None = None,
        friction: str | None = None, row: int | None = None, ask: Callable[[str], str] = _ask) -> None:
    cur = state.load(ws)
    kind = parse_kind(cur["activity"])
    fair = _fair(fair)
    grade, key = None, Key()
    if is_graded(kind):
        grade, missing = parse_grade(clip.read_input(grade_file, "grader reply"))
        if missing:
            print("Warning: the grader reply has no: " + ", ".join(missing))
        key_path = ws.work / f"{cur['id']}.key.md"
        if key_path.exists():
            key, _ = parse_key(key_path.read_text(encoding="utf-8"))
        else:
            print(f"Warning: {key_path.name} not found (did you run `learn proto grader`?); key fields will be blank.")
        session_note.insert_after_answer(ws.root / cur["note"], cur["id"], _feedback_blocks(grade, key))
    if tangent is None:
        tangent = ask("Tangent minutes (blank for none): ")
    if not fair:
        fair = _fair(ask("Was the grade fair? yes/no/unsure (blank to skip): ") or None)
    if friction is None:
        friction = ask("Friction (what was awkward; blank for none): ")
    answered = cur.get("answered_at") or clock.now().isoformat()
    minutes = minutes_between(cur["started_at"], answered)
    values = build_row(cur, grade, key, minutes, tangent, fair, friction)
    next_row = row or state.logged_count(ws) + 2  # row 1 is the header
    parts = logrow.chunks(values)
    for n, (letter, text) in enumerate(parts):
        clip.deliver(text, f"sheet columns from {letter}")
        print(f"Paste at {letter}{next_row}")
        if n < len(parts) - 1:
            ask("Press Enter when pasted to get the next chunk: ")
    state.finish(ws, {"grade": grade.to_dict() if grade else None, "row": values, "sheet_row": next_row})
    print(f"Logged {cur['id']}.")

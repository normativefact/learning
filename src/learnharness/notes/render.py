"""Render items and feedback as Obsidian markdown.

cf. markers.py for the delimiters; engine/service.py and engine/submit.py for callers.
"""

from __future__ import annotations

from learnharness.model.activities import ActivityKind, Item
from learnharness.model.grades import Grade
from learnharness.notes.markers import answer_end, answer_start, item_marker

KIND_LABELS = {
    ActivityKind.DIAGNOSTIC: "Quick check",
    ActivityKind.PRETEST: "Guess first",
    ActivityKind.EXPLANATION: "Explanation",
    ActivityKind.PRODUCTIVE_FAILURE: "Explore",
    ActivityKind.CONSOLIDATION: "Consolidation",
    ActivityKind.WORKED_EXAMPLE: "Worked example",
    ActivityKind.PRACTICE: "Practice",
    ActivityKind.ANALYSIS: "Analysis",
    ActivityKind.OPEN_PROBLEM: "Open problem",
}


def note_header(date: str) -> str:
    return f"# Session {date}\n\nWrite each answer between the markers under **Your answer**, then ask the agent to grade.\n"


def item_section(item: Item, topic_title: str, time_label: str) -> str:
    label = KIND_LABELS[item.kind]
    return (
        f"\n---\n\n## {time_label} · {label} · {topic_title}\n"
        f"{item_marker(item.id, item.kind.value, item.topic_id)}\n\n"
        f"{item.content_md.strip()}\n\n"
        f"### Your answer\n"
        f"{answer_start(item.id)}\n\n\n"
        f"{answer_end(item.id)}\n"
    )


def _callout(kind: str, title: str, body: str, folded: bool = False) -> str:
    fold = "-" if folded else ""
    lines = [f"> [!{kind}]{fold} {title}"]
    lines += [f"> {line}" if line else ">" for line in body.strip().splitlines()]
    return "\n".join(lines) + "\n"


callout = _callout  # public name for proto/log.py


def grade_block(grade: Grade) -> str:
    parts = [grade.feedback.strip()]
    if grade.first_error:
        parts.append(f"**First error:** {grade.first_error}")
    if grade.misconceptions:
        parts.append("**Watch for:** " + "; ".join(grade.misconceptions))
    if grade.mechanical and grade.mechanical.get("checked"):
        parts.append(f"**Code check:** {grade.mechanical.get('detail', '')}")
    kind = {"correct": "success", "partial": "warning", "incorrect": "failure"}.get(grade.verdict, "note")
    title = f"Score {grade.score:.2f} · {grade.verdict} · graded by {grade.grader}"
    return _callout(kind, title, "\n\n".join(p for p in parts if p))


def reveal_block(title: str, text: str, folded: bool = False) -> str:
    return _callout("info", title, text, folded=folded)


def message_block(text: str) -> str:
    return _callout("note", "Recorded", text)


def insert_after_answer(note_text: str, item_id: str, block: str) -> str:
    """Insert `block` right after the item's answer-end marker."""
    end = answer_end(item_id)
    idx = note_text.find(end)
    if idx < 0:
        raise ValueError(f"answer area for item {item_id} not found in the note")
    cut = idx + len(end)
    return note_text[:cut] + "\n\n" + block + note_text[cut:]

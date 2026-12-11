"""Read the learner's answer back out of a session note.

cf. markers.py for the delimiters.
"""

from __future__ import annotations

import re

from learnharness.notes.markers import answer_region

_FINAL = re.compile(r"^\s*\**\s*final answer\s*\**\s*[:=]\s*\**\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)


def extract_answer(note_text: str, item_id: str) -> str | None:
    """The text between the item's answer markers, stripped. None if the markers are gone."""
    m = answer_region(item_id).search(note_text)
    return m.group(1).strip() if m else None


def extract_final_answer(answer_text: str) -> str | None:
    """The last `Final answer: ...` line in an answer, if any."""
    matches = _FINAL.findall(answer_text or "")
    return matches[-1].strip() if matches else None

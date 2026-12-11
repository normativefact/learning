"""The writer's KEY reply and the grader's reply, as typed fields.

cf. labelled.py for the label rules. Missing fields are reported, not raised,
except a Score that is missing or outside 0 to 1 (cf. parse_grade).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from learnharness.proto.errors import ProtoError
from learnharness.proto.labelled import parse_fields

KEY_LABELS = ["Reference solution", "Rubric", "Final answer", "Rubric tier", "Question type", "SOLO level", "Transfer"]
GRADE_LABELS = ["Score", "Verdict", "First error", "Misconceptions", "Feedback"]


@dataclass
class Key:
    reference_solution: str = ""
    rubric: str = ""
    final_answer: str = ""
    tier: str = ""         # "1", "2" or "3"
    tier_note: str = ""    # the rest of the Rubric tier line (source link)
    question_type: str = ""
    solo: str = ""         # "1" to "4"
    transfer: str = ""     # none | near | far


@dataclass
class ParsedGrade:
    score: float
    verdict: str
    first_error: str
    misconceptions: str
    feedback: str

    def to_dict(self) -> dict:
        return asdict(self)


def _digit(value: str, allowed: str) -> str:
    m = re.search(rf"[{allowed}]", value)
    return m.group(0) if m else ""


def parse_key(text: str) -> tuple[Key, list[str]]:
    f = parse_fields(text, KEY_LABELS)
    transfer = re.search(r"\b(none|near|far)\b", f.get("Transfer", ""), re.IGNORECASE)
    qtype = f.get("Question type", "").strip().strip("`*_ ").split()
    key = Key(
        reference_solution=f.get("Reference solution", ""),
        rubric=f.get("Rubric", ""),
        final_answer=f.get("Final answer", ""),
        tier=_digit(f.get("Rubric tier", ""), "123"),
        tier_note=f.get("Rubric tier", ""),
        question_type=qtype[0].strip("`*_,.") if qtype else "",
        solo=_digit(f.get("SOLO level", ""), "1-4"),
        transfer=transfer.group(1).lower() if transfer else "",
    )
    missing = [label for label in KEY_LABELS if label not in f]
    return key, missing


def parse_grade(text: str) -> tuple[ParsedGrade, list[str]]:
    f = parse_fields(text, GRADE_LABELS)
    m = re.search(r"\d+(?:\.\d+)?|\.\d+", f.get("Score", ""))
    score = float(m.group(0)) if m else None
    if score is None or not 0 <= score <= 1:
        raise ProtoError(f"Score is missing or not between 0 and 1 (got {f.get('Score', 'nothing')!r}). The reply was:\n\n{text}")
    verdict = f.get("Verdict", "").lower()
    word = next((w for w in ("incorrect", "partial", "correct") if w in verdict), verdict)
    grade = ParsedGrade(score, word, f.get("First error", ""), f.get("Misconceptions", ""), f.get("Feedback", ""))
    return grade, [label for label in GRADE_LABELS if label not in f]

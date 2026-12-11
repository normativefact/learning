"""Build the grader prompt. The wording lives in grader_prompt.md.

The grader sees the question, reference, rubric, code-check result and the
answer, and nothing of the tutoring conversation.
cf. runners.py (sends it), schema.py (parses the reply).
"""

from __future__ import annotations

from importlib.resources import files

from learnharness.model.grades import MechanicalResult


def _template() -> str:
    return files("learnharness.grading").joinpath("grader_prompt.md").read_text(encoding="utf-8")


def mechanical_status(m: MechanicalResult) -> str:
    if not m.checked:
        return "not checked"
    return "correct" if m.correct else "incorrect"


def build_grader_prompt(
    kind: str,
    question: str,
    reference: str,
    rubric: str,
    answer: str,
    mechanical: MechanicalResult,
) -> str:
    return _template().format(
        kind=kind,
        question=question.strip(),
        reference=reference.strip(),
        rubric=rubric.strip(),
        mechanical_status=mechanical_status(mechanical),
        mechanical_detail=mechanical.detail or "(none)",
        answer=answer.strip() or "(empty)",
    )

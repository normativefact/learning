"""One grading pass: ask the LLM grader, reconcile with the code check, fall back.

Order: each runner in turn until one returns a parsable grade. If none does,
grade from the code check alone, or return verdict "ungraded" so the learner
can retry later. cf. engine/submit.py for the caller.
"""

from __future__ import annotations

from learnharness.grading.prompt import build_grader_prompt
from learnharness.grading.runners import Runner, RunnerError
from learnharness.grading.schema import parse_grade
from learnharness.model.grades import Grade, MechanicalResult

# A wrong final answer (by code) caps the LLM's score at this.
WRONG_FINAL_ANSWER_CAP = 0.6


def reconcile(fields: dict, mechanical: MechanicalResult) -> dict:
    if mechanical.checked and mechanical.correct is False and fields["score"] > WRONG_FINAL_ANSWER_CAP:
        fields = {**fields, "score": WRONG_FINAL_ANSWER_CAP, "verdict": "partial"}
    return fields


def mechanical_only(mechanical: MechanicalResult, errors: list[str]) -> Grade:
    note = "LLM grader unavailable (" + "; ".join(errors) + ")." if errors else ""
    if mechanical.checked:
        ok = bool(mechanical.correct)
        return Grade(
            score=1.0 if ok else 0.0,
            verdict="correct" if ok else "incorrect",
            feedback=f"Graded on the final answer only. {note}".strip(),
            grader="code-check",
            mechanical=mechanical.to_dict(),
        )
    return Grade(
        score=0.0,
        verdict="ungraded",
        feedback=f"Could not grade this answer yet. {note} Ask to grade again later.".strip(),
        grader="none",
        mechanical=mechanical.to_dict(),
    )


def grade_answer(
    runners: list[Runner],
    kind: str,
    question: str,
    reference: str,
    rubric: str,
    answer: str,
    mechanical: MechanicalResult,
) -> Grade:
    prompt = build_grader_prompt(kind, question, reference, rubric, answer, mechanical)
    errors: list[str] = []
    for runner in runners:
        try:
            fields = reconcile(parse_grade(runner.run(prompt)), mechanical)
        except (RunnerError, ValueError) as exc:
            errors.append(str(exc))
            continue
        return Grade(**fields, grader=runner.name, mechanical=mechanical.to_dict())
    return mechanical_only(mechanical, errors)

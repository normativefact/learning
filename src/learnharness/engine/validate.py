"""Checks on an item before it is stored, shared by session and one-shot mode.

Messages are written for whoever produced the item: the session agent (v0 mode)
or the writer model (cf. generate.py, which sends them back for one retry).
"""

from __future__ import annotations

from learnharness.checking.parsing import to_expr
from learnharness.engine.errors import TutorError
from learnharness.model.activities import ActivitySpec, CheckSpec


def validate_content(spec: ActivitySpec, content_md: str, reference_solution: str, rubric: str) -> None:
    if not content_md.strip():
        raise TutorError("content_md is empty.")
    if not reference_solution.strip():
        raise TutorError("reference_solution is required.")
    if spec.graded and not rubric.strip():
        raise TutorError("rubric is required for graded activities.")
    ref = reference_solution.strip()
    if len(ref) > 40 and ref in content_md:
        raise TutorError("content_md contains the reference solution. Remove it; the learner must not see it.")


def sympy_answer_ok(final_answer: str | None) -> bool:
    try:
        to_expr(final_answer or "")
    except ValueError:
        return False
    return True


def validate_check(final_answer: str | None, check_type: str, tolerance: float | None) -> CheckSpec:
    if check_type not in ("none", "symbolic", "numeric"):
        raise TutorError("check_type must be 'none', 'symbolic' or 'numeric'.")
    if check_type != "none":
        if not final_answer:
            raise TutorError(f"check_type '{check_type}' needs final_answer.")
        try:
            to_expr(final_answer)
        except ValueError as exc:
            raise TutorError(f"final_answer is not valid sympy syntax: {exc}") from exc
    return CheckSpec(type=check_type, answer=final_answer if check_type != "none" else None, tolerance=tolerance)


def validate_item(spec, content_md, reference_solution, rubric, final_answer, check_type, tolerance) -> CheckSpec:
    validate_content(spec, content_md, reference_solution, rubric)
    return validate_check(final_answer, check_type, tolerance)

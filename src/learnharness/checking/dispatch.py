"""Run the check an item asks for. The one entry point of this package.

cf. model/activities.py CheckSpec; engine/submit.py for the caller.
"""

from __future__ import annotations

from learnharness.checking.numeric import check_numeric
from learnharness.checking.sandbox import run_script
from learnharness.checking.symbolic import check_symbolic
from learnharness.model.activities import CheckSpec
from learnharness.model.grades import MechanicalResult

NOT_CHECKED = MechanicalResult(checked=False, correct=None, detail="no code check for this item")


def run_check(spec: CheckSpec, final_answer: str | None) -> MechanicalResult:
    if spec.type == "script":
        return _check_script(spec, final_answer)
    if spec.type == "none" or not spec.answer:
        return NOT_CHECKED
    if not final_answer:
        return MechanicalResult(checked=False, correct=None, detail="no 'Final answer:' line found")
    if spec.type == "symbolic":
        return check_symbolic(spec.answer, final_answer)
    if spec.type == "numeric":
        return check_numeric(spec.answer, final_answer, spec.tolerance)
    return MechanicalResult(checked=False, correct=None, detail=f"unknown check type {spec.type!r}")


def _check_script(spec: CheckSpec, final_answer: str | None) -> MechanicalResult:
    if not spec.script:
        return NOT_CHECKED
    if not final_answer:
        return MechanicalResult(checked=False, correct=None, detail="no 'Final answer:' line found")
    res = run_script(spec.script, final_answer)
    if res.ok is None:  # a broken script says nothing about the learner's answer
        return MechanicalResult(checked=False, correct=None, detail=f"check script failed: {res.error}")
    return MechanicalResult(checked=True, correct=res.ok, detail="checked by script")

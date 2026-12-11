"""Symbolic equivalence: is the learner's expression equal to the expected one?

cf. parsing.py for input handling; dispatch.py for when this runs.
"""

from __future__ import annotations

import sympy

from learnharness.checking.parsing import to_expr
from learnharness.model.grades import MechanicalResult


def check_symbolic(expected: str, given: str) -> MechanicalResult:
    try:
        a, b = to_expr(expected), to_expr(given)
    except ValueError as exc:
        return MechanicalResult(checked=False, correct=None, detail=str(exc))
    try:
        equal = sympy.simplify(a - b) == 0
        if not equal:
            equal = bool(a.equals(b))
    except Exception as exc:
        return MechanicalResult(checked=False, correct=None, detail=f"comparison failed: {exc}")
    detail = "equivalent to the expected answer" if equal else f"not equivalent to the expected answer"
    return MechanicalResult(checked=True, correct=equal, detail=detail)

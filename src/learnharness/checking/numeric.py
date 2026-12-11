"""Numeric comparison within a relative tolerance.

Both sides may be expressions ("1/6", "sqrt(2)/2"); they are evaluated first.
cf. dispatch.py for when this runs.
"""

from __future__ import annotations

import math

from learnharness.checking.parsing import to_expr
from learnharness.model.grades import MechanicalResult

DEFAULT_REL_TOL = 1e-3


def check_numeric(expected: str, given: str, tolerance: float | None = None) -> MechanicalResult:
    tol = tolerance if tolerance is not None else DEFAULT_REL_TOL
    try:
        a = float(to_expr(expected).evalf())
        b = float(to_expr(given).evalf())
    except (ValueError, TypeError) as exc:
        return MechanicalResult(checked=False, correct=None, detail=f"not a number: {exc}")
    ok = math.isclose(a, b, rel_tol=tol, abs_tol=tol * 1e-3)
    detail = f"{b:g} vs expected {a:g} (relative tolerance {tol:g})"
    return MechanicalResult(checked=True, correct=ok, detail=detail)

"""Parse a learner's or a reference final answer into a sympy expression.

Accepts `^` for powers, implicit multiplication (`2x`), a trailing period, and
LaTeX-ish wrappers like `$...$`. cf. symbolic.py and numeric.py for use.
"""

from __future__ import annotations

import re

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

_TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)
_LATEX_SUBS = [
    (re.compile(r"\\frac\{([^{}]*)\}\{([^{}]*)\}"), r"((\1)/(\2))"),
    (re.compile(r"\\sqrt\{([^{}]*)\}"), r"sqrt(\1)"),
    (re.compile(r"\\cdot|\\times"), "*"),
    (re.compile(r"\\left|\\right"), ""),
]


def clean(text: str) -> str:
    s = text.strip().strip("$").strip()
    for pattern, repl in _LATEX_SUBS:
        s = pattern.sub(repl, s)
    s = s.replace("{", "(").replace("}", ")")
    return s.rstrip(".").strip()


def to_expr(text: str) -> sympy.Expr:
    """Raise ValueError if the text cannot be parsed."""
    try:
        return parse_expr(clean(text), transformations=_TRANSFORMS, evaluate=True)
    except Exception as exc:  # sympy raises many types
        raise ValueError(f"could not parse {text!r}: {exc}") from exc

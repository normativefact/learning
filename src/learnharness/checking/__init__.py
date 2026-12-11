"""Check final answers by code before any LLM sees them. Imports model/ only.

- dispatch.py  pick the checker named by an item's CheckSpec
- symbolic.py  sympy equivalence ("1/6" vs "2/12", "x^2+2x+1" vs "(x+1)^2")
- numeric.py   numbers within a relative tolerance
- parsing.py   shared sympy parsing of learner input
"""

"""Parse the grader's reply into validated fields.

Models sometimes wrap JSON in prose or code fences; take the outermost object.
cf. grader_prompt.md for the format asked for.
"""

from __future__ import annotations

import json

VERDICTS = ("correct", "partial", "incorrect")


def extract_json(text: str) -> dict:
    """Outermost {...} in a model reply; raises ValueError (or JSONDecodeError, a ValueError)."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the reply")
    return json.loads(text[start : end + 1])


def parse_grade(text: str) -> dict:
    """Return dict(score, verdict, feedback, first_error, misconceptions). Raise ValueError if unusable."""
    try:
        data = extract_json(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"grader output is not valid JSON: {exc}") from exc
    try:
        score = float(data["score"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("grader output has no numeric score") from exc
    score = min(1.0, max(0.0, score))
    verdict = str(data.get("verdict", "")).lower()
    if verdict not in VERDICTS:
        verdict = "correct" if score >= 0.9 else "partial" if score > 0 else "incorrect"
    misconceptions = data.get("misconceptions") or []
    if not isinstance(misconceptions, list):
        misconceptions = [str(misconceptions)]
    return {
        "score": score,
        "verdict": verdict,
        "feedback": str(data.get("feedback") or "").strip(),
        "first_error": data.get("first_error") or None,
        "misconceptions": [str(m) for m in misconceptions],
    }

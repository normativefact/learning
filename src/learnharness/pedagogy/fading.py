"""Adaptive fading of worked examples.

Removing worked steps based on each learner's scores beats a fixed schedule
(Salden et al., 2010). Fading is backward: the last steps are blanked first.
cf. thresholds.py for the numbers; briefs/practice.md for how a level is rendered.
"""

from learnharness.pedagogy.thresholds import FADE_DOWN_SCORE, FADE_UP_SCORE, MAX_FADE


def next_fade(level: int, score: float) -> int:
    """Fade level for the next practice item, given the score on this one."""
    if score >= FADE_UP_SCORE:
        return min(level + 1, MAX_FADE)
    if score < FADE_DOWN_SCORE:
        return max(level - 1, 1)  # stay in practice; stage EXAMPLE is level 0
    return level

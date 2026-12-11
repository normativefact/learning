"""Every tunable number in the pedagogy, in one place.

Change values here, not in the functions that use them.
cf. progression.py, fading.py for where they are applied.
"""

# Mastery is a moving average of graded scores (0..1).
MASTERY_ALPHA = 0.4            # weight of the newest score
MASTERY_THRESHOLD = 0.8        # at or above: the topic can move on
MIN_GRADED_FOR_MASTERY = 2     # graded attempts needed before MASTERED

# A single graded answer.
PASS_SCORE = 0.6               # enough to move to the next stage
HINT_PENALTY = 0.15            # score multiplier lost per hint used, for mastery only

# Diagnostic (first-step check) on a new topic.
EXPERT_DIAGNOSTIC_SCORE = 0.8  # at or above: expert mode for this topic

# Expert mode.
DEMOTE_SCORE = 0.5             # an open problem below this drops back to beginner mode

# Fading of worked examples. 0 = full worked example, MAX_FADE = full problem.
MAX_FADE = 3
FADE_UP_SCORE = 0.8            # at or above: remove one more worked step
FADE_DOWN_SCORE = 0.5          # below: give one worked step back

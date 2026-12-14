"""Minimal pilot tier-advance rule.

A graded attempt advances a kb-backed concept one tier when the item came from
a probe targeting the current tier's bridge property and scored at or above
the pass threshold. Pure data only; kb resolution happens in the engine.
cf. thresholds.py (PASS_SCORE), engine/submit.py (caller).
"""

from __future__ import annotations

from learnharness.model.learner import TopicRecord
from learnharness.pedagogy import thresholds as T


def targets_bridge(probe_properties: tuple[str, ...] | list[str], bridge_property: str | None) -> bool:
    return bool(bridge_property) and bridge_property in tuple(probe_properties)


def advance_tier(
    record: TopicRecord,
    *,
    bridge_property: str | None,
    probe_properties: tuple[str, ...] | list[str] = (),
    score: float | None,
    max_tier: int,
) -> bool:
    """Advance record.tier by one if the attempt targets the bridge and passes.

    Returns True when the tier changed; never goes past max_tier.
    """
    if score is None or score < T.PASS_SCORE:
        return False
    if not targets_bridge(probe_properties, bridge_property):
        return False
    if record.tier >= max_tier:
        return False
    record.tier += 1
    return True

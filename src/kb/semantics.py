"""What a tier means, computed on the finite case model.

A property descends to a tier's quotient iff it is constant on every block.
cf. validate.py, which uses these to check declared preserves/omits and witnesses.
"""

from __future__ import annotations

from kb.model import Concept, Property, Tier


def value_key(v: object) -> tuple[str, object]:
    """Strict equality: True must not equal 1, "1/2" must not equal 0.5."""
    return (type(v).__name__, v)


def descending(c: Concept, tier: Tier) -> set[str]:
    """Property ids constant on every block of the tier's partition."""
    out: set[str] = set()
    for p in c.properties:
        if all(len({value_key(p.values.get(x)) for x in block}) == 1 for block in tier.blocks):
            out.add(p.id)
    return out


def failing_block(c: Concept, tier: Tier, p: Property) -> list[str] | None:
    """A block on which p takes more than one value, or None if p descends."""
    for block in tier.blocks:
        if len({value_key(p.values.get(x)) for x in block}) > 1:
            return sorted(block)
    return None

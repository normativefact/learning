"""The compiled study map as pure data.

A map is a knowledge base, not learner state: concepts, shared notation, and
per-concept resolution tiers. Each concept carries a finite case table, which is
the semantics the validator checks against (cf. validate.py).

No imports from learnharness and no model calls.
cf. project.py (the Course view the harness consumes), load.py (YAML in).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Notation:
    """A symbol and what it means. Shared symbols must agree across concepts."""

    symbol: str
    meaning: str


@dataclass(frozen=True)
class Property:
    """A question with a definite answer on each case. A function case -> value."""

    id: str
    question: str
    values: dict[str, object]  # case id -> answer


@dataclass(frozen=True)
class Bridge:
    """What the next refinement buys: a property plus a pair the tier identifies."""

    property: str
    witness: tuple[str, str]


@dataclass(frozen=True)
class Tier:
    """A resolution: a partition of the cases plus what it may and may not assert."""

    level: int
    name: str
    blocks: tuple[frozenset[str], ...]  # equivalence classes of the cases
    preserves: tuple[str, ...]          # properties constant on every block
    omits: tuple[str, ...]              # properties that vary inside some block
    bridge: Bridge | None = None        # required except on the finest tier
    probes: tuple[str, ...] = ()        # free-text probe seeds for now


@dataclass(frozen=True)
class Concept:
    id: str
    title: str
    kind: str  # fact | concept | procedure (matches learnharness KnowledgeType)
    prereqs: tuple[str, ...]
    summary: str
    sources: tuple[str, ...]
    notation: tuple[Notation, ...]
    cases: dict[str, str]               # case id -> one-line description
    properties: tuple[Property, ...]
    tiers: tuple[Tier, ...]
    unfolds_into: tuple[str, ...] = ()


@dataclass(frozen=True)
class KnowledgeMap:
    id: str
    title: str
    concepts: dict[str, Concept]

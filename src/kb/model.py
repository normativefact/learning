"""The compiled study map as pure data.

A map is a knowledge base, not learner state: concepts, shared notation, and
per-concept resolution tiers. Each concept carries a finite case table, which is
the semantics the validator checks against (cf. validate.py).

No imports from learnharness and no model calls.
cf. project.py (the Course view the harness consumes), load.py (YAML in).
"""

from __future__ import annotations

from dataclasses import dataclass, field

SUPPORTED_SCHEMA_VERSION = 0


@dataclass(frozen=True)
class Notation:
    """A symbol and what it means. Shared symbols must agree across concepts."""

    symbol: str
    meaning: str
    type: str | None = None


@dataclass(frozen=True)
class Property:
    """A question with a definite answer on each case. A function case -> value."""

    id: str
    question: str
    values: dict[str, object]  # case id -> answer
    unit: str | None = None
    answer_kind: str | None = None


@dataclass(frozen=True)
class Bridge:
    """What the next refinement buys: a property plus a pair the tier identifies."""

    property: str
    witness: tuple[str, str]


@dataclass(frozen=True)
class Source:
    """A map-registry bibliographic source. Concepts refer to it by id."""

    id: str
    citation: str
    url: str | None = None
    edition: str | None = None
    isbn: str | None = None
    checksum: str | None = None
    unknown: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class QuestionType:
    """A kind of question the concept is tested with."""

    id: str
    description: str = ""


@dataclass(frozen=True)
class Verifier:
    """A machine-checkable or rubric verifier for a probe (schema v0)."""

    kind: str
    value: object | None = None
    expr: object | None = None
    answer_symbol: object | None = None
    tolerance: object | None = None
    options: object = ()
    answer: object | None = None
    criteria: object = ()
    unknown: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class Probe:
    """A tier seed question. Legacy bare strings have id=None and verifier=None."""

    prompt: str
    id: str | None = None
    case: str | None = None
    properties: tuple[str, ...] = ()
    verifier: Verifier | None = None
    unknown: tuple[str, ...] = ()
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class Claim:
    """One provenance claim about a dotted path inside a concept."""

    claim: str
    source: str
    quote: object | None = None
    char_interval: object | None = None
    alignment: object = "ungrounded"
    issues: tuple[str, ...] = ()


@dataclass(frozen=True)
class Tier:
    """A resolution: a partition of the cases plus what it may and may not assert."""

    level: int
    name: str
    blocks: tuple[frozenset[str], ...]  # equivalence classes of the cases
    preserves: tuple[str, ...]          # properties constant on every block
    omits: tuple[str, ...]              # properties that vary inside some block
    bridge: Bridge | None = None        # required except on the finest tier
    probes: tuple[Probe, ...] = ()      # seed questions; legacy bare strings allowed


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
    question_types: tuple[QuestionType, ...] = ()
    provenance: tuple[Claim, ...] = ()


@dataclass(frozen=True)
class KnowledgeMap:
    id: str
    title: str
    concepts: dict[str, Concept]
    schema_version: int = 0
    sources: tuple[Source, ...] = ()
    schema_version_declared: bool = field(default=True, compare=False, repr=False)

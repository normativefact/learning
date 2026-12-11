"""Sources found on the web, and the bank of questions found with them.

Source     a URL, what kind of document it is, and a verbatim excerpt that the
           engine checks against the fetched page (cf. discovery/verify.py).
BankEntry  a question found with its mark scheme or worked solution. The bank is
           stored outside the vault because it holds answers (cf. store/bank.py).
Pure data. cf. model/activities.py (AnswerKey carries sources and a rubric tier).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

SOURCE_KINDS = ("mark_scheme", "solution", "syllabus", "reference")

# Rubric tiers: how much the rubric can be trusted.
TIER_PUBLISHED = 1  # a published mark scheme
TIER_SOLUTION = 2   # a rubric grounded in a found worked solution
TIER_MODEL = 3      # written by the model with no source


@dataclass(frozen=True)
class Source:
    url: str
    title: str = ""
    kind: str = "reference"   # one of SOURCE_KINDS
    excerpt: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Source":
        return cls(url=str(d.get("url", "")), title=str(d.get("title") or ""),
                   kind=str(d.get("kind") or "reference"), excerpt=str(d.get("excerpt") or ""))


@dataclass
class BankEntry:
    id: str
    topic_id: str
    question: str
    answer_material: str      # the mark scheme or worked solution, as found
    tier: int                 # TIER_PUBLISHED or TIER_SOLUTION
    sources: list[Source] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["sources"] = [s.to_dict() for s in self.sources]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "BankEntry":
        d = dict(d)
        d["sources"] = [Source.from_dict(s) for s in d.get("sources") or []]
        return cls(**d)

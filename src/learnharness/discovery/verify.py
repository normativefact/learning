"""Check sources in code, not in the prompt: fetch each URL, find the excerpt.

A source is kept only if its URL can be fetched and its excerpt appears in the
page text after normalising case and whitespace. Maths text extracted from PDFs
loses spacing and breaks lines, so a second, fuzzier test is allowed: the
excerpt is cut into chunks and enough of them must appear in the page with all
spacing and punctuation removed. A bank entry with no surviving source is dropped.
cf. fetch.py (Fetcher), parse.py (what is verified), engine/discover.py (caller).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from learnharness.discovery.fetch import Fetcher, FetchError
from learnharness.model.sources import BankEntry, Source

MIN_EXCERPT_CHARS = 30
MIN_SQUASHED_CHARS = 20  # after removing spaces and punctuation (maths is mostly symbols)
CHUNK = 24
FUZZY_COVERAGE = 0.85


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).lower()).strip()


def _squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", _norm(text))


def excerpt_found(excerpt: str, page: str) -> bool:
    ex = _norm(excerpt)
    if len(ex) < MIN_EXCERPT_CHARS:
        return False
    if ex in _norm(page):
        return True
    ex_s, page_s = _squash(excerpt), _squash(page)
    if len(ex_s) < MIN_SQUASHED_CHARS:
        return False
    if ex_s in page_s:
        return True
    chunks = [ex_s[i : i + CHUNK] for i in range(0, len(ex_s) - CHUNK + 1, CHUNK)] or [ex_s]
    return sum(c in page_s for c in chunks) / len(chunks) >= FUZZY_COVERAGE


@dataclass
class VerifyReport:
    kept: int = 0
    dropped: int = 0
    log: list[str] = field(default_factory=list)


class _Cache:
    def __init__(self, fetcher: Fetcher):
        self.fetcher, self.pages = fetcher, {}

    def get(self, url: str) -> str:
        if url not in self.pages:
            try:
                self.pages[url] = self.fetcher.fetch(url)
            except FetchError as exc:
                self.pages[url] = exc
        if isinstance(self.pages[url], FetchError):
            raise self.pages[url]
        return self.pages[url]


def _check(src: Source, cache: _Cache) -> str | None:
    """Return the reason to drop the source, or None to keep it."""
    try:
        page = cache.get(src.url)
    except FetchError as exc:
        return f"fetch failed ({exc})"
    if not page.strip():
        return "page has no extractable text"
    if len(_norm(src.excerpt)) < MIN_EXCERPT_CHARS:
        return "excerpt missing or too short"
    return None if excerpt_found(src.excerpt, page) else "excerpt not found in page"


def verify_sources(
    topic_sources: dict[str, list[Source]], bank: list[BankEntry], fetcher: Fetcher
) -> tuple[dict[str, list[Source]], list[BankEntry], VerifyReport]:
    cache, report = _Cache(fetcher), VerifyReport()

    def keep(src: Source, where: str) -> bool:
        reason = _check(src, cache)
        if reason:
            report.dropped += 1
            report.log.append(f"dropped source {src.url} ({where}): {reason}")
            return False
        report.kept += 1
        return True

    kept_topics = {tid: [s for s in srcs if keep(s, f"topic {tid}")] for tid, srcs in topic_sources.items()}
    kept_bank = []
    for entry in bank:
        entry.sources = [s for s in entry.sources if keep(s, f"bank {entry.id}")]
        if entry.sources:
            kept_bank.append(entry)
        else:
            report.log.append(f"dropped bank entry {entry.id}: no surviving source")
    return kept_topics, kept_bank, report

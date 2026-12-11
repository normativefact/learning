"""Fetch a URL and turn it into plain text (HTML or PDF). The only network code here.

A Fetcher is anything with `fetch(url) -> str` that raises FetchError. Tests inject
a fake; the real one is HttpFetcher. cf. verify.py (caller).
"""

from __future__ import annotations

import io
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Protocol

TIMEOUT_S = 15.0
MAX_BYTES = 25_000_000
USER_AGENT = "learnharness-source-check/0.1"


class FetchError(RuntimeError):
    pass


class Fetcher(Protocol):
    def fetch(self, url: str) -> str: ...


class _Text(HTMLParser):
    _SKIP = {"script", "style", "noscript", "template"}
    _BREAK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "table"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip += 1
        elif tag in self._BREAK:
            self.parts.append("\n")
        elif tag == "img":  # maths is often an image with its LaTeX in alt text
            alt = dict(attrs).get("alt")
            if alt:
                self.parts.append(f" {alt} ")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    p = _Text()
    p.feed(html)
    return "".join(p.parts)


def pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:  # pypdf raises many types on damaged files
        raise FetchError(f"could not read PDF: {exc}") from exc


def bytes_to_text(data: bytes, content_type: str, url: str) -> str:
    if data[:5] == b"%PDF-" or "pdf" in content_type.lower() or url.lower().split("?")[0].endswith(".pdf"):
        return pdf_to_text(data)
    return html_to_text(data.decode("utf-8", errors="replace"))


class HttpFetcher:
    def __init__(self, timeout: float = TIMEOUT_S):
        self.timeout = timeout

    def fetch(self, url: str) -> str:
        if not url.lower().startswith(("http://", "https://")):
            raise FetchError("not an http(s) URL")
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/pdf,*/*"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = resp.read(MAX_BYTES + 1)
                ctype = resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            raise FetchError(f"HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise FetchError(f"unreachable: {getattr(exc, 'reason', exc)}") from exc
        if len(data) > MAX_BYTES:
            raise FetchError("page too large")
        return bytes_to_text(data, ctype, url)

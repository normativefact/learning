#!/usr/bin/env python3
"""Convert a PDF into page-anchored, citable Markdown for LearningVault/sources/.

Each extracted page is wrapped with a deterministic heading (`## Page N`) and
HTML comment (`<!-- page:N -->`) so study-scout can cite exact file + page/line
ranges without guessing inside binary PDFs.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES_DIR = ROOT / "LearningVault" / "sources"


def parse_page_spec(spec: str, total_pages: int) -> list[int]:
    """Parse 1-based page ranges like '1-5,8,10-12' into sorted unique page numbers."""
    if total_pages <= 0:
        return []
    pages: set[int] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            pieces = token.split("-", 1)
            start = int(pieces[0].strip())
            end = int(pieces[1].strip())
            if start > end:
                raise ValueError(f"invalid page range {token!r}: start > end")
            for p in range(start, end + 1):
                if not (1 <= p <= total_pages):
                    raise ValueError(f"page {p} out of bounds (1..{total_pages})")
                pages.add(p)
        else:
            p = int(token)
            if not (1 <= p <= total_pages):
                raise ValueError(f"page {p} out of bounds (1..{total_pages})")
            pages.add(p)
    return sorted(pages)


def clean_page_text(text: str, *, keep_raw: bool = False) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    if keep_raw:
        return text.strip()
    # Join soft hyphenations broken across lines (word-\ncontinuation -> wordcontinuation).
    text = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", text)
    # Trim trailing whitespace on every line and collapse 3+ blank lines.
    lines = [line.rstrip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", name.strip()).strip("-").lower()
    return slug or "document"


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".tmp-{path.name}-{os.getpid()}"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def ingest_pdf(
    pdf_path: Path,
    *,
    out_path: Path | None = None,
    pages_spec: str | None = None,
    title: str | None = None,
    keep_raw: bool = False,
) -> dict[str, Any]:
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    reader = PdfReader(str(pdf_path))
    total_pages = len(reader.pages)
    if pages_spec:
        page_nums = parse_page_spec(pages_spec, total_pages)
    else:
        page_nums = list(range(1, total_pages + 1))

    meta_title = None
    if reader.metadata and getattr(reader.metadata, "title", None):
        candidate = str(reader.metadata.title).strip()
        if candidate:
            meta_title = candidate
    doc_title = title or meta_title or pdf_path.stem

    target = out_path or (DEFAULT_SOURCES_DIR / f"{_slugify(pdf_path.stem)}.md")
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        rel_pdf = str(pdf_path.resolve().relative_to((ROOT / "LearningVault").resolve()))
    except ValueError:
        rel_pdf = str(pdf_path)

    page_range_label = pages_spec or (f"1-{total_pages}" if total_pages else "none")
    chunks = [
        "---\n",
        f'title: "{doc_title.replace(chr(34), chr(39))}"\n',
        f'source_pdf: "{rel_pdf}"\n',
        f"total_pages: {total_pages}\n",
        f'extracted_pages: "{page_range_label}"\n',
        f'generated_at: "{generated_at}"\n',
        "---\n\n",
        f"# {doc_title}\n\n",
        f"_Extracted from `{rel_pdf}` ({len(page_nums)} of {total_pages} pages)._\n\n",
    ]

    empty_pages = 0
    for pno in page_nums:
        raw = reader.pages[pno - 1].extract_text() or ""
        body = clean_page_text(raw, keep_raw=keep_raw)
        if not body:
            empty_pages += 1
            body = "_[no extractable text on this page]_"
        chunks.append(f"## Page {pno}\n<!-- page:{pno} -->\n\n{body}\n\n")

    markdown = "".join(chunks)
    _atomic_write(target, markdown)
    return {
        "pdf": str(pdf_path),
        "out": str(target),
        "title": doc_title,
        "total_pages": total_pages,
        "pages_extracted": len(page_nums),
        "empty_pages": empty_pages,
        "lines": markdown.count("\n"),
        "chars": len(markdown),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert a PDF into page-anchored Markdown for sources/")
    parser.add_argument("pdf", type=Path, help="Path to the input PDF file")
    parser.add_argument("--out", type=Path, help="Output Markdown path (default: LearningVault/sources/<slug>.md)")
    parser.add_argument("--pages", help="1-based page selection, e.g. '1-20' or '1,3,5-8'")
    parser.add_argument("--title", help="Override document title")
    parser.add_argument("--keep-raw", action="store_true", help="Skip soft-hyphenation and blank-line cleanup")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = ingest_pdf(
            args.pdf,
            out_path=args.out,
            pages_spec=args.pages,
            title=args.title,
            keep_raw=args.keep_raw,
        )
        print(json.dumps(summary, indent=2))
        return 0
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(json.dumps({"error": str(exc), "code": type(exc).__name__}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

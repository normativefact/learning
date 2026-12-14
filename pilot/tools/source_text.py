"""Deterministic text basis for the Pilot 0 source PDF.

The extraction basis is fixed so every provenance `char_interval` is
reproducible: pages are concatenated in order with a single newline between
pages, using exactly

    "\\n".join(page.extract_text() or "" for page in reader.pages)

Run with `uv run python pilot/tools/source_text.py --stats PATH` to inspect
length/page count, or `--locate "QUOTE" PATH` to print the [start, end)
character interval of the first exact occurrence. `--show START END PATH`
prints the slice for checking a quote without writing book text into the repo.

cf. pilot/vault/knowledge/conditional-probability-slice.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pypdf import PdfReader

DEFAULT_PDF = Path(
    "/home/normativefact/pdfs/books/math/"
    "Probability_Book_Excerpt_BlitzsteinHwang ch 1-2.pdf"
)


def extract_text(pdf_path: str | Path = DEFAULT_PDF) -> str:
    reader = PdfReader(str(pdf_path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def locate(text: str, quote: str, start: int = 0) -> tuple[int, int] | None:
    """Return the first [start, end) interval of the exact quote, or None."""
    index = text.find(quote, start)
    if index < 0:
        return None
    return (index, index + len(quote))


def locate_all(text: str, quote: str) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    start = 0
    while True:
        found = locate(text, quote, start)
        if found is None:
            return out
        out.append(found)
        start = found[0] + 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", nargs="?", default=str(DEFAULT_PDF))
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--locate", metavar="QUOTE")
    parser.add_argument("--show", nargs=2, type=int, metavar=("START", "END"))
    args = parser.parse_args(argv)
    text = extract_text(args.pdf)
    if args.stats:
        reader_pages = len(PdfReader(str(args.pdf)).pages)
        print(f"pages={reader_pages} chars={len(text)}")
        return 0
    if args.locate is not None:
        found = locate_all(text, args.locate)
        if not found:
            print("not found", file=sys.stderr)
            return 1
        for start, end in found:
            print(f"[{start}, {end})")
        return 0
    if args.show:
        start, end = args.show
        sys.stdout.write(text[start:end] + "\n")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

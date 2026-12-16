"""Tests for scripts/ingest_pdf.py using minimal synthetic PDFs."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pypdf = pytest.importorskip("pypdf")
from pypdf import PdfWriter  # noqa: E402
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
INGEST = SCRIPTS / "ingest_pdf.py"

sys.path.insert(0, str(SCRIPTS))
from ingest_pdf import clean_page_text, parse_page_spec  # noqa: E402


def _make_text_pdf(path: Path, page_texts: list[str], title: str | None = None) -> None:
    """Create a minimal valid multi-page PDF with real extractable text."""
    writer = PdfWriter()
    for text in page_texts:
        page = writer.add_blank_page(width=612, height=792)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        lines = text.splitlines() or [""]
        ops = ["BT", "/F1 12 Tf", "72 720 Td"]
        for idx, line in enumerate(lines):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if idx > 0:
                ops.append("0 -16 Td")
            ops.append(f"({escaped}) Tj")
        ops.append("ET")
        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if title:
        writer.add_metadata({"/Title": title})
    with path.open("wb") as fh:
        writer.write(fh)


def test_parse_page_spec_and_clean_text():
    assert parse_page_spec("1-3, 5, 2", 6) == [1, 2, 3, 5]
    assert clean_page_text("prob-\nability\r\n\r\n\r\nnext line   ") == "probability\n\nnext line"
    assert clean_page_text("prob-\nability", keep_raw=True) == "prob-\nability"

    with pytest.raises(ValueError, match="out of bounds"):
        parse_page_spec("7", 6)
    with pytest.raises(ValueError, match="start > end"):
        parse_page_spec("5-2", 6)


def test_ingest_pdf_cli_full_and_page_subset(tmp_path):
    pdf = tmp_path / "sample-book.pdf"
    _make_text_pdf(
        pdf,
        [
            "Chapter 1: Probability",
            "Conditional proba-\nbility and Bayes rule.",
            "Chapter 2: Random Variables",
        ],
        title="Intro Probability",
    )

    out_full = tmp_path / "full.md"
    res = subprocess.run(
        [sys.executable, str(INGEST), str(pdf), "--out", str(out_full)],
        text=True,
        capture_output=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    summary = json.loads(res.stdout)
    assert summary["title"] == "Intro Probability"
    assert summary["total_pages"] == 3
    assert summary["pages_extracted"] == 3

    md = out_full.read_text(encoding="utf-8")
    assert 'title: "Intro Probability"' in md
    assert "## Page 1\n<!-- page:1 -->" in md
    assert "Chapter 1: Probability" in md
    assert "Conditional probability and Bayes rule." in md
    assert "## Page 3\n<!-- page:3 -->" in md

    # Subset with --pages and --title override.
    out_sub = tmp_path / "sub.md"
    res2 = subprocess.run(
        [sys.executable, str(INGEST), str(pdf), "--out", str(out_sub), "--pages", "1,3", "--title", "Custom"],
        text=True,
        capture_output=True,
        check=False,
    )
    assert res2.returncode == 0, res2.stderr
    assert json.loads(res2.stdout)["pages_extracted"] == 2
    sub_md = out_sub.read_text(encoding="utf-8")
    assert "# Custom" in sub_md
    assert "<!-- page:1 -->" in sub_md
    assert "<!-- page:2 -->" not in sub_md
    assert "<!-- page:3 -->" in sub_md

    # Missing file fails cleanly with JSON error.
    bad = subprocess.run(
        [sys.executable, str(INGEST), str(tmp_path / "missing.pdf")],
        text=True,
        capture_output=True,
        check=False,
    )
    assert bad.returncode == 1
    assert json.loads(bad.stderr)["code"] == "FileNotFoundError"

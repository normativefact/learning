#!/usr/bin/env python3
"""Collapse all but the newest activity section of a session note into Obsidian callouts.

Preserves red/orange/green grade status on collapsed callouts (`[!danger] 🔴`,
`[!warning] 🟠`, `[!success] 🟢`) and also upgrades any previously collapsed
neutral `[!note]-` blocks that contain a nested grade callout.

Usage (from the vault root):
    uv run --project .. python ../scripts/tidy_note.py [sessions/<note>.md]

With no path, uses the most recently modified note in sessions/. The newest
activity section stays open (including any `## ` subheadings inside it).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ACTIVITY_HEADING_RE = re.compile(r"^## \d{2}:\d{2}\s*·")
CALLOUT_HEADER_RE = re.compile(r"^> \[!(?P<kind>[a-zA-Z]+)\](?P<fold>[+-]?)\s*(?P<title>.*)$")
GRADE_CALLOUT_RE = re.compile(r"^(?:>\s*)+\[!(?P<kind>success|warning|danger)\]")

BAND_EMOJI = {
    "success": "🟢",
    "warning": "🟠",
    "danger": "🔴",
}


def _detect_grade_band(lines: list[str]) -> tuple[str, str]:
    """Return the last grade callout (kind, emoji) found in lines, or ('note', '')."""
    found = ("note", "")
    for line in lines:
        m = GRADE_CALLOUT_RE.match(line.strip())
        if m:
            kind = m.group("kind")
            found = (kind, BAND_EMOJI[kind])
    return found


def _format_callout_header(kind: str, emoji: str, title: str, *, fold: str = "-") -> str:
    clean_title = title.strip()
    if emoji:
        # Strip any leading status emoji before re-attaching the canonical one.
        for em in BAND_EMOJI.values():
            if clean_title.startswith(em):
                clean_title = clean_title[len(em) :].lstrip()
        return f"> [!{kind}]{fold} {emoji} {clean_title}"
    return f"> [!{kind}]{fold} {clean_title}"


def _upgrade_existing_callouts(lines: list[str]) -> tuple[list[str], int]:
    """Upgrade already-collapsed `> [!note]-` blocks that contain a nested grade callout."""
    out = list(lines)
    upgraded = 0
    i = 0
    while i < len(out):
        m = CALLOUT_HEADER_RE.match(out[i])
        if m and m.group("kind").lower() == "note" and m.group("fold") == "-":
            j = i + 1
            while j < len(out) and out[j].startswith(">"):
                j += 1
            kind, emoji = _detect_grade_band(out[i + 1 : j])
            if kind != "note":
                new_header = _format_callout_header(kind, emoji, m.group("title"), fold="-")
                if new_header != out[i]:
                    out[i] = new_header
                    upgraded += 1
            i = j
        else:
            i += 1
    return out, upgraded


def _find_activity_starts(lines: list[str]) -> list[int]:
    """Find top-level activity `## ` headings without splitting internal subheadings."""
    activity_starts: list[int] = []
    all_h2: list[int] = []
    for i, line in enumerate(lines):
        if not line.startswith("## "):
            continue
        all_h2.append(i)
        if ACTIVITY_HEADING_RE.match(line):
            activity_starts.append(i)
            continue
        # Also treat a `## ` heading immediately followed by `<!-- item:... -->` as an activity.
        k = i + 1
        while k < len(lines) and not lines[k].strip():
            k += 1
        if k < len(lines) and lines[k].lstrip().startswith("<!-- item:"):
            activity_starts.append(i)
    return activity_starts if activity_starts else all_h2


def collapse_prior_sections(text: str) -> tuple[str, int]:
    lines = text.splitlines()
    lines, upgraded = _upgrade_existing_callouts(lines)
    starts = _find_activity_starts(lines)

    if len(starts) <= 1:
        if upgraded == 0:
            return text, 0
        out = "\n".join(lines)
        if text.endswith("\n"):
            out += "\n"
        return out, upgraded

    preamble = lines[: starts[0]]
    sections: list[list[str]] = []
    for k, start in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(lines)
        sections.append(lines[start:end])

    collapsed_lines: list[str] = []
    collapsed = 0
    for section in sections[:-1]:
        title = section[0][3:].strip()
        block = section[1:]
        while block and not block[-1].strip():
            block.pop()
        if block and block[-1].strip() == "---":
            block.pop()
            while block and not block[-1].strip():
                block.pop()

        kind, emoji = _detect_grade_band(block)
        collapsed_lines.append(_format_callout_header(kind, emoji, title, fold="-"))
        for line in block:
            collapsed_lines.append(f"> {line}" if line.strip() else ">")
        collapsed_lines.append("")
        collapsed += 1

    new_lines = preamble + collapsed_lines + sections[-1]
    out = "\n".join(new_lines)
    if text.endswith("\n"):
        out += "\n"
    return out, collapsed + upgraded


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print(__doc__)
        return 2
    if argv:
        path = Path(argv[0])
    else:
        notes = sorted(Path("sessions").glob("*.md"), key=lambda p: p.stat().st_mtime)
        if not notes:
            print("no session notes in sessions/", file=sys.stderr)
            return 1
        path = notes[-1]

    if not path.exists():
        print(f"not found: {path}", file=sys.stderr)
        return 1

    old = path.read_text(encoding="utf-8")
    new, count = collapse_prior_sections(old)
    if count == 0:
        print(f"{path}: nothing to collapse; already focused")
        return 0
    path.write_text(new, encoding="utf-8")
    print(f"{path}: updated {count} prior section(s); newest section remains open")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

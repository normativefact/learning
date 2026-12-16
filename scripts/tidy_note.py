#!/usr/bin/env python3
"""Collapse all but the newest `## ` section of a session note into Obsidian callouts.

Usage (from the vault root):
    uv run --project .. python ../scripts/tidy_note.py [sessions/<note>.md]

With no path, uses the most recently modified note in sessions/. Existing
collapsed callouts are left alone. The newest expanded section stays open.
"""

from __future__ import annotations

import sys
from pathlib import Path


def collapse_prior_sections(text: str) -> tuple[str, int]:
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    if len(starts) <= 1:
        return text, 0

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

        collapsed_lines.append(f"> [!note]- {title}")
        for line in block:
            collapsed_lines.append(f"> {line}" if line.strip() else ">")
        collapsed_lines.append("")
        collapsed += 1

    new_lines = preamble + collapsed_lines + sections[-1]
    out = "\n".join(new_lines)
    if text.endswith("\n"):
        out += "\n"
    return out, collapsed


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
    print(f"{path}: collapsed {count} prior section(s); newest section remains open")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

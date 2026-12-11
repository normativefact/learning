"""Parse a model reply made of `Label: value` fields (the KEY and the grade).

Labels match case-insensitively and tolerate bullets, headings and **bold**.
A value runs to the next label, so Reference solution and Feedback can span lines.
If a label appears twice, the last one is the field and the earlier one stays
in the text before it (a solution that itself says "Final answer: 3").
"""

from __future__ import annotations

import re
from textwrap import dedent


def parse_fields(text: str, labels: list[str]) -> dict[str, str]:
    alt = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    pat = re.compile(
        rf"^[ \t>]*(?:[-*•+][ \t]+|\#{{1,6}}[ \t]*)?(?:\*\*|__)?({alt})(?:\*\*|__)?"
        rf"(?:[ \t]*[:：][ \t]*(?:\*\*|__)?[ \t]*(.*)|[ \t]*)$",
        re.IGNORECASE,
    )
    hits: list[tuple[int, str, str]] = []  # (line index, canonical label, first-line value)
    lines = text.splitlines()
    canon = {label.lower(): label for label in labels}
    for i, line in enumerate(lines):
        m = pat.match(line)
        if m:
            hits.append((i, canon[m.group(1).lower()], (m.group(2) or "").strip()))
    last = {label: i for i, label, _ in hits}
    keep = [(i, label, first) for i, label, first in hits if last[label] == i]
    fields: dict[str, str] = {}
    for n, (i, label, first) in enumerate(keep):
        end = keep[n + 1][0] if n + 1 < len(keep) else len(lines)
        rest = dedent("\n".join(lines[i + 1:end]))
        body = (first + "\n" + rest).strip()
        if body:
            fields[label] = body
    return fields

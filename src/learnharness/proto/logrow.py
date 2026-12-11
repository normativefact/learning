"""The sheet's Log tab row, split into pasteable chunks.

COLUMNS is the one place that knows the sheet layout. Computed columns are never
written: the row is cut into runs of the other columns, each with its start
letter. If the sheet moves all computed columns to the end, editing COMPUTED
(and COLUMNS) alone yields a single chunk.
"""

from __future__ import annotations

COLUMNS = ["Date", "Topic", "Activity", "Fade", "Score", "Hints", "Effective score", "Minutes", "Question type",
           "SOLO", "Transfer", "Rubric tier", "Tangent min", "Grade fair?", "Friction"]
COMPUTED = frozenset({"Effective score"})


def _letter(index: int) -> str:
    s = ""
    index += 1
    while index:
        index, r = divmod(index - 1, 26)
        s = chr(65 + r) + s
    return s


def chunks(values: dict[str, object]) -> list[tuple[str, str]]:
    """[(start column letter, tab-separated text)] for the non-computed runs."""
    out: list[tuple[str, list[str]]] = []
    prev_computed = True
    for i, col in enumerate(COLUMNS):
        if col in COMPUTED:
            prev_computed = True
            continue
        text = _clean(values.get(col, ""))
        if prev_computed:
            out.append((_letter(i), [text]))
        else:
            out[-1][1].append(text)
        prev_computed = False
    return [(letter, "\t".join(cells)) for letter, cells in out]


def _clean(value: object) -> str:
    return " ".join(str(value).split()) if value not in (None, "") else ""

"""Activity names: the engine's ActivityKind values, the protocol's labels, the sheet's labels."""

from __future__ import annotations

from learnharness.model.activities import UNGRADED_KINDS, ActivityKind
from learnharness.proto.errors import ProtoError


def parse_kind(text: str) -> ActivityKind:
    """Accept `worked_example`, `worked-example`, `Worked example`, in any case."""
    norm = text.strip().lower().replace("-", "_").replace(" ", "_")
    for kind in ActivityKind:
        if kind.value == norm:
            return kind
    names = ", ".join(k.value.replace("_", "-") for k in ActivityKind)
    raise ProtoError(f"unknown activity {text!r}. Use one of: {names}")


def sheet_label(kind: ActivityKind) -> str:
    """The Log tab's wording: Diagnostic, Pretest, Productive failure, Worked example, ..."""
    return kind.value.replace("_", " ").capitalize()


def is_graded(kind: ActivityKind) -> bool:
    return kind not in UNGRADED_KINDS

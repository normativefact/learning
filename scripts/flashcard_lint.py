#!/usr/bin/env python3
"""Deterministic quality linter for atomic Anki flashcards.

Catches common LLM flashcard failure modes before cards reach Postgres or Anki:
  - deictic_reference: context-leaking phrases ("used here", "shown above", "this atom")
  - unwrapped_math: raw ASCII/LaTeX math tokens outside $...$ / $$...$$ / \\(...\\)
  - non_atomic_front: multi-part prompts, compound asks, or relational "why" essays
  - non_atomic_back: too many bullet items on one card
  - back_not_scannable: long unformatted prose walls instead of crisp answer + short bullets
  - front_too_long / empty_field: structural sanity checks

CLI usage:
  uv run python scripts/flashcard_lint.py --front "Front..." --back "Back..."
  uv run python scripts/flashcard_lint.py --json @- <<'JSON'
  [{"id": "anki-1", "front": "...", "back": "..."}]
  JSON
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# Strip properly delimited math and inline code before prose-level checks.
_DELIMITED_RE = re.compile(
    r"```.*?```|\$\$.*?\$\$|\\\[.*?\\\]|(?<!\\)\$[^$\n]+?(?<!\\)\$|\\\(.*?\\\)|`[^`\n]+`",
    flags=re.DOTALL,
)

# 1. Deictic / context-dependent wording in fronts.
_DEICTIC_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\b(?:used|defined|shown|given|introduced|discussed|written|derived)\s+here\b", re.IGNORECASE),
        "deictic phrase ('... here') — name the exact model/convention explicitly",
    ),
    (
        re.compile(r"\bhere\s*[:?,]", re.IGNORECASE),
        "deictic 'here' — replace with explicit self-contained context",
    ),
    (
        re.compile(
            r"\b(?:as\s+)?(?:shown|given|defined|derived|seen|listed|mentioned)\s+(?:above|below|earlier|previously)\b",
            re.IGNORECASE,
        ),
        "deictic reference ('above'/'earlier') — card must stand alone",
    ),
    (
        re.compile(
            r"\b(?:in\s+)?(?:this|the\s+current|the\s+previous)\s+(?:atom|lesson|section|worked\s+example|session|note|problem|check|chapter|module)\b",
            re.IGNORECASE,
        ),
        "context-dependent reference to 'this lesson/atom/example' — make the front self-contained",
    ),
    (
        re.compile(
            r"\b(?:our|the\s+above|the\s+previous)\s+(?:convention|formula|equation|example|setup|diagram|model|table)\b",
            re.IGNORECASE,
        ),
        "context-dependent phrase ('our convention' / 'the above formula') — name it explicitly",
    ),
]

# 2. Unwrapped math notation outside $...$ / $$...$$ / \(...\) / `...`.
_UNWRAPPED_MATH_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(?<![A-Za-z0-9_\\])[A-Za-z][A-Za-z0-9]*_(?:\{[^}]+\}|[A-Za-z0-9]+)\b"),
        "unwrapped subscript token (wrap math in $...$)",
    ),
    (
        re.compile(r"[A-Za-z0-9\])]\^(?:\{[^}]+\}|-?[0-9A-Za-z]+)"),
        "unwrapped superscript token (wrap math in $...$)",
    ),
    (
        re.compile(
            r"\\(?:frac|dfrac|mathbf|mathrm|operatorname|tilde|hat|vec|times|cdot|cos|sin|tan|arctan|"
            r"theta|alpha|beta|gamma|lambda|sigma|pi|sim|mid|begin|end|left|right|sqrt|perp|neq|ne|le|ge|top|in|mathbb)\b"
        ),
        "raw LaTeX command outside math delimiters (wrap in $...$ or $$...$$)",
    ),
    (
        re.compile(r"(?:!=|<=|>=|\[[A-Z]\s*\|\s*[a-z]\])"),
        "raw ASCII math operator/block outside $...$ (use LaTeX e.g. $\\neq$, $\\le$, $[R \\mid t]$)",
    ),
]

# 3. Non-atomic / compound / relational-essay front patterns.
_NON_ATOMIC_FRONT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\band\s+(?:state|name|give|explain|distinguish|describe|list|identify|write|compute|compare|specify|indicate)\b",
            re.IGNORECASE,
        ),
        "compound prompt ('... and state/name/give/explain ...') — split into separate 1-fact cards",
    ),
    (
        re.compile(
            r"\band\s+(?:what|where|why|how|which|when)\s+(?:is|are|does|do|can|would|happens)\b",
            re.IGNORECASE,
        ),
        "compound double-question ('... and what/where/why/how ...') — split into separate 1-fact cards",
    ),
    (
        re.compile(r"\band\s+its\s+inverse\b", re.IGNORECASE),
        "asks for both a form and its inverse on one card — split into two cards",
    ),
    (
        re.compile(
            r"\b(?:name|give|state|list)\s+(?:the\s+)?(?:role\s+and\s+units\s+of\s+each|each\s+entry|all\s+entries)\b",
            re.IGNORECASE,
        ),
        "multi-entry enumeration on one card — split each symbol/entry into its own card",
    ),
    (
        re.compile(
            r"\bwhat\s+(?:two|three|four|five|\d+)\s+(?:conditions|identities|properties|things|factors|ways|entries|components|equations|rules)\b",
            re.IGNORECASE,
        ),
        "asks for multiple facts at once — split into separate atomic cards",
    ),
    (
        re.compile(
            r"\b(?:shape,\s*role,\s*and\s+units|role,\s*shape,\s*and\s+units|meaning,\s*role,\s*and\s+units)\b",
            re.IGNORECASE,
        ),
        "bundles shape + role + units onto one card — split into separate atomic cards",
    ),
    (
        re.compile(r"(?:^|[.!?]\s+|,\s*)why\s+(?:does|do|is|are|can|cannot|can't)\b", re.IGNORECASE),
        "conceptual 'why' question belongs in a Postgres relational check, not an atomic Anki card",
    ),
    (
        re.compile(r"\bdistinguish\b", re.IGNORECASE),
        "comparison/distinction belongs in a Postgres relational check, not a 5-second Anki card",
    ),
]

_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")


def _strip_delimited(text: str) -> str:
    return _DELIMITED_RE.sub(" ", text)


def lint_flashcard(front: str, back: str) -> dict[str, Any]:
    """Lint a single flashcard's front and back Markdown.

    Returns ``{"ok": bool, "errors": [...], "warnings": [...]}`` where each issue
    is ``{"code": str, "field": "front"|"back", "message": str, "match": str|None}``.
    """
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    front_clean = (front or "").strip()
    back_clean = (back or "").strip()

    if not front_clean:
        errors.append({"code": "empty_field", "field": "front", "message": "front is empty", "match": None})
    if not back_clean:
        errors.append({"code": "empty_field", "field": "back", "message": "back is empty", "match": None})
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings}

    front_prose = _strip_delimited(front_clean)
    back_prose = _strip_delimited(back_clean)

    # 1. Deictics in front
    for pat, msg in _DEICTIC_PATTERNS:
        m = pat.search(front_prose)
        if m:
            errors.append({"code": "deictic_reference", "field": "front", "message": msg, "match": m.group(0)})

    # 2. Unwrapped math in front and back
    for field_name, prose in (("front", front_prose), ("back", back_prose)):
        for pat, msg in _UNWRAPPED_MATH_PATTERNS:
            m = pat.search(prose)
            if m:
                errors.append({"code": "unwrapped_math", "field": field_name, "message": msg, "match": m.group(0)})

    # 3. Non-atomic front checks
    if front_prose.count("?") > 1:
        errors.append(
            {
                "code": "non_atomic_front",
                "field": "front",
                "message": "multiple questions ('?') in one front — split into separate cards",
                "match": None,
            }
        )
    for pat, msg in _NON_ATOMIC_FRONT_PATTERNS:
        m = pat.search(front_prose)
        if m:
            errors.append({"code": "non_atomic_front", "field": "front", "message": msg, "match": m.group(0)})

    # 4. Front length check (measure prose without LaTeX overhead)
    front_prose_len = len(re.sub(r"\s+", " ", front_prose).strip())
    if front_prose_len > 300:
        errors.append(
            {
                "code": "front_too_long",
                "field": "front",
                "message": f"front prose is too long ({front_prose_len} chars > 300) — tighten for 5-second recall",
                "match": None,
            }
        )
    elif front_prose_len > 220:
        warnings.append(
            {
                "code": "front_too_long",
                "field": "front",
                "message": f"front prose is long ({front_prose_len} chars > 220) — consider tightening",
                "match": None,
            }
        )

    # 5. Back scannability and atomicity
    back_lines = [ln for ln in back_clean.splitlines() if ln.strip()]
    bullet_lines = [ln for ln in back_lines if _BULLET_LINE_RE.match(ln)]
    if len(bullet_lines) > 5:
        errors.append(
            {
                "code": "non_atomic_back",
                "field": "back",
                "message": f"back has {len(bullet_lines)} bullet items (> 5) — split into separate atomic cards",
                "match": None,
            }
        )

    # Long single-paragraph prose block (exclude pure display-math lines)
    for ln in back_lines:
        stripped = ln.strip()
        if stripped.startswith("$$") and stripped.endswith("$$"):
            continue
        prose_len = len(re.sub(r"\s+", " ", _strip_delimited(stripped)).strip())
        if prose_len > 260 and not _BULLET_LINE_RE.match(ln):
            errors.append(
                {
                    "code": "back_not_scannable",
                    "field": "back",
                    "message": f"dense unformatted prose paragraph ({prose_len} chars) — lead with the crisp answer + short bullet points",
                    "match": stripped[:60],
                }
            )
            break
        if prose_len > 180 and not _BULLET_LINE_RE.match(ln):
            warnings.append(
                {
                    "code": "back_not_scannable",
                    "field": "back",
                    "message": f"long paragraph ({prose_len} chars) — consider breaking into a crisp answer + scannable bullets",
                    "match": stripped[:60],
                }
            )
            break

    return {"ok": len(errors) == 0, "errors": errors, "warnings": warnings}


def _read_arg(val: str) -> str:
    if val == "@-":
        return sys.stdin.read()
    if val.startswith("@"):
        return Path(val[1:]).read_text(encoding="utf-8")
    return val


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Lint atomic Anki flashcards before persisting or pushing.")
    p.add_argument("--front", help="Front markdown text, '@-' for stdin, or '@path'")
    p.add_argument("--back", help="Back markdown text, '@-' for stdin, or '@path'")
    p.add_argument(
        "--json",
        dest="json_input",
        help="JSON card object or array of {id?, front, back} objects (inline, '@-' for stdin, or '@path')",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.json_input is not None:
            raw = json.loads(_read_arg(args.json_input))
            cards = raw if isinstance(raw, list) else [raw]
            results = []
            all_ok = True
            for idx, card in enumerate(cards):
                if not isinstance(card, dict):
                    raise ValueError(f"card[{idx}] must be a JSON object with 'front' and 'back'")
                res = lint_flashcard(str(card.get("front", "")), str(card.get("back", "")))
                if not res["ok"]:
                    all_ok = False
                entry: dict[str, Any] = {"index": idx, **res}
                if "id" in card:
                    entry["id"] = card["id"]
                results.append(entry)
            out = {"ok": all_ok, "checked": len(results), "failed": sum(1 for r in results if not r["ok"]), "results": results}
            print(json.dumps(out, indent=2))
            return 0 if all_ok else 1

        if args.front is None or args.back is None:
            raise ValueError("provide either --front and --back, or --json")
        if args.front == "@-" and args.back == "@-":
            raise ValueError("cannot read both --front and --back from stdin; use --json @-")
        res = lint_flashcard(_read_arg(args.front), _read_arg(args.back))
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1
    except Exception as exc:
        print(json.dumps({"error": str(exc), "code": type(exc).__name__}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

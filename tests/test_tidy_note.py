"""Unit tests for scripts/tidy_note.py."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from tidy_note import collapse_prior_sections  # noqa: E402


def test_preserves_green_orange_red_callout_colors_and_is_idempotent():
    note = (
        "# Session 2026-12-16 · demo\n\n"
        "## 09:00 · orientation · T1\n"
        "<!-- item:o-1 kind:orientation -->\n"
        "Overview text.\n\n"
        "## 09:05 · check · T1\n"
        "<!-- item:q-1 kind:check -->\n"
        "Question 1.\n\n"
        "> [!success] 🟢 Pass — Score 1.00 · correct\n"
        "> Nice work.\n\n"
        "## 09:10 · check · T2\n"
        "<!-- item:q-2 kind:check -->\n"
        "Question 2.\n\n"
        "> [!warning] 🟠 Need review — Score 0.75 · partial\n"
        "> Fix part 2.\n\n"
        "## 09:15 · check · T3\n"
        "<!-- item:q-3 kind:check -->\n"
        "Question 3.\n\n"
        "> [!danger] 🔴 Not yet — Score 0.20 · incorrect\n"
        "> Re-teach.\n\n"
        "## 09:20 · worked-example · T3\n"
        "<!-- item:we-3 kind:worked-example -->\n"
        "## Local mini-map\n"
        "Stays open inside newest activity.\n\n"
        "## What to notice\n"
        "Also stays open.\n"
    )

    tidied, count = collapse_prior_sections(note)
    assert count == 4
    assert "> [!note]- 09:00 · orientation · T1\n" in tidied
    assert "> [!success]- 🟢 09:05 · check · T1\n" in tidied
    assert "> [!warning]- 🟠 09:10 · check · T2\n" in tidied
    assert "> [!danger]- 🔴 09:15 · check · T3\n" in tidied
    # Latest activity and its internal ## subheadings remain uncollapsed.
    assert "\n## 09:20 · worked-example · T3\n" in tidied
    assert "\n## Local mini-map\n" in tidied
    assert "\n## What to notice\n" in tidied

    # Second run is a clean no-op (idempotent, no duplicated emojis).
    tidied2, count2 = collapse_prior_sections(tidied)
    assert count2 == 0
    assert tidied2 == tidied


def test_upgrades_previously_collapsed_neutral_note_callouts():
    legacy = (
        "# Session 2026-12-15 · meta-ethics\n\n"
        "> [!note]- 21:46 · check · T1 field frame\n"
        "> <!-- item:check-t1-001 kind:check -->\n"
        "> > [!success] Score 1.00 · correct\n"
        "> > Great.\n\n"
        "> [!note]- 04:58 · check · T4 arguments\n"
        "> <!-- item:q-4e8b2a6f kind:check -->\n"
        "> > [!warning] 🟠 Need review — Score 0.80\n"
        "> > Two gaps.\n\n"
        "## 08:44 · worked-example · T4\n"
        "Current open section.\n"
    )

    upgraded, count = collapse_prior_sections(legacy)
    assert count == 2
    assert "> [!success]- 🟢 21:46 · check · T1 field frame\n" in upgraded
    assert "> [!warning]- 🟠 04:58 · check · T4 arguments\n" in upgraded

    again, count2 = collapse_prior_sections(upgraded)
    assert count2 == 0
    assert again == upgraded

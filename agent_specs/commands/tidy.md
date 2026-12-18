---
description: Collapse all prior session-note sections so only the newest is open
---

Run the tidy workflow in `AGENTS.md`.

Find the current session note (the most recently modified `sessions/*.md`, or
the path given after `/tidy`). Run from the vault root:

`uv run --project .. python ../scripts/tidy_note.py <note-path>`

This converts every `##` section except the newest into collapsed Obsidian
callouts (`> [!note]- ...`), leaves the newest section open, and preserves all
content. Report the path and how many prior sections were collapsed; do not
change the note's substance or generate a new item.

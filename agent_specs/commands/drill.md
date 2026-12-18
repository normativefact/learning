---
description: Generate an interactive problem-first fluency drill (10–18 graduated micro-reps) for a barebones prerequisite or current atom
---

Run a **problem-first barebones fluency drill** for `$ARGUMENTS` (or the
rustiest prerequisite / active atom if no argument is given).

The goal is mechanical ease so working memory is free for conceptual ideas —
never refuse to go barebones, never rush past rusty fundamentals with a 5-line
refresher, and do **not** make drill problems annoyingly advanced.

1. Identify the exact barebones primitive or atom to drill (e.g.,
   `math:matrix-vector-3x3`, `math:3d-coordinates-vectors`, `math:trig`, or the
   current atom). If it is a prerequisite not yet in Postgres, upsert an
   operation-sized `model_only` external node (`--role agent concept-upsert
   math:<slug> --domain math --zoom 1 --external --status model_only`).
2. Author a **10–18 problem graduated `drill-set`** directly in the main tutor
   session (no hidden key or Postgres `items` row is needed, so skipping a
   subagent round-trip keeps drills instant; delegate to `study-writer` only if
   preparing a queued drill in the background), structured in three smooth tiers:
   - **Tier 1 · Barebones mechanics (Q1–Q6):** embarrassingly small integers
     (`2×2` or `3×1`), single operation, 10–20 seconds each. Build rhythm and
     remove friction.
   - **Tier 2 · Small twists (Q7–Q12):** negative signs, zero entries,
     row-vs-column awareness, simple reverse direction, or 1-symbol variable.
   - **Tier 3 · Bridge to the concept (Q13–Q16):** tiny concrete problems
     shaped directly like the upcoming domain idea so the conceptual
     breakthrough feels obvious.
   - Use fast, low-friction question types (`numeric`, `vector`, `choice`, or
     `self_check` for symbolic rules so the learner isn't fighting syntax).
   - Provide a crisp 1-line `hint` and 1–2 line `solution` on every item.
   - **Explicitly exempt from the novelty/anti-reskin rule** — repetition with
     gentle variation is the entire point.
3. Render the interactive HTML artifact via `../scripts/render_drill.py`:
   ```bash
   uv run --project .. python ../scripts/render_drill.py \
     --id <slug>-drill \
     --title "<concise title>" \
     --subtitle "<1-line framing>" \
     --concept <concept-id> \
     --spec @- <<'JSON'
   { "questions": [ ... ] }
   JSON
   ```
4. **Display the drill:**
   - **In T3 Code** (when `html_preview` and `html_render` MCP tools are
     available): call `html_preview(path=html_path)` to verify layout and get
     `contentHeight`, then call `html_render(path=html_path, title=...,
     height=max(contentHeight, 520))` so the interactive drill appears **inline
     in chat** (if `html_preview` fails due to missing host headless-browser
     libraries, call `html_render` directly with `height=520`).
   - **Outside T3 Code** (e.g. terminal/OpenCode): share the file path
     `/tmp/study-drills/<slug>-drill.html` to open in the browser (and offer
     a quick inline text fallback if preferred).
5. **Keep Postgres clean:** Do **not** insert 15 separate `items` rows for a
   drill set. Once the learner finishes and pastes their 1-line summary (or
   says they feel fluent), log **one** `self_report` event:
   - Fluent / ready → `study_db.py --role agent event-add self_report --concept <id> --rung <k> --status-band green --payload '{"drill_id":"...","summary":"..."}'`
   - Still shaky on specific items → explain only the missed ones cleanly, or
     run a tiny follow-up drill on that exact slip.
   - Optionally call `study-flashcards` afterwards if any recurring formula/rule
     from the drill belongs in `Study::Prerequisites::math`.

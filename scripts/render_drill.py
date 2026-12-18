#!/usr/bin/env python3
"""Render an interactive, self-contained HTML fluency drill artifact.

Turns a compact JSON list of 10–20 graduated micro-problems into a polished,
T3-Code-theme-compatible interactive HTML drill widget (Focus 1-by-1 mode with
jump pills + "Show all" toggle, KaTeX math, instant answer checking, progressive
hints/solutions, retry-missed, and a 1-line tutor summary).

Designed to be rendered inline in T3 Code via `html_preview` -> `html_render`
(no dev server needed) or opened directly in any browser.

Example usage (from LearningVault/):
    uv run --project .. python ../scripts/render_drill.py \
      --id linalg-matvec-drill \
      --title "Barebones Drill: Vectors, Dot Products & Matrix-Vector Multiply" \
      --concept math:matrix-vector-3x3 \
      --spec @- <<'JSON'
    {
      "questions": [
        {
          "tier": "1 · Mechanics",
          "type": "numeric",
          "prompt": "Compute the dot product $(2, 3) \\cdot (4, 1)$.",
          "answer": "11",
          "hint": "Multiply matching entries and add: $2\\cdot 4 + 3\\cdot 1$.",
          "solution": "$2\\cdot 4 + 3\\cdot 1 = 8 + 3 = 11$."
        }
      ]
    }
    JSON
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
DEFAULT_OUT_DIR = Path("/tmp/study-drills")
VALID_TYPES = {"numeric", "vector", "text", "choice", "self_check"}


def _read_arg(val: str) -> str:
    if val == "@-":
        return sys.stdin.read()
    if val.startswith("@"):
        return Path(val[1:]).read_text(encoding="utf-8")
    return val


def _normalize_spec(
    raw: Any,
    *,
    drill_id: str,
    title: str | None = None,
    subtitle: str | None = None,
    concept: str | None = None,
) -> dict[str, Any]:
    if isinstance(raw, list):
        spec: dict[str, Any] = {"questions": raw}
    elif isinstance(raw, dict):
        spec = dict(raw)
    else:
        raise ValueError("drill spec must be a JSON object with 'questions' or a JSON array of questions")

    raw_questions = spec.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise ValueError("drill spec must contain a non-empty 'questions' array")

    resolved_title = (title or spec.get("title") or drill_id).strip()
    resolved_subtitle = (subtitle if subtitle is not None else spec.get("subtitle") or "").strip()
    resolved_concept = (concept or spec.get("concept") or "").strip()

    questions: list[dict[str, Any]] = []
    tiers: list[str] = []
    for idx, q in enumerate(raw_questions):
        if not isinstance(q, dict):
            raise ValueError(f"questions[{idx}] must be a JSON object")
        prompt = q.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"questions[{idx}] missing non-empty 'prompt'")

        qtype = str(q.get("type") or ("choice" if q.get("choices") else "numeric")).strip().lower()
        if qtype not in VALID_TYPES:
            raise ValueError(f"questions[{idx}] invalid type {qtype!r}; expected one of {sorted(VALID_TYPES)}")

        tier = str(q.get("tier") or "Practice").strip()
        if tier not in tiers:
            tiers.append(tier)

        hint = str(q.get("hint") or "").strip()
        solution = str(q.get("solution") or "").strip()
        placeholder = str(q.get("placeholder") or "").strip()
        tag = str(q.get("tag") or "").strip()

        choices = q.get("choices")
        answer = q.get("answer")
        accept = q.get("accept")
        tolerance = float(q.get("tolerance", 1e-3))

        if qtype == "choice":
            if not isinstance(choices, list) or len(choices) < 2:
                raise ValueError(f"questions[{idx}] type 'choice' requires at least 2 'choices'")
            choices = [str(c) for c in choices]
            if isinstance(answer, int) and not isinstance(answer, bool):
                if not (0 <= answer < len(choices)):
                    raise ValueError(f"questions[{idx}] choice index {answer} out of range")
                answer_idx = answer
                answer_str = choices[answer_idx]
            elif isinstance(answer, str) and answer in choices:
                answer_idx = choices.index(answer)
                answer_str = answer
            else:
                raise ValueError(f"questions[{idx}] choice 'answer' must match an entry or valid 0-based index")
            accept_list = [answer_str]
        elif qtype == "self_check":
            answer_idx = None
            answer_str = str(answer).strip() if answer is not None else ""
            if not answer_str and not solution:
                raise ValueError(f"questions[{idx}] type 'self_check' requires 'answer' or 'solution'")
            accept_list = []
        else:
            answer_idx = None
            if answer is None or (isinstance(answer, str) and not answer.strip()):
                raise ValueError(f"questions[{idx}] type {qtype!r} requires a non-empty 'answer'")
            answer_str = str(answer).strip()
            if isinstance(accept, list):
                accept_list = [str(a).strip() for a in accept if str(a).strip()]
            elif accept is not None:
                accept_list = [str(accept).strip()]
            else:
                accept_list = []
            if answer_str not in accept_list:
                accept_list.insert(0, answer_str)

        questions.append(
            {
                "num": idx + 1,
                "tier": tier,
                "type": qtype,
                "prompt": prompt.strip(),
                "choices": choices if qtype == "choice" else None,
                "answer": answer_str,
                "answerIndex": answer_idx,
                "accept": accept_list,
                "tolerance": tolerance,
                "hint": hint,
                "solution": solution or answer_str,
                "placeholder": placeholder,
                "tag": tag,
            }
        )

    return {
        "id": drill_id,
        "title": resolved_title,
        "subtitle": resolved_subtitle,
        "concept": resolved_concept,
        "tiers": tiers,
        "questions": questions,
    }


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def build_drill_html(data: dict[str, Any]) -> str:
    title_esc = html_lib.escape(data["title"])
    payload_json = _safe_json_for_script(data)

    # Note: Follows T3 Code html_render rules strictly:
    # - No background color, border, outer card, or side padding on html/body/.drill-root
    # - No vh units or height:100% on html/body
    # - Uses T3 Code :root CSS variables with clean fallbacks for standalone browser use
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_esc}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous">
<style>
  *, *::before, *::after {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    font-family: var(--font-sans, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
    color: var(--foreground, #e6edf3);
    line-height: 1.5;
  }}
  .drill-root {{
    width: 100%;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .header-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }}
  .header-title-wrap {{
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }}
  .drill-title {{
    font-size: 15px;
    font-weight: 650;
    margin: 0;
    color: var(--foreground, #e6edf3);
  }}
  .drill-subtitle {{
    font-size: 12.5px;
    color: var(--muted-foreground, #8b949e);
    margin: 0;
  }}
  .controls-row {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .stat-pill {{
    font-size: 12px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 999px;
    background: var(--secondary, rgba(127, 127, 127, 0.16));
    color: var(--secondary-foreground, var(--foreground, #e6edf3));
    border: 1px solid var(--border, rgba(127, 127, 127, 0.25));
    font-variant-numeric: tabular-nums;
  }}
  .progress-track {{
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: var(--secondary, rgba(127, 127, 127, 0.18));
    overflow: hidden;
  }}
  .progress-fill {{
    height: 6px;
    width: 0%;
    border-radius: 999px;
    background: var(--success, #3fb950);
    transition: width 180ms ease;
  }}
  .pill-nav {{
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }}
  .q-pill {{
    min-width: 28px;
    height: 26px;
    padding: 0 7px;
    border-radius: var(--radius, 6px);
    border: 1px solid var(--border, rgba(127, 127, 127, 0.28));
    background: var(--card, rgba(127, 127, 127, 0.08));
    color: var(--muted-foreground, #8b949e);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    font-variant-numeric: tabular-nums;
    transition: border-color 120ms, background 120ms, color 120ms;
  }}
  .q-pill:hover {{
    border-color: var(--primary, #58a6ff);
    color: var(--foreground, #e6edf3);
  }}
  .q-pill.active {{
    border-color: var(--primary, #58a6ff);
    box-shadow: 0 0 0 1px var(--primary, #58a6ff);
    color: var(--foreground, #e6edf3);
  }}
  .q-pill.status-correct {{
    background: color-mix(in srgb, var(--success, #3fb950) 18%, transparent);
    border-color: var(--success, #3fb950);
    color: var(--success, #3fb950);
  }}
  .q-pill.status-missed {{
    background: var(--destructive-surface, rgba(248, 81, 73, 0.15));
    border-color: var(--destructive, #f85149);
    color: var(--destructive, #f85149);
  }}
  .q-pill.status-revealed {{
    background: var(--warning-surface, rgba(240, 180, 41, 0.16));
    border-color: var(--warning, #f0b429);
    color: var(--warning, #f0b429);
  }}
  .q-card {{
    background: var(--card, rgba(127, 127, 127, 0.07));
    border: 1px solid var(--border, rgba(127, 127, 127, 0.25));
    border-radius: var(--radius, 10px);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .q-meta {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .tier-badge {{
    font-size: 11.5px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--accent-surface, rgba(88, 166, 255, 0.14));
    color: var(--primary, #58a6ff);
    border: 1px solid color-mix(in srgb, var(--primary, #58a6ff) 30%, transparent);
  }}
  .q-num-label {{
    font-size: 12px;
    color: var(--muted-foreground, #8b949e);
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }}
  .q-prompt {{
    font-size: 15px;
    color: var(--card-foreground, var(--foreground, #e6edf3));
    line-height: 1.55;
  }}
  .input-row {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    align-items: stretch;
  }}
  .answer-input {{
    flex: 1 1 200px;
    min-height: 36px;
    padding: 7px 11px;
    border-radius: var(--radius, 7px);
    border: 1px solid var(--border, rgba(127, 127, 127, 0.32));
    background: var(--background, rgba(0, 0, 0, 0.2));
    color: var(--foreground, #e6edf3);
    font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
    font-size: 13.5px;
    outline: none;
  }}
  .answer-input:focus {{
    border-color: var(--ring, var(--primary, #58a6ff));
    box-shadow: 0 0 0 2px color-mix(in srgb, var(--ring, var(--primary, #58a6ff)) 28%, transparent);
  }}
  .choices-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 8px;
  }}
  .choice-btn {{
    text-align: left;
    padding: 9px 12px;
    border-radius: var(--radius, 7px);
    border: 1px solid var(--border, rgba(127, 127, 127, 0.3));
    background: var(--secondary, rgba(127, 127, 127, 0.1));
    color: var(--foreground, #e6edf3);
    font-size: 13.5px;
    cursor: pointer;
    transition: border-color 120ms, background 120ms;
  }}
  .choice-btn:hover {{
    border-color: var(--primary, #58a6ff);
  }}
  .choice-btn.selected-correct {{
    border-color: var(--success, #3fb950);
    background: color-mix(in srgb, var(--success, #3fb950) 16%, transparent);
  }}
  .choice-btn.selected-wrong {{
    border-color: var(--destructive, #f85149);
    background: var(--destructive-surface, rgba(248, 81, 73, 0.16));
  }}
  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    height: 34px;
    padding: 0 12px;
    border-radius: var(--radius, 7px);
    border: 1px solid var(--border, rgba(127, 127, 127, 0.3));
    background: var(--secondary, rgba(127, 127, 127, 0.14));
    color: var(--secondary-foreground, var(--foreground, #e6edf3));
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
  }}
  .btn:hover {{
    border-color: var(--primary, #58a6ff);
  }}
  .btn:disabled {{
    opacity: 0.45;
    cursor: not-allowed;
  }}
  .btn-primary {{
    background: var(--primary, #58a6ff);
    border-color: var(--primary, #58a6ff);
    color: var(--primary-foreground, #0d1117);
  }}
  .btn-primary:hover {{
    filter: brightness(1.07);
  }}
  .btn-success {{
    background: color-mix(in srgb, var(--success, #3fb950) 18%, transparent);
    border-color: var(--success, #3fb950);
    color: var(--success, #3fb950);
  }}
  .btn-danger {{
    background: var(--destructive-surface, rgba(248, 81, 73, 0.15));
    border-color: var(--destructive, #f85149);
    color: var(--destructive, #f85149);
  }}
  .btn-sm {{
    height: 28px;
    padding: 0 9px;
    font-size: 12px;
  }}
  .action-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .action-group {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .feedback-box {{
    padding: 10px 12px;
    border-radius: var(--radius, 7px);
    font-size: 13px;
    border: 1px solid var(--border, rgba(127, 127, 127, 0.25));
    background: var(--secondary, rgba(127, 127, 127, 0.1));
    display: none;
  }}
  .feedback-box.visible {{ display: block; }}
  .feedback-box.kind-correct {{
    border-color: var(--success, #3fb950);
    background: color-mix(in srgb, var(--success, #3fb950) 12%, transparent);
  }}
  .feedback-box.kind-wrong {{
    border-color: var(--destructive, #f85149);
    background: var(--destructive-surface, rgba(248, 81, 73, 0.13));
  }}
  .feedback-box.kind-hint {{
    border-color: var(--info, var(--primary, #58a6ff));
    background: var(--accent-surface, rgba(88, 166, 255, 0.11));
  }}
  .feedback-box.kind-reveal {{
    border-color: var(--warning, #f0b429);
    background: var(--warning-surface, rgba(240, 180, 41, 0.13));
  }}
  .feedback-label {{
    font-weight: 700;
    margin-right: 6px;
  }}
  .summary-box {{
    background: var(--card, rgba(127, 127, 127, 0.07));
    border: 1px solid var(--border, rgba(127, 127, 127, 0.25));
    border-radius: var(--radius, 10px);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .summary-top {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}
  .summary-line {{
    width: 100%;
    padding: 7px 10px;
    border-radius: var(--radius, 6px);
    border: 1px solid var(--border, rgba(127, 127, 127, 0.28));
    background: var(--code-background, rgba(0, 0, 0, 0.22));
    color: var(--foreground, #e6edf3);
    font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
    font-size: 12px;
  }}
  .list-stack {{
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .hidden {{ display: none !important; }}
  .katex {{ font-size: 1.05em; }}
</style>
</head>
<body>
<div class="drill-root" id="drill-root">
  <div class="header-row">
    <div class="header-title-wrap">
      <h1 class="drill-title" id="drill-title"></h1>
      <p class="drill-subtitle" id="drill-subtitle"></p>
    </div>
    <div class="controls-row">
      <span class="stat-pill" id="stat-pill">0 / 0</span>
      <button type="button" class="btn btn-sm" id="btn-retry-missed" style="display:none;">Retry missed</button>
      <button type="button" class="btn btn-sm" id="btn-toggle-view">Show all</button>
    </div>
  </div>

  <div class="progress-track"><div class="progress-fill" id="progress-fill"></div></div>
  <div class="pill-nav" id="pill-nav"></div>
  <div id="question-container"></div>

  <div class="summary-box" id="summary-box">
    <div class="summary-top">
      <span class="q-num-label" id="summary-heading">Tutor summary (paste in chat when done)</span>
      <div class="action-group">
        <button type="button" class="btn btn-sm" id="btn-copy-summary">Copy summary</button>
      </div>
    </div>
    <input type="text" readonly class="summary-line" id="summary-line" aria-label="Drill summary for tutor">
  </div>
</div>

<script id="drill-data" type="application/json">{payload_json}</script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" crossorigin="anonymous" onload="window.__renderMathNow && window.__renderMathNow()"></script>
<script>
(function() {{
  const DATA = JSON.parse(document.getElementById("drill-data").textContent);
  const questions = DATA.questions;

  const state = {{
    view: "focus", // "focus" | "all"
    current: 0,
    onlyMissed: false,
    items: questions.map(() => ({{
      status: "unanswered", // "unanswered" | "correct" | "missed" | "revealed"
      attempts: 0,
      firstTryCorrect: false,
      hintShown: false,
      solutionShown: false,
      userValue: "",
      selectedChoice: null,
      feedbackKind: "",
      feedbackTitle: "",
      feedbackBody: ""
    }}))
  }};

  const elTitle = document.getElementById("drill-title");
  const elSubtitle = document.getElementById("drill-subtitle");
  const elStat = document.getElementById("stat-pill");
  const elFill = document.getElementById("progress-fill");
  const elPills = document.getElementById("pill-nav");
  const elContainer = document.getElementById("question-container");
  const elToggle = document.getElementById("btn-toggle-view");
  const elRetry = document.getElementById("btn-retry-missed");
  const elSummaryLine = document.getElementById("summary-line");
  const elCopyBtn = document.getElementById("btn-copy-summary");

  elTitle.textContent = DATA.title;
  const subParts = [];
  if (DATA.subtitle) subParts.push(DATA.subtitle);
  if (DATA.concept) subParts.push(DATA.concept);
  subParts.push(questions.length + " quick reps");
  elSubtitle.textContent = subParts.join(" · ");

  function renderMath(node) {{
    if (typeof window.renderMathInElement === "function") {{
      window.renderMathInElement(node || document.getElementById("drill-root"), {{
        delimiters: [
          {{ left: "$$", right: "$$", display: true }},
          {{ left: "$", right: "$", display: false }},
          {{ left: "\\\\(", right: "\\\\)", display: false }},
          {{ left: "\\\\[", right: "\\\\]", display: true }}
        ],
        throwOnError: false
      }});
    }}
  }}
  window.__renderMathNow = function() {{ renderMath(document.getElementById("drill-root")); }};
  document.addEventListener("DOMContentLoaded", window.__renderMathNow);

  function parseNumber(str) {{
    const s = String(str).trim().replace(/,/g, "");
    if (!s) return NaN;
    if (/^[+-]?\\d+(\\.\\d+)?\\s*\\/\\s*[+-]?\\d+(\\.\\d+)?$/.test(s)) {{
      const parts = s.split("/");
      const den = parseFloat(parts[1]);
      return den === 0 ? NaN : parseFloat(parts[0]) / den;
    }}
    const val = Number(s);
    return Number.isFinite(val) ? val : NaN;
  }}

  function parseVector(str) {{
    const stripped = String(str).trim().replace(/^[\\[\\(\\<\\{{]+|[\\]\\)\\>\\}}]+$/g, "").trim();
    if (!stripped) return null;
    const parts = stripped.includes(",") ? stripped.split(",") : stripped.split(/\\s+/);
    if (parts.length < 2) return null;
    const nums = parts.map(parseNumber);
    return nums.every(n => !Number.isNaN(n)) ? nums : null;
  }}

  function normText(str) {{
    return String(str)
      .trim()
      .toLowerCase()
      .replace(/\\s+/g, " ")
      .replace(/\\s*([,()\\[\\]+\\-*/=^])\\s*/g, "$1")
      .replace(/\\^\\\\top|\\^t\\b/g, "^t");
  }}

  function checkAnswer(q, rawInput) {{
    const raw = String(rawInput || "").trim();
    if (!raw) return false;
    const tol = Number.isFinite(q.tolerance) ? q.tolerance : 1e-3;
    const accepted = q.accept && q.accept.length ? q.accept : [q.answer];

    if (q.type === "numeric") {{
      const uNum = parseNumber(raw);
      for (const acc of accepted) {{
        const aNum = parseNumber(acc);
        if (!Number.isNaN(uNum) && !Number.isNaN(aNum) && Math.abs(uNum - aNum) <= tol) {{
          return true;
        }}
        if (normText(raw) === normText(acc)) return true;
      }}
      return false;
    }}

    if (q.type === "vector") {{
      const uVec = parseVector(raw);
      for (const acc of accepted) {{
        const aVec = parseVector(acc);
        if (uVec && aVec && uVec.length === aVec.length) {{
          if (uVec.every((v, i) => Math.abs(v - aVec[i]) <= tol)) return true;
        }}
        if (normText(raw) === normText(acc)) return true;
      }}
      return false;
    }}

    for (const acc of accepted) {{
      if (normText(raw) === normText(acc)) return true;
    }}
    return false;
  }}

  function getVisibleIndices() {{
    const all = questions.map((_, i) => i);
    if (!state.onlyMissed) return all;
    const missed = all.filter(i => state.items[i].status === "missed" || state.items[i].status === "revealed");
    return missed.length ? missed : all;
  }}

  function updateStatsAndSummary() {{
    const total = questions.length;
    const correct = state.items.filter(s => s.status === "correct").length;
    const firstTry = state.items.filter(s => s.firstTryCorrect).length;
    const answered = state.items.filter(s => s.status !== "unanswered").length;
    const missedNums = questions
      .filter((_, i) => state.items[i].status === "missed" || state.items[i].status === "revealed")
      .map(q => q.tag ? ("Q" + q.num + " (" + q.tag + ")") : ("Q" + q.num));

    elStat.textContent = correct + " / " + total + " correct";
    elFill.style.width = Math.round((correct / total) * 100) + "%";

    if (missedNums.length > 0) {{
      elRetry.style.display = "inline-flex";
      elRetry.textContent = state.onlyMissed ? "Show full set" : ("Retry missed (" + missedNums.length + ")");
    }} else {{
      state.onlyMissed = false;
      elRetry.style.display = "none";
    }}

    const tag = DATA.concept || DATA.id;
    let line = "Drill " + tag + ": " + correct + "/" + total + " correct (" + firstTry + " first-try)";
    if (answered < total) {{
      line += " [" + answered + "/" + total + " attempted]";
    }}
    if (missedNums.length > 0) {{
      line += "; needs review: " + missedNums.join(", ");
    }} else if (correct === total) {{
      line += " — fluent, ready for next step";
    }}
    elSummaryLine.value = line;
  }}

  function buildCard(idx, isFocus) {{
    const q = questions[idx];
    const st = state.items[idx];
    const card = document.createElement("div");
    card.className = "q-card";

    const meta = document.createElement("div");
    meta.className = "q-meta";
    meta.innerHTML =
      '<span class="tier-badge"></span><span class="q-num-label">Q' +
      q.num + " of " + questions.length + "</span>";
    meta.querySelector(".tier-badge").textContent = q.tier;
    card.appendChild(meta);

    const prompt = document.createElement("div");
    prompt.className = "q-prompt";
    prompt.textContent = q.prompt;
    card.appendChild(prompt);

    if (q.type === "choice") {{
      const grid = document.createElement("div");
      grid.className = "choices-grid";
      q.choices.forEach((choiceText, cIdx) => {{
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "choice-btn";
        btn.textContent = choiceText;
        if (st.selectedChoice === cIdx) {{
          btn.classList.add(cIdx === q.answerIndex ? "selected-correct" : "selected-wrong");
        }} else if (st.solutionShown && cIdx === q.answerIndex) {{
          btn.classList.add("selected-correct");
        }}
        btn.addEventListener("click", () => {{
          st.selectedChoice = cIdx;
          st.attempts += 1;
          if (cIdx === q.answerIndex) {{
            if (st.attempts === 1 && !st.solutionShown) st.firstTryCorrect = true;
            st.status = "correct";
            st.solutionShown = true;
            st.feedbackKind = "correct";
            st.feedbackTitle = "Correct.";
            st.feedbackBody = q.solution;
          }} else {{
            if (st.status !== "correct") st.status = "missed";
            st.feedbackKind = "wrong";
            st.feedbackTitle = "Not quite.";
            st.feedbackBody = q.hint || "Try another option or reveal the step.";
          }}
          render();
        }});
        grid.appendChild(btn);
      }});
      card.appendChild(grid);
    }} else if (q.type === "self_check") {{
      const row = document.createElement("div");
      row.className = "action-group";
      const btnShow = document.createElement("button");
      btnShow.type = "button";
      btnShow.className = "btn btn-primary";
      btnShow.textContent = st.solutionShown ? "Solution shown" : "Reveal answer";
      btnShow.addEventListener("click", () => {{
        st.solutionShown = true;
        st.feedbackKind = "reveal";
        st.feedbackTitle = "Solution:";
        st.feedbackBody = q.solution;
        render();
      }});
      row.appendChild(btnShow);

      if (st.solutionShown) {{
        const btnGot = document.createElement("button");
        btnGot.type = "button";
        btnGot.className = "btn btn-success";
        btnGot.textContent = "Got it";
        btnGot.addEventListener("click", () => {{
          st.attempts += 1;
          if (st.attempts === 1) st.firstTryCorrect = true;
          st.status = "correct";
          st.feedbackKind = "correct";
          st.feedbackTitle = "Marked solid.";
          st.feedbackBody = q.solution;
          render();
        }});
        const btnMiss = document.createElement("button");
        btnMiss.type = "button";
        btnMiss.className = "btn btn-danger";
        btnMiss.textContent = "Missed — retry later";
        btnMiss.addEventListener("click", () => {{
          st.attempts += 1;
          st.status = "missed";
          st.feedbackKind = "wrong";
          st.feedbackTitle = "Flagged for retry.";
          st.feedbackBody = q.solution;
          render();
        }});
        row.appendChild(btnGot);
        row.appendChild(btnMiss);
      }}
      card.appendChild(row);
    }} else {{
      const inputRow = document.createElement("div");
      inputRow.className = "input-row";
      const inp = document.createElement("input");
      inp.type = "text";
      inp.className = "answer-input";
      inp.value = st.userValue;
      inp.placeholder = q.placeholder || (q.type === "vector" ? "e.g. (5, 2) or 5, 2" : "Type answer...");
      inp.setAttribute("autocomplete", "off");
      inp.setAttribute("spellcheck", "false");

      const doSubmit = () => {{
        st.userValue = inp.value;
        if (!st.userValue.trim()) return;
        st.attempts += 1;
        let focusNext = false;
        if (checkAnswer(q, st.userValue)) {{
          if (st.attempts === 1 && !st.solutionShown) st.firstTryCorrect = true;
          st.status = "correct";
          st.solutionShown = true;
          st.feedbackKind = "correct";
          st.feedbackTitle = "Correct.";
          st.feedbackBody = q.solution;
          focusNext = true;
        }} else {{
          if (st.status !== "correct") st.status = "missed";
          st.feedbackKind = "wrong";
          st.feedbackTitle = "Try again.";
          st.feedbackBody = q.hint || "Check signs/order, or click Hint / Reveal.";
        }}
        render(isFocus ? (focusNext ? "next" : "input") : false);
      }};

      inp.addEventListener("input", () => {{ st.userValue = inp.value; }});
      inp.addEventListener("keydown", (ev) => {{
        if (ev.key === "Enter") {{
          ev.preventDefault();
          if (isFocus && st.status === "correct") {{
            goRelative(1);
          }} else {{
            doSubmit();
          }}
        }}
      }});

      const btnCheck = document.createElement("button");
      btnCheck.type = "button";
      btnCheck.className = "btn btn-primary";
      btnCheck.textContent = "Check";
      btnCheck.addEventListener("click", doSubmit);

      inputRow.appendChild(inp);
      inputRow.appendChild(btnCheck);
      card.appendChild(inputRow);
    }}

    if (st.feedbackKind) {{
      const fb = document.createElement("div");
      fb.className = "feedback-box visible kind-" + st.feedbackKind;
      const lbl = document.createElement("span");
      lbl.className = "feedback-label";
      lbl.textContent = st.feedbackTitle;
      const body = document.createElement("span");
      body.textContent = st.feedbackBody;
      fb.appendChild(lbl);
      fb.appendChild(body);
      card.appendChild(fb);
    }}

    const actionRow = document.createElement("div");
    actionRow.className = "action-row";

    const leftActions = document.createElement("div");
    leftActions.className = "action-group";
    if (q.hint) {{
      const btnHint = document.createElement("button");
      btnHint.type = "button";
      btnHint.className = "btn btn-sm";
      btnHint.textContent = "Hint";
      btnHint.addEventListener("click", () => {{
        st.hintShown = true;
        st.feedbackKind = "hint";
        st.feedbackTitle = "Hint:";
        st.feedbackBody = q.hint;
        render();
      }});
      leftActions.appendChild(btnHint);
    }}
    if (q.type !== "self_check") {{
      const btnRev = document.createElement("button");
      btnRev.type = "button";
      btnRev.className = "btn btn-sm";
      btnRev.textContent = "Reveal";
      btnRev.addEventListener("click", () => {{
        st.solutionShown = true;
        if (st.status !== "correct") st.status = "revealed";
        st.feedbackKind = "reveal";
        st.feedbackTitle = "Solution:";
        st.feedbackBody = q.solution;
        render();
      }});
      leftActions.appendChild(btnRev);
    }}
    actionRow.appendChild(leftActions);

    if (isFocus) {{
      const navActions = document.createElement("div");
      navActions.className = "action-group";
      const visible = getVisibleIndices();
      const pos = visible.indexOf(idx);

      const btnPrev = document.createElement("button");
      btnPrev.type = "button";
      btnPrev.className = "btn btn-sm";
      btnPrev.textContent = "← Prev";
      btnPrev.disabled = pos <= 0;
      btnPrev.addEventListener("click", () => goRelative(-1));

      const hasNext = pos >= 0 && pos < visible.length - 1;
      const btnNext = document.createElement("button");
      btnNext.type = "button";
      btnNext.className = "btn btn-sm btn-next" + (st.status === "correct" && hasNext ? " btn-primary" : "");
      btnNext.textContent = "Next →";
      btnNext.disabled = !hasNext;
      btnNext.addEventListener("click", () => goRelative(1));

      navActions.appendChild(btnPrev);
      navActions.appendChild(btnNext);
      actionRow.appendChild(navActions);
    }}

    card.appendChild(actionRow);
    return card;
  }}

  function goRelative(delta) {{
    const visible = getVisibleIndices();
    const pos = visible.indexOf(state.current);
    const nextPos = Math.max(0, Math.min(visible.length - 1, (pos === -1 ? 0 : pos) + delta));
    state.current = visible[nextPos];
    render("input");
  }}

  function render(focusTarget) {{
    const visible = getVisibleIndices();
    if (!visible.includes(state.current)) {{
      state.current = visible[0];
    }}

    // Pills
    elPills.innerHTML = "";
    visible.forEach((idx) => {{
      const q = questions[idx];
      const st = state.items[idx];
      const pill = document.createElement("button");
      pill.type = "button";
      pill.className = "q-pill";
      if (state.view === "focus" && idx === state.current) pill.classList.add("active");
      if (st.status !== "unanswered") pill.classList.add("status-" + st.status);
      pill.textContent = String(q.num);
      pill.title = "Q" + q.num + " · " + q.tier;
      pill.addEventListener("click", () => {{
        state.current = idx;
        state.view = "focus";
        elToggle.textContent = "Show all";
        render("input");
      }});
      elPills.appendChild(pill);
    }});

    // Cards
    elContainer.innerHTML = "";
    if (state.view === "focus") {{
      elContainer.appendChild(buildCard(state.current, true));
    }} else {{
      const stack = document.createElement("div");
      stack.className = "list-stack";
      visible.forEach((idx) => stack.appendChild(buildCard(idx, false)));
      elContainer.appendChild(stack);
    }}

    updateStatsAndSummary();
    renderMath(elContainer);

    if (focusTarget && state.view === "focus") {{
      if (focusTarget === "next") {{
        const nextBtn = elContainer.querySelector(".btn-next:not(:disabled)");
        if (nextBtn) {{ nextBtn.focus(); return; }}
      }}
      const inp = elContainer.querySelector(".answer-input");
      if (inp) inp.focus();
    }}
  }}

  elToggle.addEventListener("click", () => {{
    state.view = state.view === "focus" ? "all" : "focus";
    elToggle.textContent = state.view === "focus" ? "Show all" : "Focus 1-by-1";
    render(false);
  }});

  elRetry.addEventListener("click", () => {{
    state.onlyMissed = !state.onlyMissed;
    const vis = getVisibleIndices();
    state.current = vis[0];
    render(true);
  }});

  elCopyBtn.addEventListener("click", async () => {{
    const text = elSummaryLine.value;
    try {{
      await navigator.clipboard.writeText(text);
      elCopyBtn.textContent = "Copied!";
    }} catch (_) {{
      elSummaryLine.focus();
      elSummaryLine.select();
      try {{ document.execCommand("copy"); elCopyBtn.textContent = "Copied!"; }}
      catch (__) {{ elCopyBtn.textContent = "Select & copy"; }}
    }}
    setTimeout(() => {{ elCopyBtn.textContent = "Copy summary"; }}, 1600);
  }});

  render(false);
}})();
</script>
</body>
</html>
"""


def render_drill(
    *,
    drill_id: str,
    spec: Any,
    title: str | None = None,
    subtitle: str | None = None,
    concept: str | None = None,
    out_dir: Path = DEFAULT_OUT_DIR,
) -> dict[str, Any]:
    if not SAFE_ID_RE.match(drill_id):
        raise ValueError(f"invalid --id '{drill_id}': use alphanumeric, '.', '_', '-' only")

    data = _normalize_spec(
        spec,
        drill_id=drill_id,
        title=title,
        subtitle=subtitle,
        concept=concept,
    )
    html_text = build_drill_html(data)

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{drill_id}.html"
    tmp_path = out_dir / f".tmp-{drill_id}.html"
    tmp_path.write_text(html_text, encoding="utf-8")
    os.replace(tmp_path, html_path)

    return {
        "id": drill_id,
        "title": data["title"],
        "concept": data["concept"] or None,
        "question_count": len(data["questions"]),
        "tiers": data["tiers"],
        "html_path": str(html_path),
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Render an interactive HTML problem-first drill artifact for T3 Code html_render or browser use."
    )
    p.add_argument("--id", required=True, help="Drill slug (alphanumeric, '.', '_', '-')")
    p.add_argument("--title", default=None, help="Drill heading")
    p.add_argument("--subtitle", default=None, help="Optional subtitle")
    p.add_argument("--concept", default=None, help="Optional canonical concept id (e.g. math:matrix-vector-3x3)")
    p.add_argument(
        "--spec",
        default="@-",
        help="JSON drill spec (inline, '@-' for stdin [default], or '@path/to/file.json')",
    )
    p.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help=f"Output directory (default: {DEFAULT_OUT_DIR})",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw_spec = json.loads(_read_arg(args.spec))
        result = render_drill(
            drill_id=args.id,
            spec=raw_spec,
            title=args.title,
            subtitle=args.subtitle,
            concept=args.concept,
            out_dir=Path(args.out_dir),
        )
        print(json.dumps(result, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc), "code": type(exc).__name__}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

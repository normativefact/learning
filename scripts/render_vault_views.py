#!/usr/bin/env python3
"""Render read-only Obsidian Markdown views from the Postgres study database.

Connects directly as study_agent (never superuser, zero access to item_keys)
and generates deterministic Markdown views under --out (default: LearningVault/views):
  - index.md              Cross-domain summary + external prerequisite stubs
  - <domain>/map.md       Goal, Mermaid territory graph, rungs, prereq floors, evidence, gaps
  - <domain>/progress.md  Band totals + study/grade event table
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import psycopg

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from study_db import connect_role  # noqa: E402

ROOT = SCRIPT_DIR.parent
DEFAULT_OUT = ROOT / "LearningVault" / "views"

BANNER = (
    "<!-- GENERATED FROM POSTGRES ({db}) — DO NOT EDIT BY HAND. "
    "Refresh via `uv run python scripts/render_vault_views.py`. -->\n\n"
)

BAND_EMOJI = {"green": "🟢", "orange": "🟠", "red": "🔴"}
RUNG_LABELS = {0: "R0 gist", 1: "R1 intuition", 2: "R2 working", 3: "R3 formal", 4: "R4 proof"}


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".tmp-{path.name}-{os.getpid()}"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _mermaid_id(concept_id: str) -> str:
    return "n_" + re.sub(r"[^a-zA-Z0-9_]", "_", concept_id)


def _mermaid_label(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ").strip()


def _md_cell(value: Any) -> str:
    if value is None:
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _fmt_ts(value: Any) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value)[:16] if value else "—"


def _safe_domain_slug(domain: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", domain.strip()).strip("-")
    return slug or "uncategorized"


MD_REF_RE = re.compile(r"^(?P<path>(?:[A-Za-z0-9._-]+/)*[A-Za-z0-9._-]+\.md)(?:\s+(?P<rest>.+))?$")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$")
SEC_NUM_RE = re.compile(r"§\s*(\d+(?:\.\d+)*)")
LINE_NUM_RE = re.compile(r"\bL(\d+)")


def _load_md_headings(path: Path, cache: dict[Path, list[tuple[int, str]]]) -> list[tuple[int, str]]:
    if path in cache:
        return cache[path]
    headings: list[tuple[int, str]] = []
    if path.is_file():
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            m = HEADING_RE.match(line)
            if m:
                headings.append((lineno, m.group(1).strip()))
    cache[path] = headings
    return headings


def _resolve_heading(headings: list[tuple[int, str]], rest: str) -> str | None:
    if not headings or not rest:
        return None
    if rest.startswith("#"):
        wanted = rest[1:].strip().lower()
        for _, title in headings:
            if title.lower() == wanted:
                return title
    sec_m = SEC_NUM_RE.search(rest)
    if sec_m:
        num = sec_m.group(1)
        sec_pat = re.compile(rf"^{re.escape(num)}(?:[.\s:–—-]|$)")
        for _, title in headings:
            if sec_pat.match(title):
                return title
    line_m = LINE_NUM_RE.search(rest)
    if line_m:
        target_line = int(line_m.group(1))
        best: str | None = None
        for lineno, title in headings:
            if lineno <= target_line:
                best = title
            else:
                break
        if best is not None:
            return best
    return None


def _format_source_ref(source_ref: str, vault_root: Path | None, cache: dict[Path, list[tuple[int, str]]]) -> str:
    m = MD_REF_RE.match(source_ref.strip())
    if not m:
        return f"`{source_ref}`"
    rel_md = m.group("path")
    rest = (m.group("rest") or "").strip()
    no_ext = rel_md[:-3]
    heading = None
    if vault_root is not None:
        headings = _load_md_headings(vault_root / rel_md, cache)
        heading = _resolve_heading(headings, rest)
    target = f"{no_ext}#{heading}" if heading else no_ext
    stem = Path(rel_md).stem
    label = f"{stem} {rest}" if rest else stem
    return f"[[{target}|{label}]]"


def _load_snapshot(conn: psycopg.Connection) -> dict[str, Any]:
    db_name = conn.execute("SELECT current_database() AS db").fetchone()["db"]
    concepts = conn.execute(
        "SELECT * FROM concepts WHERE status <> 'retired' ORDER BY domain NULLS LAST, zoom, id"
    ).fetchall()
    rungs = conn.execute(
        """
        SELECT r.* FROM concept_rungs r
        JOIN concepts c ON c.id = r.concept_id
        WHERE r.status <> 'retired' AND c.status <> 'retired'
        ORDER BY r.concept_id, r.rung
        """
    ).fetchall()
    edges = conn.execute(
        """
        SELECT e.* FROM edges e
        JOIN concepts cf ON cf.id = e.from_concept_id
        JOIN concepts ct ON ct.id = e.to_concept_id
        WHERE e.status <> 'retired' AND cf.status <> 'retired' AND ct.status <> 'retired'
        ORDER BY e.from_concept_id, e.kind, e.to_concept_id, e.id
        """
    ).fetchall()
    evidence = conn.execute(
        """
        SELECT ev.* FROM evidence ev
        WHERE NOT EXISTS (
            SELECT 1 FROM evidence newer WHERE newer.supersedes_id = ev.id
        )
        ORDER BY ev.target_type, ev.target_id, ev.target_rung NULLS FIRST, ev.id
        """
    ).fetchall()
    events = conn.execute(
        "SELECT * FROM study_events ORDER BY occurred_at DESC, id DESC"
    ).fetchall()
    items = conn.execute(
        "SELECT id, concept_id, rung, atomicity, kind, status FROM items"
    ).fetchall()
    return {
        "db": db_name,
        "concepts": concepts,
        "rungs": rungs,
        "edges": edges,
        "evidence": evidence,
        "events": events,
        "items": items,
    }


def _render_domain_map(
    db: str,
    domain: str,
    concepts: list[dict[str, Any]],
    rungs_by_c: dict[str, list[dict[str, Any]]],
    edges_out: dict[str, list[dict[str, Any]]],
    ev_by_c: dict[str, list[dict[str, Any]]],
    all_concepts: dict[str, dict[str, Any]],
    *,
    vault_root: Path | None = None,
    heading_cache: dict[Path, list[tuple[int, str]]] | None = None,
) -> str:
    cache = heading_cache if heading_cache is not None else {}
    slug = _safe_domain_slug(domain)
    lines = [BANNER.format(db=db), f"# {domain} — Knowledge Map\n\n"]
    lines.append(f"← [[views/index|All domains]] · [[views/{slug}/progress|Progress]]\n\n")

    goals = [c for c in concepts if c["zoom"] == 0]
    territories = [c for c in concepts if c["zoom"] == 1]
    domain_ids = {c["id"] for c in concepts}

    if goals:
        for g in goals:
            lines.append(f"## Goal: {g['title']} (`{g['id']}`)\n\n")
            lines.append(f"- **Status:** `{g['status']}` · **Kind:** `{g['kind']}`\n")
            for r in rungs_by_c.get(g["id"], []):
                label = RUNG_LABELS.get(r["rung"], f"R{r['rung']}")
                lines.append(f"- **{label}:** {r['summary']}\n")
            lines.append("\n")

    # Mermaid overview of zoom-1 territories and requires / contrasts edges between them
    terr_ids = {t["id"] for t in territories}
    if territories:
        lines.append("## Territory Graph\n\n```mermaid\nflowchart TD\n")
        for t in territories:
            lines.append(f'    {_mermaid_id(t["id"])}["{_mermaid_label(t["title"])}"]\n')
        seen_ext: set[str] = set()
        for t in territories:
            for e in edges_out.get(t["id"], []):
                if e["kind"] == "requires":
                    target = all_concepts.get(e["to_concept_id"])
                    if target is None:
                        continue
                    if e["to_concept_id"] not in terr_ids and e["to_concept_id"] not in seen_ext:
                        seen_ext.add(e["to_concept_id"])
                        tag = " (external)" if target["is_external"] else f" ({target['domain'] or 'other'})"
                        lines.append(
                            f'    {_mermaid_id(target["id"])}["{_mermaid_label(target["title"] + tag)}"]\n'
                        )
                    lbl = f"R{e['from_rung']}→R{e['to_rung']}"
                    lines.append(
                        f'    {_mermaid_id(t["id"])} -->|requires {lbl}| {_mermaid_id(e["to_concept_id"])}\n'
                    )
                elif e["kind"] in ("contrasts", "generalizes") and e["to_concept_id"] in terr_ids:
                    lines.append(
                        f'    {_mermaid_id(t["id"])} -.->|{e["kind"]}| {_mermaid_id(e["to_concept_id"])}\n'
                    )
        lines.append("```\n\n")

    # Contains children lookup
    children_of: dict[str, list[str]] = defaultdict(list)
    for cid in domain_ids:
        for e in edges_out.get(cid, []):
            if e["kind"] == "contains" and e["to_concept_id"] in all_concepts:
                children_of[cid].append(e["to_concept_id"])

    # Render zoom-1 territories in detail
    lines.append("## Territories\n\n")
    ordered_nodes = territories or [c for c in concepts if c["zoom"] > 0]
    rendered: set[str] = {g["id"] for g in goals}
    for c in ordered_nodes:
        rendered.add(c["id"])
        ext_badge = " · `external`" if c["is_external"] else ""
        lines.append(f"### {c['title']} (`{c['id']}`)\n\n")
        lines.append(f"- **Status:** `{c['status']}` · **Kind:** `{c['kind']}` · **Zoom:** `{c['zoom']}`{ext_badge}\n")

        for r in rungs_by_c.get(c["id"], []):
            label = RUNG_LABELS.get(r["rung"], f"R{r['rung']}")
            lines.append(f"- **{label}** (`{r['status']}`): {r['summary']}\n")

        reqs = [e for e in edges_out.get(c["id"], []) if e["kind"] == "requires"]
        if reqs:
            req_parts = []
            for e in reqs:
                tgt = all_concepts.get(e["to_concept_id"])
                tgt_name = tgt["title"] if tgt else e["to_concept_id"]
                req_parts.append(f"`{e['to_concept_id']}` ({tgt_name}) @ R{e['to_rung']} (for R{e['from_rung']}+)")
            lines.append(f"- **Prerequisite floors:** {', '.join(req_parts)}\n")

        others = [e for e in edges_out.get(c["id"], []) if e["kind"] not in ("requires", "contains")]
        if others:
            rel_parts = [f"`{e['kind']}` → `{e['to_concept_id']}`" for e in others]
            lines.append(f"- **Relations:** {', '.join(rel_parts)}\n")

        kids = children_of.get(c["id"], [])
        if kids:
            lines.append("- **Zoom-in subconcepts:**\n")
            for kid_id in kids:
                rendered.add(kid_id)
                kid = all_concepts[kid_id]
                kid_rungs = rungs_by_c.get(kid_id, [])
                gist = f" — {kid_rungs[0]['summary']}" if kid_rungs else ""
                lines.append(f"  - `{kid['id']}` **{kid['title']}** (`{kid['kind']}`, `{kid['status']}`){gist}\n")

        evs = [ev for ev in ev_by_c.get(c["id"], []) if ev["verdict"] != "gap"]
        if evs:
            lines.append("\n> [!quote]- Sources & Evidence\n")
            for ev in evs:
                rung_tag = f" [R{ev['target_rung']}]" if ev["target_rung"] is not None else ""
                note_part = f" — {ev['note']}" if ev["note"] else ""
                ref_link = _format_source_ref(ev["source_ref"], vault_root, cache)
                lines.append(f"> - {ref_link}{rung_tag} (`{ev['source_kind']}`, {ev['alignment']}){note_part}\n")
        lines.append("\n")

    # Any remaining unattached zoom>=2 concepts
    leftovers = [c for c in concepts if c["id"] not in rendered]
    if leftovers:
        lines.append("## Additional Concepts\n\n")
        for c in leftovers:
            lines.append(f"- `{c['id']}` **{c['title']}** (`{c['kind']}`, zoom `{c['zoom']}`, `{c['status']}`)\n")
        lines.append("\n")

    # Open gaps / disputes across this domain
    gaps = [
        ev for cid in domain_ids for ev in ev_by_c.get(cid, [])
        if ev["verdict"] in ("gap", "disputed")
    ]
    if gaps:
        lines.append("## Open Gaps & Disputes\n\n> [!warning]- Recorded gaps\n")
        for ev in gaps:
            text = ev["note"] or ev["quote"] or ev["source_ref"]
            ref_link = _format_source_ref(ev["source_ref"], vault_root, cache)
            lines.append(f"> - `{ev['target_id']}` ({ev['verdict']}): {text} ({ref_link})\n")
        lines.append("\n")

    return "".join(lines)


def _progress_bar(done: int, total: int, width: int = 22) -> str:
    if total <= 0:
        return ""
    filled = max(0, min(width, round(width * done / total)))
    return "█" * filled + "░" * (width - filled)


def _render_course_progress(
    concepts: list[dict[str, Any]],
    edges_out: dict[str, list[dict[str, Any]]],
    events: list[dict[str, Any]],
    item_kind_by_id: dict[str, str],
) -> str:
    atoms = [c for c in concepts if c["kind"] == "atom"]
    if not atoms:
        return ""
    atom_ids = {a["id"] for a in atoms}

    territory_of: dict[str, str] = {}
    territories = [c for c in concepts if c["zoom"] == 1]
    for t in territories:
        for e in edges_out.get(t["id"], []):
            if e["kind"] == "contains" and e["to_concept_id"] in atom_ids:
                territory_of[e["to_concept_id"]] = t["id"]

    passed: set[str] = set()
    passing_kinds = {"check", "mix-check", "capstone", "code"}
    for e in events:
        if e["event_type"] != "grade" or e["score"] is None:
            continue
        cid = e["concept_id"]
        if cid not in atom_ids or e["score"] <= 0.75:
            continue
        if item_kind_by_id.get(e["item_id"] or "") in passing_kinds:
            passed.add(cid)

    total = len(atoms)
    done = len(passed)
    pct = round(100 * done / total) if total else 0
    lines = ["## Course Progress\n\n"]
    lines.append(
        f"**Atoms passed:** **{done} / {total}** · **{total - done} remaining** · "
        f"`{_progress_bar(done, total)}` **{pct}%**\n\n"
    )

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for atom in atoms:
        grouped[territory_of.get(atom["id"], "other")].append(atom)
    known_territories = [t for t in territories if grouped.get(t["id"])]

    lines.append("| Territory | Passed | Remaining | Progress |\n")
    lines.append("|---|---:|---:|---|\n")
    for t in known_territories:
        kids = grouped[t["id"]]
        t_done = sum(1 for k in kids if k["id"] in passed)
        t_total = len(kids)
        t_pct = round(100 * t_done / t_total) if t_total else 0
        lines.append(
            f"| {t['title'].replace('|', '\\|')} | {t_done} / {t_total} "
            f"| {t_total - t_done} | `{_progress_bar(t_done, t_total, width=10)}` {t_pct}% |\n"
        )
    other = grouped.get("other", [])
    if other:
        o_done = sum(1 for k in other if k["id"] in passed)
        o_total = len(other)
        o_pct = round(100 * o_done / o_total) if o_total else 0
        lines.append(
            f"| Other atoms | {o_done} / {o_total} | {o_total - o_done} "
            f"| `{_progress_bar(o_done, o_total, width=10)}` {o_pct}% |\n"
        )
    lines.append("\n")
    return "".join(lines)


def _render_domain_progress(
    db: str,
    domain: str,
    events: list[dict[str, Any]],
    concepts: list[dict[str, Any]],
    edges_out: dict[str, list[dict[str, Any]]],
    item_kind_by_id: dict[str, str],
) -> str:
    slug = _safe_domain_slug(domain)
    lines = [BANNER.format(db=db), f"# {domain} — Study Progress\n\n"]
    lines.append(f"← [[views/index|All domains]] · [[views/{slug}/map|Knowledge Map]]\n\n")
    lines.append(_render_course_progress(concepts, edges_out, events, item_kind_by_id))

    if not events:
        lines.append("_No study events logged in Postgres yet for this domain._\n")
        return "".join(lines)

    grades = [e for e in events if e["event_type"] == "grade"]
    counts = defaultdict(int)
    for g in grades:
        if g["status_band"]:
            counts[g["status_band"]] += 1

    lines.append(
        f"**Totals:** {len(events)} events ({len(grades)} grades: "
        f"🟢 {counts['green']} · 🟠 {counts['orange']} · 🔴 {counts['red']})\n\n"
    )
    lines.append("| Time | Type | Band | Concept | Rung | Item | Score | Verdict | Note |\n")
    lines.append("|---|---|---|---|---|---|---|---|---|\n")
    for e in events:
        band = BAND_EMOJI.get(e["status_band"] or "", "·")
        score = f"{e['score']:.2f}" if e["score"] is not None else "—"
        rung = f"R{e['rung']}" if e["rung"] is not None else "—"
        payload = e["payload"] if isinstance(e["payload"], dict) else {}
        note = payload.get("feedback") or payload.get("note") or ""
        lines.append(
            f"| {_fmt_ts(e['occurred_at'])} | `{e['event_type']}` | {band} "
            f"| `{_md_cell(e['concept_id'])}` | {rung} | `{_md_cell(e['item_id'])}` "
            f"| {score} | {_md_cell(e['verdict'])} | {_md_cell(note)} |\n"
        )
    lines.append("\n")
    return "".join(lines)


def _render_index(
    db: str,
    domains: list[str],
    concepts_by_dom: dict[str, list[dict[str, Any]]],
    rungs_by_c: dict[str, list[dict[str, Any]]],
    edges_out: dict[str, list[dict[str, Any]]],
    events_by_dom: dict[str, list[dict[str, Any]]],
    all_concepts: list[dict[str, Any]],
) -> str:
    lines = [BANNER.format(db=db), "# Study Knowledge Base — Index\n\n"]
    if not domains:
        lines.append("_No active concepts found in Postgres._\n")
        return "".join(lines)

    lines.append("| Domain | Concepts | Rungs | Requires Edges | Grades | Latest | Views |\n")
    lines.append("|---|---:|---:|---:|---:|---|---|\n")
    for dom in domains:
        slug = _safe_domain_slug(dom)
        dom_concepts = concepts_by_dom[dom]
        n_rungs = sum(len(rungs_by_c.get(c["id"], [])) for c in dom_concepts)
        n_reqs = sum(
            1 for c in dom_concepts for e in edges_out.get(c["id"], []) if e["kind"] == "requires"
        )
        grades = [e for e in events_by_dom[dom] if e["event_type"] == "grade"]
        latest = "—"
        if grades:
            g0 = grades[0]
            emoji = BAND_EMOJI.get(g0["status_band"] or "", "")
            score = f" {g0['score']:.2f}" if g0["score"] is not None else ""
            latest = f"{emoji}{score} ({_fmt_ts(g0['occurred_at'])})".strip()
        lines.append(
            f"| **{dom}** | {len(dom_concepts)} | {n_rungs} | {n_reqs} | {len(grades)} "
            f"| {latest} | [[views/{slug}/map\\|map]] · [[views/{slug}/progress\\|progress]] |\n"
        )
    lines.append("\n")

    externals = [c for c in all_concepts if c["is_external"]]
    if externals:
        lines.append("## External Prerequisite Stubs\n\n")
        for c in externals:
            lines.append(f"- `{c['id']}` — **{c['title']}** (domain: `{c['domain'] or 'external'}`, status: `{c['status']}`)\n")
        lines.append("\n")

    return "".join(lines)


def render_views(
    out_dir: Path,
    *,
    db: str = "study_dev",
    url: str | None = None,
    domain_filter: str | None = None,
) -> dict[str, Any]:
    with connect_role("agent", db=db, url=url) as conn:
        snap = _load_snapshot(conn)

    all_concepts_map = {c["id"]: c for c in snap["concepts"]}
    concepts_by_dom: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in snap["concepts"]:
        concepts_by_dom[c["domain"] or "uncategorized"].append(c)

    rungs_by_c: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in snap["rungs"]:
        rungs_by_c[r["concept_id"]].append(r)

    edges_out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in snap["edges"]:
        edges_out[e["from_concept_id"]].append(e)

    ev_by_c: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in snap["evidence"]:
        if ev["target_type"] in ("concept", "concept_rung"):
            ev_by_c[ev["target_id"]].append(ev)

    item_kind_by_id = {i["id"]: i["kind"] for i in snap["items"]}

    events_by_dom: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in snap["events"]:
        cid = e["concept_id"]
        if cid and cid in all_concepts_map:
            dom = all_concepts_map[cid]["domain"] or "uncategorized"
        elif cid and ":" in cid:
            dom = cid.split(":", 1)[0]
        else:
            dom = "uncategorized"
        events_by_dom[dom].append(e)

    all_domains = sorted(concepts_by_dom.keys())
    if domain_filter is not None:
        if domain_filter not in concepts_by_dom:
            raise LookupError(f"domain not found: {domain_filter}")
        target_domains = [domain_filter]
    else:
        target_domains = all_domains

    written: list[str] = []
    index_path = out_dir / "index.md"
    _atomic_write(
        index_path,
        _render_index(
            snap["db"], all_domains, concepts_by_dom, rungs_by_c, edges_out, events_by_dom, snap["concepts"]
        ),
    )
    written.append(str(index_path))

    vault_root = out_dir.resolve().parent
    heading_cache: dict[Path, list[tuple[int, str]]] = {}

    for dom in target_domains:
        slug = _safe_domain_slug(dom)
        map_path = out_dir / slug / "map.md"
        prog_path = out_dir / slug / "progress.md"
        _atomic_write(
            map_path,
            _render_domain_map(
                snap["db"],
                dom,
                concepts_by_dom[dom],
                rungs_by_c,
                edges_out,
                ev_by_c,
                all_concepts_map,
                vault_root=vault_root,
                heading_cache=heading_cache,
            ),
        )
        _atomic_write(
            prog_path,
            _render_domain_progress(
                snap["db"], dom, events_by_dom[dom], concepts_by_dom[dom], edges_out, item_kind_by_id
            ),
        )
        written.extend([str(map_path), str(prog_path)])

    return {"database": snap["db"], "out_dir": str(out_dir), "domains": target_domains, "files_written": written}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render read-only Obsidian Markdown views from Postgres")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output directory (default: LearningVault/views)")
    parser.add_argument("--domain", help="Render only this domain (index.md is always refreshed)")
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = render_views(args.out, db=args.db, url=args.url, domain_filter=args.domain)
        print(json.dumps(summary, indent=2))
        return 0
    except (psycopg.Error, LookupError, ValueError) as exc:
        code = getattr(exc, "sqlstate", None) or type(exc).__name__
        print(json.dumps({"error": str(exc), "code": code}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

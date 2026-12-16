#!/usr/bin/env python3
"""One-way idempotent importer from a LearningVault map.yaml into Postgres.

Connects directly as study_agent, never modifies the vault, and normalizes both
map.yaml shapes (ml-systems `concepts:` and meta-ethics `nodes:`) into the
core graph schema.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import psycopg
import yaml
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

KNOWN_REVERSED_REQUIRES: dict[str, set[tuple[str, str]]] = {
    "meta-ethics": {
        ("t1-field-frame", "t2-realism-axis"),
        ("t1-field-frame", "t3-cognitivism-axis"),
    }
}
REVERSED_NOTE = "[normalized: reversed requires direction on import]"

EVIDENCE_LOOKUP_SQL = """
SELECT id FROM evidence
WHERE target_type = %s
  AND target_id = %s
  AND target_rung IS NOT DISTINCT FROM %s
  AND source_kind = %s
  AND source_ref = %s
  AND quote IS NOT DISTINCT FROM %s
  AND alignment = %s
  AND verdict IS NOT DISTINCT FROM %s
  AND note IS NOT DISTINCT FROM %s
LIMIT 1
"""


class _DryRunRollback(Exception):
    pass


def connect_agent(db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    base = url or f"postgresql://study_agent@127.0.0.1:5432/{db}"
    return psycopg.connect(make_conninfo(base, user="study_agent"), row_factory=dict_row)


def parse_rung(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    text = str(value).strip().upper()
    if text.startswith("R"):
        text = text[1:]
    try:
        n = int(text)
    except ValueError:
        return default
    return n if 0 <= n <= 4 else default


def _normalize_evidence(entry: Any, map_ref: str, target_label: str) -> dict[str, Any]:
    if isinstance(entry, dict):
        kind = entry.get("kind")
        if kind == "source":
            return {
                "source_kind": "local_source", "source_ref": str(entry.get("ref", "")),
                "alignment": "exact", "quote": entry.get("quote"), "note": entry.get("note"),
            }
        if kind == "check":
            return {
                "source_kind": "learner", "source_ref": str(entry.get("ref", "")),
                "alignment": "exact", "quote": entry.get("quote"), "note": entry.get("note"),
            }
        if kind != "inferred" and entry.get("ref") is not None:
            return {
                "source_kind": "local_source", "source_ref": str(entry["ref"]),
                "alignment": "exact", "quote": entry.get("quote"), "note": entry.get("note"),
            }
        return {
            "source_kind": "inferred", "source_ref": f"{map_ref}#{target_label}",
            "alignment": "inferred", "quote": entry.get("quote"), "note": entry.get("note"),
        }
    text = str(entry)
    if text.startswith("model/inferred:"):
        return {
            "source_kind": "inferred", "source_ref": f"{map_ref}#{target_label}",
            "alignment": "inferred", "quote": None, "note": text.split(":", 1)[1].strip(),
        }
    return {
        "source_kind": "local_source", "source_ref": text,
        "alignment": "exact", "quote": None, "note": None,
    }


def _insert_evidence(
    conn: psycopg.Connection,
    receipt: dict[str, Any],
    *,
    target_type: str,
    target_id: str,
    source_kind: str,
    source_ref: str,
    alignment: str,
    target_rung: int | None = None,
    quote: str | None = None,
    verdict: str | None = None,
    note: str | None = None,
) -> None:
    params = (target_type, target_id, target_rung, source_kind, source_ref, quote, alignment, verdict, note)
    if conn.execute(EVIDENCE_LOOKUP_SQL, params).fetchone() is not None:
        receipt["evidence_skipped"] += 1
        return
    conn.execute(
        """
        INSERT INTO evidence
            (target_type, target_id, target_rung, source_kind, source_ref, quote, alignment, verdict, note)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        params,
    )
    receipt["evidence_inserted"] += 1


def _add_evidence_list(
    conn: psycopg.Connection,
    receipt: dict[str, Any],
    entries: list[Any],
    *,
    map_ref: str,
    target_type: str,
    target_id: str,
    target_label: str,
) -> None:
    for entry in entries or []:
        norm = _normalize_evidence(entry, map_ref, target_label)
        _insert_evidence(
            conn, receipt, target_type=target_type, target_id=target_id, **norm
        )


def _upsert_concept(conn: psycopg.Connection, receipt: dict[str, Any], row: tuple) -> None:
    conn.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, is_external, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            title = EXCLUDED.title, kind = EXCLUDED.kind, domain = EXCLUDED.domain,
            zoom = EXCLUDED.zoom, is_external = EXCLUDED.is_external, status = EXCLUDED.status
        """,
        row,
    )
    receipt["concepts"] += 1


def _upsert_rung(conn: psycopg.Connection, receipt: dict[str, Any], concept_id: str, rung: int, summary: str, status: str) -> None:
    conn.execute(
        """
        INSERT INTO concept_rungs (concept_id, rung, summary, status)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (concept_id, rung) DO UPDATE SET summary = EXCLUDED.summary, status = EXCLUDED.status
        """,
        (concept_id, rung, summary, status),
    )
    receipt["rungs"] += 1


def _upsert_edge(
    conn: psycopg.Connection,
    receipt: dict[str, Any],
    *,
    from_id: str,
    kind: str,
    to_id: str,
    from_rung: int | None = None,
    to_rung: int | None = None,
    clause_id: int = 0,
    weight: float | None = None,
    status: str = "model_only",
    note: str | None = None,
) -> int:
    row = conn.execute(
        """
        INSERT INTO edges
            (from_concept_id, from_rung, to_concept_id, to_rung, kind, clause_id, weight, status, note)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (from_concept_id, kind, from_rung, to_concept_id, to_rung, clause_id)
        DO UPDATE SET weight = EXCLUDED.weight, status = EXCLUDED.status, note = EXCLUDED.note
        RETURNING id
        """,
        (from_id, from_rung, to_id, to_rung, kind, clause_id, weight, status, note),
    ).fetchone()
    receipt["edges"] += 1
    return int(row["id"])


def import_map(
    conn: psycopg.Connection,
    data: dict[str, Any],
    *,
    domain: str,
    map_path: Path,
    flip_pairs: set[tuple[str, str]],
    no_known_fixes: bool = False,
) -> dict[str, Any]:
    map_ref = f"{domain}/{map_path.name}"
    receipt: dict[str, Any] = {
        "domain": domain, "concepts": 0, "rungs": 0, "edges": 0,
        "evidence_inserted": 0, "evidence_skipped": 0, "flipped_requires": [], "dry_run": False,
    }
    nodes = data.get("concepts") if data.get("concepts") is not None else (data.get("nodes") or [])
    raw_nodes = {str(n["id"]): n for n in nodes}
    flips = (set() if no_known_fixes else set(KNOWN_REVERSED_REQUIRES.get(domain, set()))) | flip_pairs
    prefix = f"{domain}:"

    def qualify(raw: Any) -> str:
        s = str(raw)
        return s if s.startswith(prefix) else f"{prefix}{s}"

    def local_of(raw: Any) -> str:
        s = str(raw)
        return s[len(prefix):] if s.startswith(prefix) else s

    goal_id: str | None = None
    for node in nodes:
        raw_id = str(node["id"])
        cid = qualify(raw_id)
        zoom = int(node.get("zoom", 1))
        kind = "goal" if zoom == 0 else "territory" if zoom == 1 else ("placeholder" if node.get("placeholder") is True else "concept")
        title = str(node.get("label") or node.get("title") or raw_id)
        status = str(node.get("status") or "model_only")
        _upsert_concept(conn, receipt, (cid, title, kind, domain, zoom, bool(node.get("is_external", False)), status))
        if zoom == 0 and goal_id is None:
            goal_id = cid

        gist = node.get("gist") if node.get("gist") is not None else node.get("gist_r0")
        if gist is not None:
            _upsert_rung(conn, receipt, cid, 0, str(gist), status)
        if node.get("intuition") is not None:
            _upsert_rung(conn, receipt, cid, 1, str(node["intuition"]), status)
        _add_evidence_list(conn, receipt, node.get("evidence") or [], map_ref=map_ref, target_type="concept", target_id=cid, target_label=cid)

    for node in nodes:
        cid = qualify(node["id"])
        status = str(node.get("status") or "model_only")
        if node.get("parent"):
            _upsert_edge(conn, receipt, from_id=qualify(node["parent"]), kind="contains", to_id=cid, status=status)
        for slug_raw in node.get("zoom_in_later") or []:
            slug = str(slug_raw)
            pid = qualify(slug)
            if slug not in raw_nodes and pid not in raw_nodes:
                _upsert_concept(conn, receipt, (pid, slug.replace("_", " ").replace("-", " "), "placeholder", domain, 2, False, "model_only"))
            _upsert_edge(conn, receipt, from_id=cid, kind="contains", to_id=pid, status="model_only")

    for edge in data.get("edges") or []:
        from_raw, to_raw = str(edge["from"]), str(edge["to"])
        kind = str(edge.get("kind") or "related")
        status = str(edge.get("status") or "model_only")
        note = edge.get("note")
        raw_from_rung, raw_to_rung = edge.get("from_rung"), edge.get("to_rung")

        if kind == "part_of":
            from_raw, to_raw, kind = to_raw, from_raw, "contains"
            raw_from_rung = raw_to_rung = None
        elif kind == "requires":
            fl, tl = local_of(from_raw), local_of(to_raw)
            if (fl, tl) in flips:
                from_raw, to_raw = to_raw, from_raw
                receipt["flipped_requires"].append(f"{fl}->{tl}")
                note = f"{note} {REVERSED_NOTE}" if note else REVERSED_NOTE

        from_id, to_id = qualify(from_raw), qualify(to_raw)
        if kind == "requires":
            from_rung = parse_rung(raw_from_rung, 0) if raw_from_rung is not None else 0
            if raw_to_rung is not None:
                to_rung = parse_rung(raw_to_rung, 0)
            else:
                target = raw_nodes.get(to_raw) or raw_nodes.get(local_of(to_raw))
                to_rung = parse_rung(target.get("rung") if target else None, 0)
        else:
            from_rung = parse_rung(raw_from_rung, 0) if raw_from_rung is not None else None
            to_rung = parse_rung(raw_to_rung, 0) if raw_to_rung is not None else None

        edge_id = _upsert_edge(
            conn, receipt, from_id=from_id, kind=kind, to_id=to_id,
            from_rung=from_rung, to_rung=to_rung, clause_id=int(edge.get("clause_id") or 0),
            weight=edge.get("weight"), status=status, note=note,
        )
        _add_evidence_list(
            conn, receipt, edge.get("evidence") or [],
            map_ref=map_ref, target_type="edge", target_id=str(edge_id), target_label=f"{from_id}->{to_id}",
        )

    if goal_id is not None:
        for gap in data.get("gaps") or []:
            gap_id = str(gap.get("id") or "gap")
            entries = gap.get("evidence") or []
            norm = (
                _normalize_evidence(entries[0], map_ref, gap_id)
                if entries
                else {"source_kind": "inferred", "source_ref": f"{map_ref}#{gap_id}", "alignment": "inferred", "quote": None, "note": None}
            )
            _insert_evidence(
                conn, receipt, target_type="concept", target_id=goal_id,
                source_kind=norm["source_kind"], source_ref=norm["source_ref"],
                alignment=norm["alignment"], quote=norm.get("quote"),
                verdict="gap", note=gap.get("note"),
            )

    return receipt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Import a LearningVault map.yaml into Postgres")
    parser.add_argument("map_path")
    parser.add_argument("--domain", required=True)
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    parser.add_argument("--flip-requires", action="append", default=[], metavar="FROM:TO")
    parser.add_argument("--no-known-fixes", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        map_path = Path(args.map_path)
        data = yaml.safe_load(map_path.read_text(encoding="utf-8")) or {}
        flip_pairs: set[tuple[str, str]] = set()
        for pair in args.flip_requires:
            if ":" not in pair:
                raise ValueError(f"invalid --flip-requires pair: {pair!r}")
            flip_pairs.add(tuple(pair.split(":", 1)))  # type: ignore[arg-type]

        receipt: dict[str, Any] = {}
        try:
            with connect_agent(db=args.db, url=args.url) as conn:
                with conn.transaction():
                    receipt = import_map(
                        conn, data, domain=args.domain, map_path=map_path,
                        flip_pairs=flip_pairs, no_known_fixes=args.no_known_fixes,
                    )
                    if args.dry_run:
                        raise _DryRunRollback
        except _DryRunRollback:
            pass

        receipt["dry_run"] = bool(args.dry_run)
        print(json.dumps(receipt, indent=2, default=str))
        return 0
    except (psycopg.Error, LookupError, ValueError, OSError) as exc:
        code = getattr(exc, "sqlstate", None) or type(exc).__name__
        print(json.dumps({"error": str(exc), "code": code}, indent=2, default=str), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

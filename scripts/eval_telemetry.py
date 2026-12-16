#!/usr/bin/env python3
"""Retention telemetry evaluator for Layer 2 (domain_specs × methods).

Connects strictly as ``study_agent`` (read-only over ``study_events``,
``review_state``, and ``concepts``). Aggregates grade outcomes, Anki sync
stats, and FSRS review stability grouped by ``(domain_spec_id, method_id)``
so domain defaults can be reviewed and updated via normal git diffs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from spec_registry import DEFAULT_DOMAINS_DIR, DEFAULT_METHODS_DIR, load_registry

AGENT_ROLE = "study_agent"

GRADE_AGG_SQL = """
SELECT
    COALESCE(e.domain_spec_id, c.domain, 'untagged') AS domain_spec_id,
    COALESCE(e.method_id, 'untagged') AS method_id,
    COUNT(*) AS grade_count,
    COUNT(DISTINCT e.concept_id) AS distinct_concepts,
    ROUND(AVG(e.score)::numeric, 4) AS avg_score,
    COUNT(*) FILTER (WHERE e.status_band = 'green') AS green_count,
    COUNT(*) FILTER (WHERE e.status_band = 'orange') AS orange_count,
    COUNT(*) FILTER (WHERE e.status_band = 'red') AS red_count,
    MAX(e.occurred_at) AS last_grade_at
FROM study_events e
LEFT JOIN concepts c ON c.id = e.concept_id
WHERE e.event_type = 'grade'
  AND (%(domain)s::text IS NULL OR COALESCE(e.domain_spec_id, c.domain) = %(domain)s)
GROUP BY 1, 2
ORDER BY 1 ASC, 2 ASC
"""

ANKI_AGG_SQL = """
SELECT
    COALESCE(e.domain_spec_id, c.domain, 'untagged') AS domain_spec_id,
    COALESCE(e.method_id, 'untagged') AS method_id,
    COUNT(*) AS anki_event_count,
    ROUND(AVG((e.payload->>'ease')::numeric), 3) AS avg_ease,
    COALESCE(SUM(COALESCE((e.payload->>'lapses')::int, 0)), 0) AS anki_lapses
FROM study_events e
LEFT JOIN concepts c ON c.id = e.concept_id
WHERE e.event_type = 'anki_sync'
  AND (%(domain)s::text IS NULL OR COALESCE(e.domain_spec_id, c.domain) = %(domain)s)
GROUP BY 1, 2
"""

FSRS_AGG_SQL = """
SELECT
    COALESCE(c.domain, 'untagged') AS domain_spec_id,
    COUNT(*) AS tracked_rungs,
    ROUND(AVG(rs.stability)::numeric, 3) AS avg_stability,
    ROUND(AVG(rs.difficulty)::numeric, 3) AS avg_difficulty,
    COALESCE(SUM(rs.lapses), 0) AS fsrs_lapses,
    COUNT(*) FILTER (WHERE rs.due_at <= now()) AS overdue_rungs
FROM review_state rs
JOIN concepts c ON c.id = rs.concept_id
WHERE c.status <> 'retired'
  AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
GROUP BY 1
"""


def connect_agent(db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    base = url or f"postgresql://{AGENT_ROLE}@127.0.0.1:5432/{db}"
    conninfo = make_conninfo(base, user=AGENT_ROLE)
    return psycopg.connect(conninfo, row_factory=dict_row)


def _to_float(val: Any) -> float | None:
    return float(val) if val is not None else None


def build_report(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
) -> dict[str, Any]:
    """Compute telemetry metrics grouped by (domain_spec_id, method_id)."""
    grades = conn.execute(GRADE_AGG_SQL, {"domain": domain}).fetchall()
    anki_rows = {
        (r["domain_spec_id"], r["method_id"]): r
        for r in conn.execute(ANKI_AGG_SQL, {"domain": domain}).fetchall()
    }
    fsrs_rows = {
        r["domain_spec_id"]: r
        for r in conn.execute(FSRS_AGG_SQL, {"domain": domain}).fetchall()
    }

    keys: list[tuple[str, str]] = []
    grade_map: dict[tuple[str, str], dict[str, Any]] = {}
    for g in grades:
        k = (g["domain_spec_id"], g["method_id"])
        grade_map[k] = g
        keys.append(k)
    for k in sorted(anki_rows.keys()):
        if k not in grade_map:
            keys.append(k)

    rows: list[dict[str, Any]] = []
    for d_id, m_id in keys:
        g = grade_map.get((d_id, m_id))
        a = anki_rows.get((d_id, m_id))
        f = fsrs_rows.get(d_id)
        grade_count = int(g["grade_count"]) if g else 0
        green_count = int(g["green_count"]) if g else 0
        orange_count = int(g["orange_count"]) if g else 0
        red_count = int(g["red_count"]) if g else 0
        rows.append(
            {
                "domain_spec_id": d_id,
                "method_id": m_id,
                "grade_count": grade_count,
                "distinct_concepts": int(g["distinct_concepts"]) if g else 0,
                "avg_score": _to_float(g["avg_score"]) if g else None,
                "green_rate": round(green_count / grade_count, 4) if grade_count else None,
                "orange_rate": round(orange_count / grade_count, 4) if grade_count else None,
                "red_rate": round(red_count / grade_count, 4) if grade_count else None,
                "anki_event_count": int(a["anki_event_count"]) if a else 0,
                "anki_avg_ease": _to_float(a["avg_ease"]) if a else None,
                "anki_lapses": int(a["anki_lapses"]) if a else 0,
                "fsrs_tracked_rungs": int(f["tracked_rungs"]) if f else 0,
                "fsrs_avg_stability": _to_float(f["avg_stability"]) if f else None,
                "fsrs_avg_difficulty": _to_float(f["avg_difficulty"]) if f else None,
                "fsrs_lapses": int(f["fsrs_lapses"]) if f else 0,
                "fsrs_overdue_rungs": int(f["overdue_rungs"]) if f else 0,
            }
        )

    return {"domain_filter": domain, "rows": rows}


def check_drift(
    conn: psycopg.Connection,
    *,
    domains_dir: Path = DEFAULT_DOMAINS_DIR,
    methods_dir: Path = DEFAULT_METHODS_DIR,
    min_grades: int = 3,
    min_green_rate: float = 0.70,
) -> dict[str, Any]:
    """Compare Postgres telemetry against domain_specs/ and flag review candidates."""
    domain_specs, methods = load_registry(domains_dir=domains_dir, methods_dir=methods_dir)
    db_domains = [
        r["domain"]
        for r in conn.execute(
            "SELECT DISTINCT domain FROM concepts WHERE domain IS NOT NULL AND status <> 'retired' ORDER BY domain"
        ).fetchall()
    ]
    unregistered_domains = [d for d in db_domains if d not in domain_specs]

    report = build_report(conn)
    untagged_events = sum(
        r["grade_count"] for r in report["rows"] if r["method_id"] == "untagged"
    )
    low_retention_candidates = [
        {
            "domain_spec_id": r["domain_spec_id"],
            "method_id": r["method_id"],
            "grade_count": r["grade_count"],
            "green_rate": r["green_rate"],
            "avg_score": r["avg_score"],
            "fsrs_lapses": r["fsrs_lapses"],
        }
        for r in report["rows"]
        if r["grade_count"] >= min_grades
        and r["green_rate"] is not None
        and r["green_rate"] < min_green_rate
    ]
    return {
        "registered_domains": sorted(domain_specs.keys()),
        "registered_methods": sorted(methods.keys()),
        "unregistered_db_domains": unregistered_domains,
        "untagged_grade_events": untagged_events,
        "low_retention_candidates": low_retention_candidates,
    }


def format_markdown(report: dict[str, Any]) -> str:
    rows = report["rows"]
    if not rows:
        return "No telemetry events recorded yet.\n"
    lines = [
        "| Domain Spec | Method | Grades | Avg Score | Green % | Anki Events | FSRS Rungs | Avg Stability | FSRS Lapses | Overdue |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        avg_s = f"{r['avg_score']:.2f}" if r["avg_score"] is not None else "—"
        green = f"{r['green_rate'] * 100:.0f}%" if r["green_rate"] is not None else "—"
        stab = f"{r['fsrs_avg_stability']:.2f}" if r["fsrs_avg_stability"] is not None else "—"
        lines.append(
            f"| {r['domain_spec_id']} | {r['method_id']} | {r['grade_count']} | {avg_s} | {green} "
            f"| {r['anki_event_count']} | {r['fsrs_tracked_rungs']} | {stab} | {r['fsrs_lapses']} | {r['fsrs_overdue_rungs']} |"
        )
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Layer 2 retention telemetry evaluator")
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    parser.add_argument("--domains-dir", type=Path, default=DEFAULT_DOMAINS_DIR)
    parser.add_argument("--methods-dir", type=Path, default=DEFAULT_METHODS_DIR)
    sub = parser.add_subparsers(dest="command", required=True)

    p_rep = sub.add_parser("report", help="Aggregate retention metrics by (domain_spec_id, method_id)")
    p_rep.add_argument("--domain")
    p_rep.add_argument("--format", choices=["json", "markdown"], default="json")

    p_drift = sub.add_parser("check-drift", help="Flag unregistered domains, untagged events, and low retention")
    p_drift.add_argument("--min-grades", type=int, default=3)
    p_drift.add_argument("--min-green-rate", type=float, default=0.70)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with connect_agent(args.db, args.url) as conn:
            if args.command == "report":
                report = build_report(conn, domain=args.domain)
                if args.format == "markdown":
                    print(format_markdown(report), end="")
                else:
                    print(json.dumps(report, indent=2, default=str))
            elif args.command == "check-drift":
                result = check_drift(
                    conn,
                    domains_dir=args.domains_dir,
                    methods_dir=args.methods_dir,
                    min_grades=args.min_grades,
                    min_green_rate=args.min_green_rate,
                )
                print(json.dumps(result, indent=2, default=str))
            else:
                raise ValueError(f"unknown command: {args.command}")
        return 0
    except (psycopg.Error, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Thin, role-aware Postgres CLI for the study database.

Storage and role boundaries only — no tutoring or pedagogy logic. Every command
connects directly as study_agent, study_writer, or study_grader via
make_conninfo(..., user=pg_role), never as superuser and never with SET ROLE.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

ASYNC_GAP_THRESHOLD_MS = 30 * 60 * 1000  # > 30 min treated as async gap, not struggle latency

ROLE_MAP = {
    "agent": "study_agent",
    "writer": "study_writer",
    "grader": "study_grader",
    "study_agent": "study_agent",
    "study_writer": "study_writer",
    "study_grader": "study_grader",
}

PREREQ_FLOOR_SQL = """
WITH RECURSIVE walk(concept_id, required_rung, depth, path_provisional) AS (
    SELECT %(concept_id)s::text, %(rung)s::rung_level::smallint, 0, FALSE
    UNION ALL
    SELECT e.to_concept_id, e.to_rung::smallint, w.depth + 1,
           (w.path_provisional OR e.status = 'model_only')
    FROM walk w
    JOIN edges e
      ON e.from_concept_id = w.concept_id
     AND e.kind = 'requires'
     AND e.from_rung <= w.required_rung
     AND (%(include_retired)s OR e.status <> 'retired')
    JOIN concepts target_c
      ON target_c.id = e.to_concept_id
     AND (%(include_retired)s OR target_c.status <> 'retired')
)
CYCLE concept_id, required_rung SET is_cycle USING path,
floors AS (
    SELECT
        w.concept_id, c.title, c.domain, c.is_external, c.status,
        MAX(w.required_rung) AS min_rung,
        MIN(w.depth) AS min_depth,
        (c.status = 'model_only' OR BOOL_AND(w.path_provisional)) AS is_provisional
    FROM walk w
    JOIN concepts c ON c.id = w.concept_id
    WHERE NOT w.is_cycle
      AND w.depth > 0
      AND w.concept_id <> %(concept_id)s
    GROUP BY w.concept_id, c.title, c.domain, c.is_external, c.status
),
latest_learner AS (
    SELECT DISTINCT ON (f.concept_id)
        f.concept_id,
        se.event_type AS latest_event_type,
        se.score AS latest_score,
        se.status_band AS latest_status_band,
        se.verdict AS latest_verdict
    FROM floors f
    JOIN study_events se
      ON se.concept_id = f.concept_id
     AND se.event_type IN ('grade', 'self_report', 'floor_flag')
     AND (
         (
             (se.event_type = 'floor_flag'
              OR se.status_band IN ('red', 'orange')
              OR (se.score IS NOT NULL AND se.score < 0.75))
             AND (se.rung IS NULL OR se.rung <= f.min_rung)
         )
         OR (
             (se.event_type <> 'floor_flag'
              AND (se.status_band = 'green' OR (se.score IS NOT NULL AND se.score >= 0.75)))
             AND (se.rung IS NULL OR se.rung >= f.min_rung)
         )
     )
    ORDER BY f.concept_id, se.occurred_at DESC, se.id DESC
),
cycle_info AS (
    SELECT EXISTS (SELECT 1 FROM walk WHERE is_cycle) AS has_cycle
)
SELECT
    ci.has_cycle, f.concept_id, f.title, f.domain,
    f.is_external, f.status, f.min_rung, f.min_depth, f.is_provisional,
    ll.latest_event_type, ll.latest_score, ll.latest_status_band, ll.latest_verdict,
    CASE
        WHEN ll.latest_event_type IS NULL THEN 'unverified'
        WHEN ll.latest_event_type = 'floor_flag' THEN 'needs_refresher'
        WHEN ll.latest_status_band = 'green' THEN 'demonstrated'
        WHEN ll.latest_score IS NOT NULL AND ll.latest_score >= 0.75 THEN 'demonstrated'
        ELSE 'needs_refresher'
    END AS learner_state
FROM cycle_info ci
LEFT JOIN floors f ON TRUE
LEFT JOIN latest_learner ll ON ll.concept_id = f.concept_id
ORDER BY f.min_depth ASC, f.concept_id ASC
"""


def connect_role(role: str, db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    """Open a direct connection as one of the three study roles."""
    pg_role = ROLE_MAP.get(role)
    if pg_role is None:
        raise ValueError(f"invalid role {role!r}; expected agent, writer, or grader")
    base = url or f"postgresql://{pg_role}@127.0.0.1:5432/{db}"
    conninfo = make_conninfo(base, user=pg_role)
    return psycopg.connect(conninfo, row_factory=dict_row)


def _dump(value: Any, *, stream=None) -> None:
    print(json.dumps(value, indent=2, default=str), file=stream or sys.stdout)


def _text_arg(value: str | None) -> str | None:
    if value == "@-":
        return sys.stdin.read()
    return value


def _parse_json_object(text: str, flag: str) -> str:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{flag}: invalid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{flag}: expected a JSON object")
    return json.dumps(value)


def _cmd_whoami(conn: psycopg.Connection, _args: argparse.Namespace) -> Any:
    return conn.execute("SELECT current_user AS role, current_database() AS database").fetchone()


def _cmd_concept_get(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    concept = conn.execute("SELECT * FROM concepts WHERE id = %s", (args.id,)).fetchone()
    if concept is None:
        raise LookupError(f"concept not found: {args.id}")
    return {
        "concept": concept,
        "rungs": conn.execute(
            "SELECT * FROM concept_rungs WHERE concept_id = %s ORDER BY rung", (args.id,)
        ).fetchall(),
        "aliases": conn.execute(
            "SELECT * FROM concept_aliases WHERE concept_id = %s ORDER BY alias", (args.id,)
        ).fetchall(),
        "edges": conn.execute(
            "SELECT * FROM edges WHERE from_concept_id = %s OR to_concept_id = %s ORDER BY id",
            (args.id, args.id),
        ).fetchall(),
        "evidence": conn.execute(
            "SELECT * FROM evidence WHERE target_id = %s "
            "AND target_type IN ('concept', 'concept_rung') ORDER BY id",
            (args.id,),
        ).fetchall(),
    }


def _cmd_concept_list(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    clauses, params = [], []
    for col, val in (("domain", args.domain), ("zoom", args.zoom), ("status", args.status)):
        if val is not None:
            clauses.append(f"{col} = %s")
            params.append(val)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    return conn.execute(f"SELECT * FROM concepts{where} ORDER BY id", params).fetchall()


def _cmd_concept_upsert(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    return conn.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, is_external, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            title = EXCLUDED.title,
            kind = EXCLUDED.kind,
            domain = COALESCE(EXCLUDED.domain, concepts.domain),
            zoom = EXCLUDED.zoom,
            is_external = EXCLUDED.is_external,
            status = EXCLUDED.status
        RETURNING *
        """,
        (args.id, args.title, args.kind, args.domain, args.zoom, args.external, args.status),
    ).fetchone()


def _cmd_rung_upsert(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    return conn.execute(
        """
        INSERT INTO concept_rungs (concept_id, rung, summary, status)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (concept_id, rung) DO UPDATE SET
            summary = EXCLUDED.summary, status = EXCLUDED.status
        RETURNING *
        """,
        (args.concept_id, args.rung, _text_arg(args.summary), args.status),
    ).fetchone()


def _cmd_edge_upsert(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    return conn.execute(
        """
        INSERT INTO edges
            (from_concept_id, kind, from_rung, to_concept_id, to_rung, clause_id, weight, status, note)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (from_concept_id, kind, from_rung, to_concept_id, to_rung, clause_id)
        DO UPDATE SET
            weight = COALESCE(EXCLUDED.weight, edges.weight),
            status = EXCLUDED.status,
            note = COALESCE(EXCLUDED.note, edges.note)
        RETURNING *
        """,
        (
            args.from_id, args.kind, args.from_rung, args.to_id, args.to_rung,
            args.clause_id, args.weight, args.status, _text_arg(args.note),
        ),
    ).fetchone()


def _cmd_evidence_add(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    return conn.execute(
        """
        INSERT INTO evidence
            (target_type, target_id, target_rung, supersedes_id,
             source_kind, source_ref, quote, alignment, verdict, note)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (
            args.target_type, args.target_id, args.target_rung, args.supersedes_id,
            args.source_kind, args.source_ref, args.quote, args.alignment,
            args.verdict, _text_arg(args.note),
        ),
    ).fetchone()


def _cmd_prereq_floor(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    if not (0 <= args.rung <= 4):
        raise ValueError(f"--rung must be between 0 and 4, got {args.rung}")
    if conn.execute("SELECT 1 FROM concepts WHERE id = %s", (args.concept_id,)).fetchone() is None:
        raise LookupError(f"concept not found: {args.concept_id}")
    rows = conn.execute(
        PREREQ_FLOOR_SQL,
        {"concept_id": args.concept_id, "rung": args.rung, "include_retired": args.include_retired},
    ).fetchall()
    has_cycle = bool(rows[0]["has_cycle"]) if rows else False
    floors = [
        {
            k: row[k]
            for k in (
                "concept_id",
                "title",
                "domain",
                "is_external",
                "status",
                "is_provisional",
                "min_rung",
                "min_depth",
                "learner_state",
                "latest_event_type",
                "latest_score",
                "latest_status_band",
                "latest_verdict",
            )
        }
        for row in rows
        if row["concept_id"] is not None
    ]
    return {"concept_id": args.concept_id, "rung": args.rung, "has_cycle": has_cycle, "floors": floors}


def _cmd_item_upsert(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    return conn.execute(
        """
        INSERT INTO items
            (id, concept_id, rung, atomicity, kind, prompt_md, anki_sync_eligible, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            concept_id = EXCLUDED.concept_id, rung = EXCLUDED.rung,
            atomicity = EXCLUDED.atomicity, kind = EXCLUDED.kind,
            prompt_md = EXCLUDED.prompt_md,
            anki_sync_eligible = EXCLUDED.anki_sync_eligible,
            status = EXCLUDED.status
        RETURNING *
        """,
        (args.id, args.concept, args.rung, args.atomicity, args.kind, _text_arg(args.prompt), args.anki_eligible, args.status),
    ).fetchone()


def _cmd_key_upsert(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    spec = _parse_json_object(args.spec, "--spec")
    return conn.execute(
        """
        INSERT INTO item_keys (item_id, verifier_kind, key_md, verifier_spec)
        VALUES (%s, %s, %s, %s::jsonb)
        ON CONFLICT (item_id) DO UPDATE SET
            verifier_kind = EXCLUDED.verifier_kind,
            key_md = EXCLUDED.key_md,
            verifier_spec = EXCLUDED.verifier_spec
        RETURNING *
        """,
        (args.item_id, args.verifier, _text_arg(args.key), spec),
    ).fetchone()


def _cmd_item_get(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    item = conn.execute("SELECT * FROM items WHERE id = %s", (args.id,)).fetchone()
    if item is None:
        raise LookupError(f"item not found: {args.id}")
    if args.with_key:
        item["key"] = conn.execute("SELECT * FROM item_keys WHERE item_id = %s", (args.id,)).fetchone()
    return item


def _cmd_event_add(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    payload_dict = json.loads(_parse_json_object(args.payload, "--payload"))
    latency_ms = args.latency_ms
    if args.presented_at:
        presented_dt = datetime.fromisoformat(args.presented_at)
        if presented_dt.tzinfo is None:
            presented_dt = presented_dt.replace(tzinfo=timezone.utc)
        now_utc = datetime.now(timezone.utc)
        delta_ms = int((now_utc - presented_dt).total_seconds() * 1000)
        payload_dict["presented_at"] = presented_dt.isoformat()
        if latency_ms is None:
            if 0 <= delta_ms <= ASYNC_GAP_THRESHOLD_MS:
                latency_ms = delta_ms
            elif delta_ms > ASYNC_GAP_THRESHOLD_MS:
                payload_dict["async_gap"] = True
                payload_dict["elapsed_s"] = round(delta_ms / 1000.0, 1)
    payload = json.dumps(payload_dict)
    return conn.execute(
        """
        INSERT INTO study_events
            (event_type, concept_id, rung, item_id, goal_id, domain_spec_id, method_id,
             score, verdict, status_band, latency_ms, idempotency_key, payload)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        RETURNING *
        """,
        (
            args.event_type, args.concept, args.rung, args.item, args.goal,
            args.domain_spec, args.method, args.score, args.verdict,
            args.status_band, latency_ms, args.idempotency_key, payload,
        ),
    ).fetchone()


def _cmd_event_list(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    clauses, params = [], []
    for col, val in (("concept_id", args.concept), ("item_id", args.item), ("event_type", args.event_type)):
        if val is not None:
            clauses.append(f"{col} = %s")
            params.append(val)
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(args.limit)
    return conn.execute(
        f"SELECT * FROM study_events{where} ORDER BY occurred_at DESC, id DESC LIMIT %s", params
    ).fetchall()


def _cmd_due_reviews(conn: psycopg.Connection, args: argparse.Namespace) -> Any:
    return conn.execute(
        """
        SELECT
            rs.concept_id,
            c.title,
            c.domain,
            rs.rung,
            rs.state,
            rs.lifecycle_state,
            rs.stability,
            rs.difficulty,
            rs.reps,
            rs.lapses,
            rs.implicit_credit_count,
            rs.due_at,
            rs.last_review_at,
            COALESCE((
                SELECT COUNT(DISTINCT (child_rs.concept_id, child_rs.rung))
                FROM review_state child_rs
                JOIN concepts cc ON cc.id = child_rs.concept_id
                WHERE cc.status <> 'retired'
                  AND child_rs.lifecycle_state = 'active'
                  AND child_rs.due_at <= COALESCE(%(as_of)s::timestamptz, now())
                  AND (
                      (
                          child_rs.concept_id = rs.concept_id
                          AND child_rs.rung < rs.rung
                      )
                      OR EXISTS (
                          SELECT 1
                          FROM edges e
                          WHERE e.from_concept_id = rs.concept_id
                            AND e.to_concept_id = child_rs.concept_id
                            AND e.kind IN ('encompasses', 'requires')
                            AND e.status <> 'retired'
                            AND (e.from_rung IS NULL OR e.from_rung <= rs.rung)
                            AND (e.to_rung IS NULL OR e.to_rung = child_rs.rung)
                      )
                  )
            ), 0) AS encompassed_due_count
        FROM review_state rs
        JOIN concepts c ON c.id = rs.concept_id
        WHERE c.status <> 'retired'
          AND rs.lifecycle_state = 'active'
          AND rs.due_at <= COALESCE(%(as_of)s::timestamptz, now())
          AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
        ORDER BY encompassed_due_count DESC, rs.due_at ASC, rs.concept_id ASC, rs.rung ASC
        LIMIT %(limit)s
        """,
        {"domain": args.domain, "as_of": args.as_of, "limit": args.limit},
    ).fetchall()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Role-aware study database CLI")
    parser.add_argument("--role", default=os.environ.get("STUDY_DB_ROLE", "agent"))
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("whoami").set_defaults(func=_cmd_whoami)

    p = sub.add_parser("concept-get")
    p.add_argument("id")
    p.set_defaults(func=_cmd_concept_get)

    p = sub.add_parser("concept-list")
    p.add_argument("--domain")
    p.add_argument("--zoom", type=int)
    p.add_argument("--status")
    p.set_defaults(func=_cmd_concept_list)

    p = sub.add_parser("concept-upsert")
    p.add_argument("id")
    p.add_argument("--title", required=True)
    p.add_argument("--kind", default="concept")
    p.add_argument("--domain")
    p.add_argument("--zoom", type=int, default=1)
    p.add_argument("--external", action="store_true")
    p.add_argument("--status", default="model_only")
    p.set_defaults(func=_cmd_concept_upsert)

    p = sub.add_parser("rung-upsert")
    p.add_argument("concept_id")
    p.add_argument("rung", type=int)
    p.add_argument("--summary", required=True)
    p.add_argument("--status", default="model_only")
    p.set_defaults(func=_cmd_rung_upsert)

    p = sub.add_parser("edge-upsert")
    p.add_argument("from_id")
    p.add_argument("kind")
    p.add_argument("to_id")
    p.add_argument("--from-rung", type=int)
    p.add_argument("--to-rung", type=int)
    p.add_argument("--clause-id", type=int, default=0)
    p.add_argument("--weight", type=float)
    p.add_argument("--status", default="model_only")
    p.add_argument("--note")
    p.set_defaults(func=_cmd_edge_upsert)

    p = sub.add_parser("evidence-add")
    p.add_argument("target_type")
    p.add_argument("target_id")
    p.add_argument("--source-kind", required=True)
    p.add_argument("--source-ref", required=True)
    p.add_argument("--target-rung", type=int)
    p.add_argument("--supersedes-id", type=int)
    p.add_argument("--quote")
    p.add_argument("--alignment", default="inferred")
    p.add_argument("--verdict")
    p.add_argument("--note")
    p.set_defaults(func=_cmd_evidence_add)

    p = sub.add_parser("prereq-floor")
    p.add_argument("concept_id")
    p.add_argument("--rung", type=int, required=True)
    p.add_argument("--include-retired", action="store_true")
    p.set_defaults(func=_cmd_prereq_floor)

    p = sub.add_parser("item-upsert")
    p.add_argument("id")
    p.add_argument("--concept", required=True)
    p.add_argument("--rung", type=int, required=True)
    p.add_argument("--atomicity", required=True)
    p.add_argument("--kind", required=True)
    p.add_argument("--prompt", required=True)
    p.add_argument("--anki-eligible", action="store_true")
    p.add_argument("--status", default="active")
    p.set_defaults(func=_cmd_item_upsert)

    p = sub.add_parser("key-upsert")
    p.add_argument("item_id")
    p.add_argument("--verifier", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--spec", default="{}")
    p.set_defaults(func=_cmd_key_upsert)

    p = sub.add_parser("item-get")
    p.add_argument("id")
    p.add_argument("--with-key", action="store_true")
    p.set_defaults(func=_cmd_item_get)

    p = sub.add_parser("event-add")
    p.add_argument("event_type")
    p.add_argument("--concept")
    p.add_argument("--rung", type=int)
    p.add_argument("--item")
    p.add_argument("--goal")
    p.add_argument("--domain-spec")
    p.add_argument("--method")
    p.add_argument("--score", type=float)
    p.add_argument("--verdict")
    p.add_argument("--status-band")
    p.add_argument("--latency-ms", type=int)
    p.add_argument("--presented-at", help="ISO-8601 timestamp when item was presented (computes capped latency_ms or flags async_gap)")
    p.add_argument("--idempotency-key")
    p.add_argument("--payload", default="{}")
    p.set_defaults(func=_cmd_event_add)

    p = sub.add_parser("event-list")
    p.add_argument("--concept")
    p.add_argument("--item")
    p.add_argument("--event-type")
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=_cmd_event_list)

    p = sub.add_parser("due-reviews")
    p.add_argument("--domain")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--as-of", help="ISO-8601 timestamp (default: now())")
    p.set_defaults(func=_cmd_due_reviews)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with connect_role(args.role, db=args.db, url=args.url) as conn:
            result = args.func(conn, args)
        _dump(result)
        return 0
    except (psycopg.Error, LookupError, ValueError) as exc:
        code = getattr(exc, "sqlstate", None) or type(exc).__name__
        _dump({"error": str(exc), "code": code}, stream=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

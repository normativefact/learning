#!/usr/bin/env python3
"""Background Postgres FSRS scheduler for non-atomic (concept, rung) checks.

Connects strictly as the least-privilege ``study_scheduler`` role (never
superuser, never touches ``item_keys``). Incrementally folds ``grade`` events
from ``study_events`` (excluding ``atomic`` Anki items) into ``review_state``
using the official FSRS-6 ``fsrs`` library.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

import fsrs
import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

SCHEDULER_ROLE = "study_scheduler"

UNPROCESSED_GRADES_SQL = """
SELECT
    e.id,
    e.occurred_at,
    e.concept_id,
    e.rung,
    e.score,
    e.verdict,
    e.status_band,
    c.domain
FROM study_events e
JOIN concepts c ON c.id = e.concept_id
LEFT JOIN items i ON i.id = e.item_id
LEFT JOIN review_state rs
  ON rs.concept_id = e.concept_id
 AND rs.rung = e.rung
WHERE e.event_type = 'grade'
  AND e.concept_id IS NOT NULL
  AND e.rung IS NOT NULL
  AND c.status <> 'retired'
  AND (i.atomicity IS NULL OR i.atomicity = 'non_atomic')
  AND (rs.last_event_id IS NULL OR e.id > rs.last_event_id)
  AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
ORDER BY e.occurred_at ASC, e.id ASC
"""

DUE_REVIEWS_SQL = """
SELECT
    rs.concept_id,
    c.title,
    c.domain,
    rs.rung,
    rs.state,
    rs.stability,
    rs.difficulty,
    rs.reps,
    rs.lapses,
    rs.due_at,
    rs.last_review_at,
    rs.fsrs_card,
    COALESCE((
        SELECT COUNT(*)
        FROM edges e
        WHERE e.to_concept_id = rs.concept_id
          AND e.kind = 'requires'
          AND e.status <> 'retired'
    ), 0) AS dependents_count
FROM review_state rs
JOIN concepts c ON c.id = rs.concept_id
WHERE c.status <> 'retired'
  AND rs.due_at <= %(as_of)s
  AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
ORDER BY dependents_count DESC, rs.due_at ASC, rs.concept_id ASC, rs.rung ASC
LIMIT %(limit)s
"""


def connect_scheduler(db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    """Open a direct Postgres connection as ``study_scheduler``."""
    base = url or f"postgresql://{SCHEDULER_ROLE}@127.0.0.1:5432/{db}"
    conninfo = make_conninfo(base, user=SCHEDULER_ROLE)
    return psycopg.connect(conninfo, row_factory=dict_row)


def grade_to_rating(
    *,
    score: float | None = None,
    status_band: str | None = None,
    verdict: str | None = None,
) -> fsrs.Rating:
    """Map a study_events grade row to an FSRS Rating."""
    if score is not None:
        if score < 0.50:
            return fsrs.Rating.Again
        if score < 0.85:
            return fsrs.Rating.Hard
        if score < 0.98:
            return fsrs.Rating.Good
        return fsrs.Rating.Easy

    if status_band == "red" or verdict in ("incorrect", "empty", "not_demonstrated"):
        return fsrs.Rating.Again
    if status_band == "orange" or verdict == "partial":
        return fsrs.Rating.Hard
    if status_band == "green" or verdict == "correct":
        return fsrs.Rating.Good
    return fsrs.Rating.Hard


def _parse_as_of(value: str | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def sync_reviews(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fold unprocessed non-atomic grade events into review_state."""
    scheduler = fsrs.Scheduler()
    events = conn.execute(UNPROCESSED_GRADES_SQL, {"domain": domain}).fetchall()

    state_cache: dict[tuple[str, int], dict[str, Any]] = {}
    updates: list[dict[str, Any]] = []

    for ev in events:
        key = (ev["concept_id"], int(ev["rung"]))
        if key not in state_cache:
            existing = conn.execute(
                "SELECT * FROM review_state WHERE concept_id = %s AND rung = %s",
                key,
            ).fetchone()
            if existing is not None:
                card = fsrs.Card.from_dict(existing["fsrs_card"])
                reps = int(existing["reps"])
                lapses = int(existing["lapses"])
            else:
                card = fsrs.Card()
                reps = 0
                lapses = 0
            state_cache[key] = {"card": card, "reps": reps, "lapses": lapses}

        entry = state_cache[key]
        card = entry["card"]
        rating = grade_to_rating(
            score=ev["score"],
            status_band=ev["status_band"],
            verdict=ev["verdict"],
        )
        review_dt: datetime = ev["occurred_at"]
        if review_dt.tzinfo is None:
            review_dt = review_dt.replace(tzinfo=timezone.utc)

        prev_state = card.state
        updated_card, _review_log = scheduler.review_card(card, rating, review_dt)
        entry["card"] = updated_card
        entry["reps"] += 1
        if rating == fsrs.Rating.Again and (prev_state == fsrs.State.Review or entry["reps"] > 1):
            entry["lapses"] += 1

        card_dict = updated_card.to_dict()
        state_name = updated_card.state.name.lower()

        if not dry_run:
            conn.execute(
                """
                INSERT INTO review_state (
                    concept_id, rung, stability, difficulty, due_at,
                    last_review_at, reps, lapses, state, last_event_id, fsrs_card
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (concept_id, rung) DO UPDATE SET
                    stability = EXCLUDED.stability,
                    difficulty = EXCLUDED.difficulty,
                    due_at = EXCLUDED.due_at,
                    last_review_at = EXCLUDED.last_review_at,
                    reps = EXCLUDED.reps,
                    lapses = EXCLUDED.lapses,
                    state = EXCLUDED.state,
                    last_event_id = EXCLUDED.last_event_id,
                    fsrs_card = EXCLUDED.fsrs_card
                """,
                (
                    key[0],
                    key[1],
                    updated_card.stability,
                    updated_card.difficulty,
                    updated_card.due,
                    updated_card.last_review,
                    entry["reps"],
                    entry["lapses"],
                    state_name,
                    ev["id"],
                    json.dumps(card_dict),
                ),
            )

        updates.append(
            {
                "event_id": ev["id"],
                "concept_id": key[0],
                "rung": key[1],
                "rating": rating.name,
                "state": state_name,
                "stability": updated_card.stability,
                "difficulty": updated_card.difficulty,
                "due_at": updated_card.due.isoformat(),
                "reps": entry["reps"],
                "lapses": entry["lapses"],
            }
        )

    if not dry_run:
        conn.commit()

    return {
        "processed_events": len(updates),
        "updated_rungs": len(state_cache),
        "dry_run": dry_run,
        "updates": updates,
    }


def list_status(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
    as_of: datetime | None = None,
) -> list[dict[str, Any]]:
    """List review_state rows with live FSRS retrievability."""
    now = as_of or datetime.now(timezone.utc)
    scheduler = fsrs.Scheduler()
    rows = conn.execute(
        """
        SELECT rs.*, c.title, c.domain
        FROM review_state rs
        JOIN concepts c ON c.id = rs.concept_id
        WHERE c.status <> 'retired'
          AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
        ORDER BY rs.due_at ASC, rs.concept_id ASC, rs.rung ASC
        """,
        {"domain": domain},
    ).fetchall()

    out = []
    for row in rows:
        card = fsrs.Card.from_dict(row["fsrs_card"])
        ret = scheduler.get_card_retrievability(card, current_datetime=now)
        out.append(
            {
                "concept_id": row["concept_id"],
                "title": row["title"],
                "domain": row["domain"],
                "rung": row["rung"],
                "state": row["state"],
                "stability": row["stability"],
                "difficulty": row["difficulty"],
                "retrievability": round(float(ret), 4),
                "reps": row["reps"],
                "lapses": row["lapses"],
                "due_at": row["due_at"],
                "last_review_at": row["last_review_at"],
                "last_event_id": row["last_event_id"],
            }
        )
    return out


def list_due(
    conn: psycopg.Connection,
    *,
    domain: str | None = None,
    limit: int = 10,
    as_of: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return overdue (concept, rung) reviews ordered prerequisite-first then most overdue."""
    now = as_of or datetime.now(timezone.utc)
    scheduler = fsrs.Scheduler()
    rows = conn.execute(
        DUE_REVIEWS_SQL,
        {"domain": domain, "as_of": now, "limit": limit},
    ).fetchall()
    out = []
    for row in rows:
        card = fsrs.Card.from_dict(row["fsrs_card"])
        ret = scheduler.get_card_retrievability(card, current_datetime=now)
        out.append(
            {
                "concept_id": row["concept_id"],
                "title": row["title"],
                "domain": row["domain"],
                "rung": row["rung"],
                "state": row["state"],
                "stability": row["stability"],
                "difficulty": row["difficulty"],
                "retrievability": round(float(ret), 4),
                "reps": row["reps"],
                "lapses": row["lapses"],
                "due_at": row["due_at"],
                "last_review_at": row["last_review_at"],
                "dependents_count": row["dependents_count"],
            }
        )
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Background Postgres FSRS scheduler")
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="Fold unprocessed non-atomic grade events into review_state")
    p_sync.add_argument("--domain")
    p_sync.add_argument("--dry-run", action="store_true")

    p_status = sub.add_parser("status", help="Show tracked FSRS review_state rows")
    p_status.add_argument("--domain")
    p_status.add_argument("--as-of", help="ISO-8601 timestamp (default: now UTC)")

    p_due = sub.add_parser("due", help="List overdue conceptual reviews")
    p_due.add_argument("--domain")
    p_due.add_argument("--limit", type=int, default=10)
    p_due.add_argument("--as-of", help="ISO-8601 timestamp (default: now UTC)")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with connect_scheduler(args.db, args.url) as conn:
            if args.command == "sync":
                result = sync_reviews(conn, domain=args.domain, dry_run=args.dry_run)
            elif args.command == "status":
                result = list_status(conn, domain=args.domain, as_of=_parse_as_of(args.as_of))
            elif args.command == "due":
                result = list_due(
                    conn,
                    domain=args.domain,
                    limit=args.limit,
                    as_of=_parse_as_of(args.as_of),
                )
            else:
                raise ValueError(f"unknown command: {args.command}")
        print(json.dumps(result, indent=2, default=str))
        return 0
    except (psycopg.Error, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

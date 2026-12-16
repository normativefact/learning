#!/usr/bin/env python3
"""AnkiConnect bridge for opt-in atomic study items.

Connects directly to Postgres as the least-privilege `study_sync` role (never
superuser, never SET ROLE) and communicates with local AnkiConnect over HTTP
using only the Python standard library.

Subcommands:
  status  Report eligible/synced item counts in Postgres and AnkiConnect health
  push    Push unsynced eligible atomic items to Anki and record anki_note_id
  pull    Pull Anki review stats for synced notes into study_events(anki_sync)
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

DEFAULT_ANKI_URL = "http://127.0.0.1:8765"


class AnkiConnectError(RuntimeError):
    """Raised when AnkiConnect is unreachable or returns an error."""


def connect_sync(db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    """Open a direct Postgres connection strictly as study_sync."""
    base = url or f"postgresql://study_sync@127.0.0.1:5432/{db}"
    conninfo = make_conninfo(base, user="study_sync")
    return psycopg.connect(conninfo, row_factory=dict_row)


def anki_invoke(anki_url: str, action: str, params: dict[str, Any] | None = None, *, timeout: float = 5.0) -> Any:
    payload = json.dumps({"action": action, "version": 6, "params": params or {}}).encode("utf-8")
    req = urllib.request.Request(anki_url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise AnkiConnectError(f"AnkiConnect {action} failed at {anki_url}: {exc}") from exc
    if not isinstance(body, dict) or "error" not in body or "result" not in body:
        raise AnkiConnectError(f"Unexpected AnkiConnect response for {action}: {body!r}")
    if body["error"] is not None:
        raise AnkiConnectError(f"AnkiConnect {action} error: {body['error']}")
    return body["result"]


def md_to_anki_html(text: str) -> str:
    """Convert lightweight Markdown into safe HTML for Anki card fields."""
    escaped = html.escape(text.strip(), quote=False)
    escaped = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", escaped)
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", escaped) if p.strip()]
    if not paragraphs:
        return ""
    return "".join(f"<p>{p.replace(chr(10), '<br>')}</p>" for p in paragraphs)


def _sanitize_tag(raw: str) -> str:
    return re.sub(r"\s+", "_", raw.strip())


def _build_note(row: dict[str, Any], *, deck_prefix: str, model_name: str) -> dict[str, Any]:
    domain = row["domain"] or "general"
    deck_name = f"{deck_prefix}::{domain}"
    front = md_to_anki_html(row["prompt_md"])
    back_body = md_to_anki_html(row["key_md"])
    footer = (
        f"<hr><small>{html.escape(row['concept_title'])} "
        f"(<code>{html.escape(row['concept_id'])}</code> · R{row['rung']})</small>"
    )
    tags = [
        "study",
        _sanitize_tag(f"domain:{domain}"),
        _sanitize_tag(f"concept:{row['concept_id']}"),
        f"rung:R{row['rung']}",
        _sanitize_tag(f"item:{row['id']}"),
    ]
    return {
        "deckName": deck_name,
        "modelName": model_name,
        "fields": {"Front": front, "Back": back_body + footer},
        "options": {"allowDuplicate": False},
        "tags": tags,
    }


def _cmd_status(conn: psycopg.Connection, args: argparse.Namespace) -> dict[str, Any]:
    counts = conn.execute(
        """
        SELECT
            COUNT(*) FILTER (
                WHERE i.atomicity = 'atomic' AND i.anki_sync_eligible
                  AND i.status = 'active' AND i.anki_note_id IS NULL
                  AND c.status <> 'retired'
            ) AS pending_push,
            COUNT(*) FILTER (WHERE i.anki_note_id IS NOT NULL) AS synced_items
        FROM items i
        JOIN concepts c ON c.id = i.concept_id
        WHERE (%(domain)s::text IS NULL OR c.domain = %(domain)s)
        """,
        {"domain": args.domain},
    ).fetchone()
    sync_events = conn.execute(
        "SELECT COUNT(*) AS n FROM study_events WHERE event_type = 'anki_sync'"
    ).fetchone()["n"]

    anki_reachable = False
    anki_version = None
    anki_error = None
    try:
        anki_version = anki_invoke(args.anki_url, "version")
        anki_reachable = True
    except AnkiConnectError as exc:
        anki_error = str(exc)

    return {
        "role": conn.execute("SELECT current_user AS u").fetchone()["u"],
        "database": conn.execute("SELECT current_database() AS d").fetchone()["d"],
        "domain": args.domain,
        "pending_push": counts["pending_push"],
        "synced_items": counts["synced_items"],
        "anki_sync_events": sync_events,
        "anki_url": args.anki_url,
        "anki_reachable": anki_reachable,
        "anki_version": anki_version,
        "anki_error": anki_error,
    }


def _cmd_push(conn: psycopg.Connection, args: argparse.Namespace) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT i.id, i.concept_id, i.rung, i.kind, i.prompt_md,
               c.domain, c.title AS concept_title,
               k.key_md, k.verifier_kind
        FROM items i
        JOIN concepts c ON c.id = i.concept_id
        JOIN item_keys k ON k.item_id = i.id
        WHERE i.atomicity = 'atomic'
          AND i.anki_sync_eligible = TRUE
          AND i.status = 'active'
          AND i.anki_note_id IS NULL
          AND c.status <> 'retired'
          AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
        ORDER BY i.created_at ASC, i.id ASC
        """,
        {"domain": args.domain},
    ).fetchall()

    if args.dry_run:
        prepared = [
            {"item_id": r["id"], "note": _build_note(r, deck_prefix=args.deck_prefix, model_name=args.model)}
            for r in rows
        ]
        return {"dry_run": True, "would_push": len(prepared), "notes": prepared}

    ensured_decks: set[str] = set()
    pushed: list[dict[str, Any]] = []
    for row in rows:
        note = _build_note(row, deck_prefix=args.deck_prefix, model_name=args.model)
        deck = note["deckName"]
        if deck not in ensured_decks:
            anki_invoke(args.anki_url, "createDeck", {"deck": deck})
            ensured_decks.add(deck)
        note_id = int(anki_invoke(args.anki_url, "addNote", {"note": note}))
        conn.execute(
            "UPDATE items SET anki_note_id = %s, anki_synced_at = now() WHERE id = %s",
            (note_id, row["id"]),
        )
        conn.execute(
            """
            INSERT INTO study_events
                (event_type, concept_id, rung, item_id, idempotency_key, payload)
            VALUES ('anki_sync', %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (idempotency_key) DO NOTHING
            """,
            (
                row["concept_id"],
                row["rung"],
                row["id"],
                f"anki_push:{row['id']}:{note_id}",
                json.dumps({"direction": "push", "deck": deck, "anki_note_id": note_id}),
            ),
        )
        conn.commit()
        pushed.append({"item_id": row["id"], "deck": deck, "anki_note_id": note_id})

    return {"dry_run": False, "pushed": len(pushed), "items": pushed}


def _cmd_pull(conn: psycopg.Connection, args: argparse.Namespace) -> dict[str, Any]:
    rows = conn.execute(
        """
        SELECT i.id, i.concept_id, i.rung, i.anki_note_id
        FROM items i
        JOIN concepts c ON c.id = i.concept_id
        WHERE i.anki_note_id IS NOT NULL
          AND (%(domain)s::text IS NULL OR c.domain = %(domain)s)
        ORDER BY i.id ASC
        """,
        {"domain": args.domain},
    ).fetchall()

    if not rows:
        return {"dry_run": args.dry_run, "checked_items": 0, "cards_found": 0, "events_inserted": 0, "events_skipped": 0}

    by_nid = {int(r["anki_note_id"]): r for r in rows}
    query = " OR ".join(f"nid:{nid}" for nid in by_nid)
    card_ids = anki_invoke(args.anki_url, "findCards", {"query": query}) or []
    cards: list[dict[str, Any]] = []
    for i in range(0, len(card_ids), 200):
        batch = anki_invoke(args.anki_url, "cardsInfo", {"cards": card_ids[i : i + 200]}) or []
        cards.extend(batch)

    inserted = 0
    skipped = 0
    preview: list[dict[str, Any]] = []
    for card in cards:
        nid = int(card.get("note", 0))
        item = by_nid.get(nid)
        if item is None:
            continue
        reps = int(card.get("reps", 0))
        if reps <= 0:
            continue
        card_id = int(card.get("cardId", 0))
        lapses = int(card.get("lapses", 0))
        interval = int(card.get("interval", 0))
        factor = card.get("factor")
        queue = card.get("queue")
        idem_key = f"anki_pull:{item['id']}:c{card_id}:r{reps}:l{lapses}:i{interval}"
        payload = {
            "direction": "pull",
            "anki_note_id": nid,
            "card_id": card_id,
            "reps": reps,
            "lapses": lapses,
            "interval_days": interval,
            "ease_factor": factor,
            "queue": queue,
        }
        if args.dry_run:
            preview.append({"item_id": item["id"], "idempotency_key": idem_key, "payload": payload})
            continue
        cur = conn.execute(
            """
            INSERT INTO study_events
                (event_type, concept_id, rung, item_id, idempotency_key, payload)
            VALUES ('anki_sync', %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (idempotency_key) DO NOTHING
            RETURNING id
            """,
            (item["concept_id"], item["rung"], item["id"], idem_key, json.dumps(payload)),
        )
        if cur.fetchone() is not None:
            inserted += 1
        else:
            skipped += 1
    if not args.dry_run:
        conn.commit()

    result: dict[str, Any] = {
        "dry_run": args.dry_run,
        "checked_items": len(rows),
        "cards_found": len(cards),
        "events_inserted": inserted,
        "events_skipped": skipped,
    }
    if args.dry_run:
        result["would_record"] = preview
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AnkiConnect sync bridge (connects as study_sync)")
    parser.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    parser.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    parser.add_argument("--anki-url", default=os.environ.get("ANKI_CONNECT_URL", DEFAULT_ANKI_URL))
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("status")
    p.add_argument("--domain")
    p.set_defaults(func=_cmd_status)

    p = sub.add_parser("push")
    p.add_argument("--domain")
    p.add_argument("--deck-prefix", default="Study")
    p.add_argument("--model", default="Basic")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=_cmd_push)

    p = sub.add_parser("pull")
    p.add_argument("--domain")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=_cmd_pull)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with connect_sync(db=args.db, url=args.url) as conn:
            result = args.func(conn, args)
        print(json.dumps(result, indent=2, default=str))
        return 0
    except (psycopg.Error, AnkiConnectError, ValueError) as exc:
        code = getattr(exc, "sqlstate", None) or type(exc).__name__
        print(json.dumps({"error": str(exc), "code": code}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

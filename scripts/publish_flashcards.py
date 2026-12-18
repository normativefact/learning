#!/usr/bin/env python3
"""One-shot flashcard publisher: lint -> persist to Postgres -> push to Anki.

Hides all Postgres schema, ID generation, item/key upsert, prerequisite concept
bootstrapping, and AnkiConnect syncing behind a single JSON interface so the
`study-flashcards` subagent only writes clean `{front, back, prereq?}` cards.

Example usage (from LearningVault/):
    uv run --project .. python ../scripts/publish_flashcards.py \
      --concept roof-measurement:t1-a1-pinhole-se3-scale \
      --rung 2 \
      --cards @- <<'JSON'
    [
      {
        "front": "In the pinhole extrinsic transform $X_C = R X_W + t$, what formula gives the world-frame camera centre $C_W$?",
        "back": "$$C_W = -R^\\top t$$\n\n- Found by setting $X_C = 0$.\n- Trap: $t$ is the world origin in camera coordinates, not the camera position."
      },
      {
        "prereq": true,
        "topic": "linear-algebra",
        "front": "For compatible matrices $A$ and $B$, how does transposition distribute over $(AB)^\\top$?",
        "back": "$$(AB)^\\top = B^\\top A^\\top$$\n\n- Factor order reverses under transposition."
      }
    ]
    JSON
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
from pathlib import Path
from typing import Any

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from flashcard_lint import lint_flashcard  # noqa: E402
from sync_anki import (  # noqa: E402
    DEFAULT_ANKI_URL,
    DEFAULT_PREREQ_SUBDECK,
    AnkiConnectError,
    FlashcardLintError,
    _build_note,
    _resolve_deck_name,
    anki_invoke,
)

CONCEPT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9:_-]*$")
VALID_VERIFIERS = {"exact", "sympy", "numeric", "choice", "rubric"}


def _connect_role(role: str, *, db: str = "study_dev", url: str | None = None) -> psycopg.Connection:
    base = url or f"postgresql://{role}@127.0.0.1:5432/{db}"
    conninfo = make_conninfo(base, user=role)
    return psycopg.connect(conninfo, row_factory=dict_row)


def _read_arg(val: str) -> str:
    if val == "@-":
        return sys.stdin.read()
    if val.startswith("@"):
        return Path(val[1:]).read_text(encoding="utf-8")
    return val


def _slugify(raw: str, fallback: str = "prerequisites") -> str:
    slug = re.sub(r"[^a-z0-9_-]+", "-", raw.strip().lower()).strip("-_")
    return slug or fallback


def _title_from_slug(slug: str, domain: str) -> str:
    if slug == "prerequisites":
        return f"{domain.replace('-', ' ').title()} Prerequisites"
    return slug.replace("-", " ").replace("_", " ").title()


def _infer_verifier(back: str) -> str:
    if "$" in back or r"\(" in back or r"\[" in back:
        return "sympy"
    return "exact"


def _normalize_cards(
    raw_cards: Any,
    *,
    default_concept: str,
    default_rung: int,
    default_prereq_domain: str,
) -> list[dict[str, Any]]:
    if isinstance(raw_cards, dict) and "cards" in raw_cards and isinstance(raw_cards["cards"], list):
        raw_list = raw_cards["cards"]
    elif isinstance(raw_cards, dict):
        raw_list = [raw_cards]
    elif isinstance(raw_cards, list):
        raw_list = raw_cards
    else:
        raise ValueError("cards JSON must be an object, a list of objects, or {'cards': [...]}")

    if not raw_list:
        raise ValueError("cards list is empty")

    if not CONCEPT_ID_RE.match(default_concept):
        raise ValueError(f"invalid --concept id: {default_concept!r}")
    if not (0 <= default_rung <= 4):
        raise ValueError(f"--rung must be between 0 and 4, got {default_rung}")

    prereq_domain_default = _slugify(default_prereq_domain, fallback="math")

    normalized: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_list):
        if not isinstance(entry, dict):
            raise ValueError(f"card[{idx}] must be a JSON object")

        front = entry.get("front")
        back = entry.get("back")
        if not isinstance(front, str) or not front.strip():
            raise ValueError(f"card[{idx}] missing non-empty string 'front'")
        if not isinstance(back, str) or not back.strip():
            raise ValueError(f"card[{idx}] missing non-empty string 'back'")

        is_prereq = bool(entry.get("prereq", False))
        card_rung_raw = entry.get("rung")
        if card_rung_raw is None:
            rung = 1 if is_prereq else default_rung
        else:
            if isinstance(card_rung_raw, bool) or not isinstance(card_rung_raw, int) or not (0 <= card_rung_raw <= 4):
                raise ValueError(f"card[{idx}] 'rung' must be an integer 0..4")
            rung = card_rung_raw

        verifier = entry.get("verifier") or _infer_verifier(back)
        if verifier not in VALID_VERIFIERS:
            raise ValueError(f"card[{idx}] invalid verifier {verifier!r}; expected one of {sorted(VALID_VERIFIERS)}")

        if is_prereq:
            p_domain = _slugify(str(entry.get("prereq_domain") or prereq_domain_default), fallback=prereq_domain_default)
            explicit_concept = entry.get("concept")
            if explicit_concept:
                concept_id = str(explicit_concept).strip()
                if not CONCEPT_ID_RE.match(concept_id):
                    raise ValueError(f"card[{idx}] invalid concept id {concept_id!r}")
                slug_part = concept_id.split(":", 1)[1] if ":" in concept_id else concept_id
                title = str(entry.get("concept_title") or _title_from_slug(slug_part, p_domain))
            else:
                topic_slug = _slugify(str(entry.get("topic") or "prerequisites"), fallback="prerequisites")
                concept_id = f"{p_domain}:{topic_slug}"
                title = str(entry.get("concept_title") or _title_from_slug(topic_slug, p_domain))
        else:
            concept_id = str(entry.get("concept") or default_concept).strip()
            if not CONCEPT_ID_RE.match(concept_id):
                raise ValueError(f"card[{idx}] invalid concept id {concept_id!r}")
            p_domain = None
            title = None

        normalized.append(
            {
                "index": idx,
                "front": front.strip(),
                "back": back.strip(),
                "prereq": is_prereq,
                "prereq_domain": p_domain,
                "concept_id": concept_id,
                "concept_title": title,
                "rung": rung,
                "verifier": verifier,
            }
        )
    return normalized


def _ensure_concepts(
    cards: list[dict[str, Any]],
    *,
    db: str,
    url: str | None,
    dry_run: bool,
) -> dict[str, dict[str, Any]]:
    """Verify domain concepts exist and auto-create missing external prereq concepts via study_agent."""
    needed_ids = sorted({c["concept_id"] for c in cards})
    prereq_specs = {
        c["concept_id"]: (c["concept_title"], c["prereq_domain"])
        for c in cards
        if c["prereq"]
    }

    with _connect_role("study_agent", db=db, url=url) as conn:
        existing_rows = conn.execute(
            "SELECT id, title, domain, is_external, status FROM concepts WHERE id = ANY(%s)",
            (needed_ids,),
        ).fetchall()
        concepts = {r["id"]: dict(r) for r in existing_rows}

        for cid, (title, p_domain) in prereq_specs.items():
            if cid in concepts:
                if not concepts[cid]["is_external"]:
                    raise ValueError(
                        f"prereq card targets concept {cid!r}, which exists with is_external=FALSE"
                    )
                continue
            if dry_run:
                concepts[cid] = {
                    "id": cid,
                    "title": title,
                    "domain": p_domain,
                    "is_external": True,
                    "status": "model_only",
                }
            else:
                row = conn.execute(
                    """
                    INSERT INTO concepts (id, title, kind, domain, zoom, is_external, status)
                    VALUES (%s, %s, 'concept', %s, 1, TRUE, 'model_only')
                    ON CONFLICT (id) DO NOTHING
                    RETURNING id, title, domain, is_external, status
                    """,
                    (cid, title, p_domain),
                ).fetchone()
                if row is None:
                    row = conn.execute(
                        "SELECT id, title, domain, is_external, status FROM concepts WHERE id = %s",
                        (cid,),
                    ).fetchone()
                concepts[cid] = dict(row)

        if not dry_run:
            conn.commit()

    for c in cards:
        cid = c["concept_id"]
        if cid not in concepts:
            raise LookupError(f"domain concept not found in Postgres: {cid!r}")
        if concepts[cid]["status"] == "retired":
            raise ValueError(f"cannot attach flashcards to retired concept: {cid!r}")

    return concepts


def _generate_anki_id(conn: psycopg.Connection, taken: set[str]) -> str:
    for _ in range(32):
        candidate = f"anki-{secrets.token_hex(4)}"
        if candidate in taken:
            continue
        exists = conn.execute("SELECT 1 FROM items WHERE id = %s", (candidate,)).fetchone()
        if exists is None:
            taken.add(candidate)
            return candidate
    raise RuntimeError("failed to generate unique anki item id")


def _persist_cards(
    cards: list[dict[str, Any]],
    *,
    db: str,
    url: str | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Persist cards atomically via study_writer; skip active exact-front duplicates."""
    created: list[dict[str, Any]] = []
    skipped_duplicates: list[dict[str, Any]] = []
    taken_ids: set[str] = set()

    with _connect_role("study_writer", db=db, url=url) as conn:
        for card in cards:
            dup = conn.execute(
                """
                SELECT id, anki_note_id
                FROM items
                WHERE concept_id = %s
                  AND atomicity = 'atomic'
                  AND anki_sync_eligible = TRUE
                  AND status = 'active'
                  AND btrim(prompt_md) = btrim(%s)
                LIMIT 1
                """,
                (card["concept_id"], card["front"]),
            ).fetchone()
            if dup is not None:
                skipped_duplicates.append(
                    {
                        "index": card["index"],
                        "existing_item_id": dup["id"],
                        "concept_id": card["concept_id"],
                        "front": card["front"],
                        "already_synced": dup["anki_note_id"] is not None,
                    }
                )
                continue

            item_id = _generate_anki_id(conn, taken_ids)
            conn.execute(
                """
                INSERT INTO items
                    (id, concept_id, rung, atomicity, kind, prompt_md, anki_sync_eligible, status)
                VALUES (%s, %s, %s, 'atomic', 'flashcard', %s, TRUE, 'active')
                """,
                (item_id, card["concept_id"], card["rung"], card["front"]),
            )
            conn.execute(
                """
                INSERT INTO item_keys (item_id, verifier_kind, key_md, verifier_spec)
                VALUES (%s, %s, %s, '{}'::jsonb)
                """,
                (item_id, card["verifier"], card["back"]),
            )
            created.append({**card, "item_id": item_id})
        conn.commit()

    return created, skipped_duplicates


def _push_item_ids(
    item_ids: list[str],
    *,
    db: str,
    url: str | None,
    anki_url: str,
    deck_prefix: str,
    prereq_subdeck: str,
    model_name: str,
) -> dict[str, Any]:
    """Push specific persisted item IDs to Anki via study_sync; queue gracefully if Anki is offline."""
    if not item_ids:
        return {
            "anki_reachable": None,
            "anki_pushed": 0,
            "anki_queued": 0,
            "pushed_items": [],
            "anki_error": None,
        }

    try:
        anki_invoke(anki_url, "version")
    except AnkiConnectError as exc:
        return {
            "anki_reachable": False,
            "anki_pushed": 0,
            "anki_queued": len(item_ids),
            "pushed_items": [],
            "anki_error": str(exc),
        }

    pushed: list[dict[str, Any]] = []
    ensured_decks: set[str] = set()
    with _connect_role("study_sync", db=db, url=url) as conn:
        rows = conn.execute(
            """
            SELECT i.id, i.concept_id, i.rung, i.kind, i.prompt_md,
                   c.domain, c.title AS concept_title, c.is_external,
                   k.key_md, k.verifier_kind
            FROM items i
            JOIN concepts c ON c.id = i.concept_id
            JOIN item_keys k ON k.item_id = i.id
            WHERE i.id = ANY(%s)
              AND i.anki_note_id IS NULL
              AND i.status = 'active'
            ORDER BY c.is_external DESC, i.created_at ASC, i.id ASC
            """,
            (item_ids,),
        ).fetchall()

        for row in rows:
            note = _build_note(
                row,
                deck_prefix=deck_prefix,
                model_name=model_name,
                prereq_subdeck=prereq_subdeck,
            )
            deck = note["deckName"]
            if deck not in ensured_decks:
                anki_invoke(anki_url, "createDeck", {"deck": deck})
                ensured_decks.add(deck)
            note_id = int(anki_invoke(anki_url, "addNote", {"note": note}))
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

    return {
        "anki_reachable": True,
        "anki_pushed": len(pushed),
        "anki_queued": max(0, len(item_ids) - len(pushed)),
        "pushed_items": pushed,
        "anki_error": None,
    }


def publish_flashcards(
    raw_cards: Any,
    *,
    concept_id: str,
    rung: int,
    prereq_domain: str = "math",
    db: str = "study_dev",
    url: str | None = None,
    anki_url: str = DEFAULT_ANKI_URL,
    deck_prefix: str = "Study",
    prereq_subdeck: str = DEFAULT_PREREQ_SUBDECK,
    model_name: str = "Basic",
    dry_run: bool = False,
    no_push: bool = False,
    allow_lint_errors: bool = False,
) -> dict[str, Any]:
    cards = _normalize_cards(
        raw_cards,
        default_concept=concept_id,
        default_rung=rung,
        default_prereq_domain=prereq_domain,
    )

    # 1. Deterministic lint gate before any DB or Anki side effects.
    lint_results: list[dict[str, Any]] = []
    lint_failures: list[dict[str, Any]] = []
    for card in cards:
        res = lint_flashcard(card["front"], card["back"])
        lint_results.append(res)
        if not res["ok"]:
            lint_failures.append(
                {
                    "index": card["index"],
                    "front": card["front"],
                    "errors": res["errors"],
                }
            )

    if lint_failures and not allow_lint_errors:
        raise FlashcardLintError(lint_failures)

    # 2. Ensure concepts exist (auto-creating missing external prereq concepts).
    concepts = _ensure_concepts(cards, db=db, url=url, dry_run=dry_run)

    if dry_run:
        preview = []
        for card, lint_res in zip(cards, lint_results):
            cinfo = concepts[card["concept_id"]]
            row = {
                "id": f"anki-dryrun-{card['index']}",
                "concept_id": card["concept_id"],
                "concept_title": cinfo["title"],
                "domain": cinfo["domain"],
                "is_external": cinfo["is_external"],
                "rung": card["rung"],
                "prompt_md": card["front"],
                "key_md": card["back"],
            }
            note = _build_note(
                row,
                deck_prefix=deck_prefix,
                model_name=model_name,
                prereq_subdeck=prereq_subdeck,
            )
            preview.append(
                {
                    "index": card["index"],
                    "concept_id": card["concept_id"],
                    "prereq": card["prereq"],
                    "deck": note["deckName"],
                    "front": card["front"],
                    "lint": lint_res,
                }
            )
        return {
            "ok": True,
            "dry_run": True,
            "checked": len(cards),
            "lint_errors": len(lint_failures),
            "would_create": len(cards),
            "cards": preview,
        }

    # 3. Persist atomically in Postgres via study_writer.
    created, skipped_duplicates = _persist_cards(cards, db=db, url=url)

    # 4. Push newly created cards (plus any unsynced matched duplicates) to Anki.
    ids_to_push = [c["item_id"] for c in created] + [
        d["existing_item_id"] for d in skipped_duplicates if not d["already_synced"]
    ]
    if no_push:
        push_res = {
            "anki_reachable": None,
            "anki_pushed": 0,
            "anki_queued": len(ids_to_push),
            "pushed_items": [],
            "anki_error": None,
        }
    else:
        push_res = _push_item_ids(
            ids_to_push,
            db=db,
            url=url,
            anki_url=anki_url,
            deck_prefix=deck_prefix,
            prereq_subdeck=prereq_subdeck,
            model_name=model_name,
        )

    note_id_by_item = {p["item_id"]: p["anki_note_id"] for p in push_res["pushed_items"]}
    deck_counts: dict[str, int] = {}
    published_summary: list[dict[str, Any]] = []
    for card in created:
        cinfo = concepts[card["concept_id"]]
        deck = _resolve_deck_name(cinfo, deck_prefix=deck_prefix, prereq_subdeck=prereq_subdeck)
        deck_counts[deck] = deck_counts.get(deck, 0) + 1
        published_summary.append(
            {
                "item_id": card["item_id"],
                "concept_id": card["concept_id"],
                "prereq": card["prereq"],
                "deck": deck,
                "front": card["front"],
                "anki_note_id": note_id_by_item.get(card["item_id"]),
            }
        )

    return {
        "ok": True,
        "dry_run": False,
        "checked": len(cards),
        "lint_errors": len(lint_failures),
        "created": len(created),
        "skipped_duplicates": len(skipped_duplicates),
        "decks": deck_counts,
        "anki_reachable": push_res["anki_reachable"],
        "anki_pushed": push_res["anki_pushed"],
        "anki_queued": push_res["anki_queued"],
        "anki_error": push_res["anki_error"],
        "cards": published_summary,
        "duplicates": skipped_duplicates,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Lint, persist to Postgres, and push atomic Anki flashcards from simple JSON."
    )
    p.add_argument("--concept", required=True, help="Default domain concept id (<domain>:<slug>)")
    p.add_argument("--rung", type=int, required=True, help="Default rung (0..4) for domain cards")
    p.add_argument(
        "--cards",
        default="@-",
        help="JSON card array (inline, '@-' for stdin [default], or '@path/to/file.json')",
    )
    p.add_argument("--prereq-domain", default="math", help="Default domain for prereq:true cards (default: math)")
    p.add_argument("--db", default=os.environ.get("STUDY_DB_NAME", "study_dev"))
    p.add_argument("--url", default=os.environ.get("STUDY_DB_URL"))
    p.add_argument("--anki-url", default=os.environ.get("ANKI_CONNECT_URL", DEFAULT_ANKI_URL))
    p.add_argument("--deck-prefix", default="Study")
    p.add_argument("--prereq-subdeck", default=DEFAULT_PREREQ_SUBDECK)
    p.add_argument("--model", default="Basic")
    p.add_argument("--dry-run", action="store_true", help="Lint and preview decks without writing DB or Anki")
    p.add_argument("--no-push", action="store_true", help="Persist to Postgres only without pushing to Anki")
    p.add_argument("--allow-lint-errors", action="store_true", help="Bypass lint error blocking")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw_cards = json.loads(_read_arg(args.cards))
        result = publish_flashcards(
            raw_cards,
            concept_id=args.concept,
            rung=args.rung,
            prereq_domain=args.prereq_domain,
            db=args.db,
            url=args.url,
            anki_url=args.anki_url,
            deck_prefix=args.deck_prefix,
            prereq_subdeck=args.prereq_subdeck,
            model_name=args.model,
            dry_run=args.dry_run,
            no_push=args.no_push,
            allow_lint_errors=args.allow_lint_errors,
        )
        print(json.dumps(result, indent=2, default=str))
        return 0
    except FlashcardLintError as exc:
        print(
            json.dumps(
                {"ok": False, "error": str(exc), "code": "FlashcardLintError", "lint_failed": exc.failures},
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1
    except (psycopg.Error, AnkiConnectError, ValueError, LookupError, json.JSONDecodeError) as exc:
        code = getattr(exc, "sqlstate", None) or type(exc).__name__
        print(json.dumps({"ok": False, "error": str(exc), "code": code}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

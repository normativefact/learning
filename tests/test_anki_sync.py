"""Integration tests for migration 002 (study_sync role) and scripts/sync_anki.py."""

from __future__ import annotations

import getpass
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

psycopg = pytest.importorskip("psycopg")
from psycopg.conninfo import make_conninfo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SYNC_ANKI = SCRIPTS / "sync_anki.py"
STUDY_DB = SCRIPTS / "study_db.py"

sys.path.insert(0, str(SCRIPTS))
from db_bootstrap import apply_migrations  # noqa: E402

TEST_DSN = os.environ.get(
    "STUDY_TEST_DATABASE_URL",
    f"postgresql://{getpass.getuser()}@127.0.0.1:5432/study_test",
)

TRUNCATE_SQL = (
    "TRUNCATE TABLE study_events, item_keys, items, evidence, edges, "
    "concept_rungs, concept_aliases, concepts RESTART IDENTITY CASCADE"
)


def _assert_study_test(conn: psycopg.Connection) -> None:
    db = conn.execute("SELECT current_database()").fetchone()[0]
    assert db == "study_test", f"refusing to run destructive test fixture against {db!r}"


@pytest.fixture(scope="module")
def migrated():
    try:
        with psycopg.connect(TEST_DSN) as conn:
            _assert_study_test(conn)
    except psycopg.Error as exc:
        pytest.skip(f"study_test unreachable: {exc}")
    apply_migrations(TEST_DSN)
    return TEST_DSN


@pytest.fixture
def owner(migrated):
    conn = psycopg.connect(migrated)
    _assert_study_test(conn)
    conn.execute(TRUNCATE_SQL)
    conn.commit()
    try:
        yield conn
    finally:
        conn.rollback()
        _assert_study_test(conn)
        conn.execute(TRUNCATE_SQL)
        conn.commit()
        conn.close()


class MockAnkiState:
    def __init__(self) -> None:
        self.next_note_id = 1700000001
        self.decks: list[str] = []
        self.notes: dict[int, dict[str, Any]] = {}
        self.cards: dict[int, dict[str, Any]] = {}


@pytest.fixture
def mock_anki():
    state = MockAnkiState()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            action = body.get("action")
            params = body.get("params") or {}
            result: Any = None
            error: str | None = None

            if action == "version":
                result = 6
            elif action == "createDeck":
                state.decks.append(params["deck"])
                result = len(state.decks)
            elif action == "addNote":
                nid = state.next_note_id
                state.next_note_id += 1
                state.notes[nid] = params["note"]
                cid = nid + 1000
                state.cards[cid] = {
                    "cardId": cid,
                    "note": nid,
                    "reps": 0,
                    "lapses": 0,
                    "interval": 0,
                    "factor": 2500,
                    "queue": 0,
                }
                result = nid
            elif action == "findCards":
                query = params.get("query", "")
                wanted = {int(tok.split("nid:", 1)[1]) for tok in query.split() if tok.startswith("nid:")}
                result = [cid for cid, card in state.cards.items() if card["note"] in wanted]
            elif action == "cardsInfo":
                result = [state.cards[cid] for cid in params.get("cards", []) if cid in state.cards]
            else:
                error = f"unknown action: {action}"

            resp = json.dumps({"result": result, "error": error}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}", state
    finally:
        server.shutdown()
        server.server_close()


def _run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args], text=True, capture_output=True, check=False)


def test_md_to_anki_html_converts_math_to_mathjax_delimiters():
    import sync_anki

    rendered = sync_anki.md_to_anki_html(
        r"Inline $x^2$; scale $1$; display $$a=b$$; price $15,000–$40,000; already \(y^2\)."
    )
    assert r"\(x^2\)" in rendered
    assert r"\(1\)" in rendered
    assert r"\[a=b\]" in rendered
    assert r"\(y^2\)" in rendered
    assert "$15,000–$40,000" in rendered


def test_md_to_anki_html_renders_scannable_lists():
    import sync_anki

    rendered = sync_anki.md_to_anki_html(
        "Intro line\n- first item\n- second item\n\n1. first step\n2. second step"
    )
    assert rendered == (
        "<p>Intro line</p>"
        "<ul><li>first item</li><li>second item</li></ul>"
        "<ol><li>first step</li><li>second step</li></ol>"
    )


def _seed_sample_items(owner: psycopg.Connection) -> None:
    def db_ok(role: str, *args: str) -> None:
        res = _run(STUDY_DB, "--role", role, "--url", TEST_DSN, *args)
        assert res.returncode == 0, res.stderr

    db_ok("agent", "concept-upsert", "prob:bayes", "--title", "Bayes' Rule", "--domain", "prob", "--zoom", "1")
    db_ok("agent", "concept-upsert", "prob:retired", "--title", "Old", "--domain", "prob", "--zoom", "1", "--status", "retired")
    db_ok("agent", "concept-upsert", "ethics:realism", "--title", "Moral Realism", "--domain", "ethics", "--zoom", "1")

    # 1. Eligible active atomic item (should push)
    db_ok("writer", "item-upsert", "a-bayes-1", "--concept", "prob:bayes", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "State `Bayes` **rule**.", "--anki-eligible")
    db_ok("writer", "key-upsert", "a-bayes-1", "--verifier", "exact", "--key", "P(A|B) = P(B|A)P(A)/P(B)")

    # 2. Eligible active atomic item in another domain (for --domain filter test)
    db_ok("writer", "item-upsert", "a-ethics-1", "--concept", "ethics:realism", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "Define moral realism.", "--anki-eligible")
    db_ok("writer", "key-upsert", "a-ethics-1", "--verifier", "rubric", "--key", "Stance-independent moral facts exist.")

    # 3. Atomic but NOT opt-in (must NOT push)
    db_ok("writer", "item-upsert", "a-optout-1", "--concept", "prob:bayes", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "Not opted in.")
    db_ok("writer", "key-upsert", "a-optout-1", "--verifier", "exact", "--key", "No")

    # 4. Non-atomic (must NOT push)
    db_ok("writer", "item-upsert", "na-bayes-1", "--concept", "prob:bayes", "--rung", "1", "--atomicity", "non_atomic", "--kind", "check", "--prompt", "Why does base rate matter?")
    db_ok("writer", "key-upsert", "na-bayes-1", "--verifier", "rubric", "--key", "Prior dominates rare events.")

    # 5. Draft atomic eligible (must NOT push)
    db_ok("writer", "item-upsert", "a-draft-1", "--concept", "prob:bayes", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "Draft card", "--anki-eligible", "--status", "draft")
    db_ok("writer", "key-upsert", "a-draft-1", "--verifier", "exact", "--key", "Draft answer")

    # 6. Retired concept (must NOT push)
    db_ok("writer", "item-upsert", "a-ret-1", "--concept", "prob:retired", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "Retired card", "--anki-eligible")
    db_ok("writer", "key-upsert", "a-ret-1", "--verifier", "exact", "--key", "Retired answer")


def test_study_sync_role_least_privilege_boundaries(owner):
    _seed_sample_items(owner)

    with psycopg.connect(make_conninfo(TEST_DSN, user="study_sync")) as sync_conn:
        assert sync_conn.execute("SELECT current_user").fetchone()[0] == "study_sync"
        assert sync_conn.execute("SELECT key_md FROM item_keys WHERE item_id = 'a-bayes-1'").fetchone()[0].startswith("P(A|B)")

        # Allowed: update only anki_note_id & anki_synced_at and insert anki_sync events.
        sync_conn.execute("UPDATE items SET anki_note_id = 42, anki_synced_at = now() WHERE id = 'a-bayes-1'")
        sync_conn.execute("INSERT INTO study_events (event_type, item_id, payload) VALUES ('anki_sync', 'a-bayes-1', '{}'::jsonb)")
        sync_conn.commit()

        # Forbidden: mutating prompt_md or status on items.
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sync_conn.execute("UPDATE items SET prompt_md = 'tampered' WHERE id = 'a-bayes-1'")
        sync_conn.rollback()

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sync_conn.execute("UPDATE items SET status = 'retired' WHERE id = 'a-bayes-1'")
        sync_conn.rollback()

        # Forbidden: writing concepts or item_keys.
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sync_conn.execute("INSERT INTO concepts (id, title) VALUES ('x:bad', 'Bad')")
        sync_conn.rollback()

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sync_conn.execute("UPDATE item_keys SET key_md = 'hack' WHERE item_id = 'a-bayes-1'")
        sync_conn.rollback()

        # Forbidden: inserting grade or attempt events, or forging actor.
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sync_conn.execute("INSERT INTO study_events (event_type, item_id, verdict) VALUES ('grade', 'a-bayes-1', 'correct')")
        sync_conn.rollback()

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sync_conn.execute("INSERT INTO study_events (event_type, actor, item_id) VALUES ('anki_sync', 'study_grader', 'a-bayes-1')")
        sync_conn.rollback()

    # Verify study_agent is still strictly blocked from item_keys.
    with psycopg.connect(make_conninfo(TEST_DSN, user="study_agent")) as agent_conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            agent_conn.execute("SELECT * FROM item_keys")


def test_sync_anki_status_push_pull_and_idempotency(owner, mock_anki):
    anki_url, state = mock_anki
    _seed_sample_items(owner)

    # 1. Status (also verifies superuser URL is overridden to study_sync).
    st = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "status")
    assert st.returncode == 0, st.stderr
    st_json = json.loads(st.stdout)
    assert st_json["role"] == "study_sync"
    assert st_json["database"] == "study_test"
    assert st_json["pending_push"] == 2
    assert st_json["synced_items"] == 0
    assert st_json["anki_reachable"] is True
    assert st_json["anki_version"] == 6

    # 2. Dry-run push for prob domain does not touch Anki or Postgres.
    dry = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "push", "--domain", "prob", "--dry-run")
    assert dry.returncode == 0, dry.stderr
    dry_json = json.loads(dry.stdout)
    assert dry_json["dry_run"] is True and dry_json["would_push"] == 1
    note = dry_json["notes"][0]["note"]
    assert note["deckName"] == "Study::prob"
    assert "<code>Bayes</code> <b>rule</b>" in note["fields"]["Front"]
    assert "prob:bayes" in note["fields"]["Back"]
    assert len(state.notes) == 0

    # 3. Live push for prob domain pushes only a-bayes-1; second run is idempotent.
    p1 = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "push", "--domain", "prob")
    assert p1.returncode == 0, p1.stderr
    p1_json = json.loads(p1.stdout)
    assert p1_json["pushed"] == 1
    nid = p1_json["items"][0]["anki_note_id"]
    assert state.decks == ["Study::prob"]
    assert nid in state.notes

    p2 = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "push", "--domain", "prob")
    assert p2.returncode == 0, p2.stderr
    assert json.loads(p2.stdout)["pushed"] == 0

    # 4. Pull before any review in Anki skips 0-rep cards.
    pull0 = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "pull", "--domain", "prob")
    assert pull0.returncode == 0, pull0.stderr
    assert json.loads(pull0.stdout)["events_inserted"] == 0

    # 5. Simulate an Anki review, then pull twice (idempotent).
    card = next(c for c in state.cards.values() if c["note"] == nid)
    card["reps"] = 3
    card["lapses"] = 1
    card["interval"] = 7

    pull1 = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "pull", "--domain", "prob")
    assert pull1.returncode == 0, pull1.stderr
    assert json.loads(pull1.stdout)["events_inserted"] == 1

    pull2 = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "pull", "--domain", "prob")
    assert pull2.returncode == 0, pull2.stderr
    p2_pull = json.loads(pull2.stdout)
    assert p2_pull["events_inserted"] == 0 and p2_pull["events_skipped"] == 1

    # Verify events in study_events have actor='study_sync' and event_type='anki_sync'.
    ev_rows = owner.execute(
        "SELECT actor, event_type, payload FROM study_events WHERE item_id = 'a-bayes-1' ORDER BY id"
    ).fetchall()
    assert len(ev_rows) == 2
    assert ev_rows[0][0] == "study_sync" and ev_rows[0][1] == "anki_sync" and ev_rows[0][2]["direction"] == "push"
    assert ev_rows[1][0] == "study_sync" and ev_rows[1][1] == "anki_sync" and ev_rows[1][2]["reps"] == 3

    # 6. Status gracefully reports unreachable AnkiConnect without failing.
    down = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", "http://127.0.0.1:1", "status")
    assert down.returncode == 0, down.stderr
    assert json.loads(down.stdout)["anki_reachable"] is False


def test_sync_anki_prereq_deck_routing_and_lint_gate(owner, mock_anki):
    anki_url, state = mock_anki

    def db_ok(role: str, *args: str) -> None:
        res = _run(STUDY_DB, "--role", role, "--url", TEST_DSN, *args)
        assert res.returncode == 0, res.stderr

    db_ok("agent", "concept-upsert", "roof:pinhole", "--title", "Pinhole Model", "--domain", "roof", "--zoom", "2")
    db_ok("agent", "concept-upsert", "math:linalg", "--title", "Linear Algebra Basics", "--domain", "math", "--zoom", "1", "--external")

    # Clean domain card
    db_ok(
        "writer", "item-upsert", "anki-dom-1",
        "--concept", "roof:pinhole", "--rung", "2", "--atomicity", "atomic",
        "--kind", "flashcard", "--anki-eligible",
        "--prompt", r"In the pinhole extrinsic transform $X_C = R X_W + t$, what formula gives camera centre $C_W$?",
    )
    db_ok(
        "writer", "key-upsert", "anki-dom-1", "--verifier", "sympy",
        "--key", "$$C_W = -R^\\top t$$\n\n- Found by setting $X_C = 0$.",
    )

    # Clean external prerequisite card -> should route to Study::Prerequisites::math
    db_ok(
        "writer", "item-upsert", "anki-pre-1",
        "--concept", "math:linalg", "--rung", "1", "--atomicity", "atomic",
        "--kind", "flashcard", "--anki-eligible",
        "--prompt", r"For compatible matrices $A$ and $B$, what is $(AB)^\top$?",
    )
    db_ok(
        "writer", "key-upsert", "anki-pre-1", "--verifier", "sympy",
        "--key", "$$(AB)^\\top = B^\\top A^\\top$$\n\n- Product order reverses under transposition.",
    )

    # Defective card (deictic + unwrapped math) -> should fail lint and block push
    db_ok(
        "writer", "item-upsert", "anki-bad-1",
        "--concept", "roof:pinhole", "--rung", "2", "--atomicity", "atomic",
        "--kind", "flashcard", "--anki-eligible",
        "--prompt", "Convention used here: write X_C and name each entry with its unit.",
    )
    db_ok(
        "writer", "key-upsert", "anki-bad-1", "--verifier", "exact",
        "--key", "X_C = R X_W + t",
    )

    # 1. Lint subcommand catches the defective card and reports prereq deck path.
    lint_res = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "lint", "--domain", "roof", "--include-prereqs")
    assert lint_res.returncode == 1
    lint_json = json.loads(lint_res.stdout)
    assert lint_json["ok"] is False
    assert lint_json["checked"] == 3
    assert lint_json["failed"] == 1
    by_id = {r["item_id"]: r for r in lint_json["results"]}
    assert by_id["anki-pre-1"]["deck"] == "Study::Prerequisites::math"
    assert by_id["anki-pre-1"]["ok"] is True
    assert by_id["anki-dom-1"]["deck"] == "Study::roof"
    assert by_id["anki-dom-1"]["ok"] is True
    assert by_id["anki-bad-1"]["ok"] is False

    # 2. Live push blocks when lint fails and pushes nothing to Anki.
    blocked = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "push", "--domain", "roof", "--include-prereqs")
    assert blocked.returncode == 1
    err = json.loads(blocked.stderr)
    assert err["code"] == "FlashcardLintError"
    assert len(err["lint_failed"]) == 1 and err["lint_failed"][0]["item_id"] == "anki-bad-1"
    assert len(state.notes) == 0

    # 3. Supersede the bad card; now lint passes and push routes domain + prereq decks cleanly.
    db_ok(
        "writer", "item-upsert", "anki-bad-1",
        "--concept", "roof:pinhole", "--rung", "2", "--atomicity", "atomic",
        "--kind", "flashcard", "--anki-eligible", "--status", "superseded",
        "--prompt", "Convention used here: write X_C and name each entry with its unit.",
    )

    lint_ok = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "lint", "--domain", "roof", "--include-prereqs")
    assert lint_ok.returncode == 0, lint_ok.stdout
    assert json.loads(lint_ok.stdout)["ok"] is True

    pushed = _run(SYNC_ANKI, "--url", TEST_DSN, "--anki-url", anki_url, "push", "--domain", "roof", "--include-prereqs")
    assert pushed.returncode == 0, pushed.stderr
    pushed_json = json.loads(pushed.stdout)
    assert pushed_json["pushed"] == 2
    decks_by_item = {i["item_id"]: i["deck"] for i in pushed_json["items"]}
    assert decks_by_item["anki-dom-1"] == "Study::roof"
    assert decks_by_item["anki-pre-1"] == "Study::Prerequisites::math"
    assert set(state.decks) == {"Study::roof", "Study::Prerequisites::math"}

    # Verify prereq tag is added only on external prerequisite notes.
    notes_by_deck = {n["deckName"]: n for n in state.notes.values()}
    assert "prereq" in notes_by_deck["Study::Prerequisites::math"]["tags"]
    assert "prereq" not in notes_by_deck["Study::roof"]["tags"]


"""Integration tests for scripts/publish_flashcards.py."""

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

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
PUBLISH = SCRIPTS / "publish_flashcards.py"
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
        self.next_note_id = 1800000001
        self.decks: list[str] = []
        self.notes: dict[int, dict[str, Any]] = {}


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
                result = nid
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


def _run(script: Path, *args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


def _seed_domain_concept() -> None:
    res = _run(
        STUDY_DB,
        "--role",
        "agent",
        "--url",
        TEST_DSN,
        "concept-upsert",
        "roof:pinhole",
        "--title",
        "Pinhole Projection",
        "--domain",
        "roof",
        "--zoom",
        "2",
    )
    assert res.returncode == 0, res.stderr


def test_publish_flashcards_end_to_end_and_idempotent_retry(owner, mock_anki):
    anki_url, state = mock_anki
    _seed_domain_concept()

    cards = [
        {
            "front": r"In the pinhole extrinsic transform $X_C = R X_W + t$, what formula gives camera centre $C_W$?",
            "back": "$$C_W = -R^\\top t$$\n\n- Found by setting $X_C = 0$.",
        },
        {
            "prereq": True,
            "topic": "linear-algebra",
            "front": r"For compatible matrices $A$ and $B$, what is $(AB)^\top$?",
            "back": "$$(AB)^\\top = B^\\top A^\\top$$\n\n- Order reverses under transposition.",
        },
    ]

    # 1. Dry-run validates and previews decks without writing DB or Anki.
    dry = _run(
        PUBLISH,
        "--url",
        TEST_DSN,
        "--anki-url",
        anki_url,
        "--concept",
        "roof:pinhole",
        "--rung",
        "2",
        "--dry-run",
        stdin_text=json.dumps(cards),
    )
    assert dry.returncode == 0, dry.stderr
    dry_json = json.loads(dry.stdout)
    assert dry_json["dry_run"] is True
    assert dry_json["would_create"] == 2
    assert {c["deck"] for c in dry_json["cards"]} == {"Study::roof", "Study::Prerequisites::math"}
    assert owner.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0
    assert len(state.notes) == 0

    # 2. Live publish auto-creates math:linear-algebra external concept, persists items+keys, pushes to Anki.
    pub = _run(
        PUBLISH,
        "--url",
        TEST_DSN,
        "--anki-url",
        anki_url,
        "--concept",
        "roof:pinhole",
        "--rung",
        "2",
        stdin_text=json.dumps(cards),
    )
    assert pub.returncode == 0, pub.stderr
    pub_json = json.loads(pub.stdout)
    assert pub_json["ok"] is True
    assert pub_json["created"] == 2
    assert pub_json["skipped_duplicates"] == 0
    assert pub_json["anki_reachable"] is True
    assert pub_json["anki_pushed"] == 2
    assert pub_json["anki_queued"] == 0
    assert pub_json["decks"] == {"Study::roof": 1, "Study::Prerequisites::math": 1}

    # Verify external prereq concept was auto-bootstrapped cleanly.
    ext_row = owner.execute(
        "SELECT id, domain, is_external, status FROM concepts WHERE id = 'math:linear-algebra'"
    ).fetchone()
    assert ext_row == ("math:linear-algebra", "math", True, "model_only")

    # Verify Anki received both notes in the right decks with prereq tag only on math card.
    assert set(state.decks) == {"Study::roof", "Study::Prerequisites::math"}
    notes_by_deck = {n["deckName"]: n for n in state.notes.values()}
    assert "prereq" in notes_by_deck["Study::Prerequisites::math"]["tags"]
    assert "prereq" not in notes_by_deck["Study::roof"]["tags"]
    assert r"\(C_W\)" in notes_by_deck["Study::roof"]["fields"]["Front"]

    # 3. Retrying the exact same batch skips duplicates and does not push again.
    retry = _run(
        PUBLISH,
        "--url",
        TEST_DSN,
        "--anki-url",
        anki_url,
        "--concept",
        "roof:pinhole",
        "--rung",
        "2",
        stdin_text=json.dumps(cards),
    )
    assert retry.returncode == 0, retry.stderr
    retry_json = json.loads(retry.stdout)
    assert retry_json["created"] == 0
    assert retry_json["skipped_duplicates"] == 2
    assert retry_json["anki_pushed"] == 0
    assert len(state.notes) == 2


def test_publish_flashcards_lint_blocks_before_db_or_anki(owner, mock_anki):
    anki_url, state = mock_anki
    _seed_domain_concept()

    bad_cards = [
        {
            "front": "Convention used here: write X_C and name each entry with its unit.",
            "back": "X_C = R X_W + t",
        }
    ]
    res = _run(
        PUBLISH,
        "--url",
        TEST_DSN,
        "--anki-url",
        anki_url,
        "--concept",
        "roof:pinhole",
        "--rung",
        "2",
        stdin_text=json.dumps(bad_cards),
    )
    assert res.returncode == 1
    err = json.loads(res.stderr)
    assert err["code"] == "FlashcardLintError"
    assert len(err["lint_failed"]) == 1
    assert owner.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0
    assert len(state.notes) == 0


def test_publish_flashcards_offline_anki_queues_and_flushes_later(owner, mock_anki):
    anki_url, state = mock_anki
    _seed_domain_concept()

    cards = [
        {
            "prereq": True,
            "front": r"For nonzero vectors $\mathbf{a}$ and $\mathbf{b}$, what dot-product equation tests perpendicularity?",
            "back": "$$\\mathbf{a} \\cdot \\mathbf{b} = 0$$",
        }
    ]

    # Publish while AnkiConnect is unreachable -> succeeds with queued=1, persisted in Postgres.
    res = _run(
        PUBLISH,
        "--url",
        TEST_DSN,
        "--anki-url",
        "http://127.0.0.1:1",
        "--concept",
        "roof:pinhole",
        "--rung",
        "2",
        stdin_text=json.dumps(cards),
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["created"] == 1
    assert out["anki_reachable"] is False
    assert out["anki_pushed"] == 0
    assert out["anki_queued"] == 1
    assert out["cards"][0]["concept_id"] == "math:prerequisites"
    assert out["cards"][0]["deck"] == "Study::Prerequisites::math"

    # Later when Anki is online, sync_anki.py push --include-prereqs flushes it seamlessly.
    flush = _run(
        SYNC_ANKI,
        "--url",
        TEST_DSN,
        "--anki-url",
        anki_url,
        "push",
        "--domain",
        "roof",
        "--include-prereqs",
    )
    assert flush.returncode == 0, flush.stderr
    flush_json = json.loads(flush.stdout)
    assert flush_json["pushed"] == 1
    assert flush_json["items"][0]["deck"] == "Study::Prerequisites::math"
    assert len(state.notes) == 1

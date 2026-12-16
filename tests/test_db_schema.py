"""Postgres core-graph schema tests against study_test (never study_dev)."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

import pytest

psycopg = pytest.importorskip("psycopg")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from db_bootstrap import apply_migrations

TEST_DSN = os.environ.get(
    "STUDY_TEST_DATABASE_URL",
    f"postgresql://{getpass.getuser()}@127.0.0.1:5432/study_test",
)


@pytest.fixture(scope="module")
def migrated():
    try:
        with psycopg.connect(TEST_DSN):
            pass
    except psycopg.Error as exc:
        pytest.skip(f"study_test unreachable: {exc}")
    first = apply_migrations(TEST_DSN)
    second = apply_migrations(TEST_DSN)
    return {"dsn": TEST_DSN, "first": first, "second": second}


@pytest.fixture
def conn(migrated):
    connection = psycopg.connect(migrated["dsn"])
    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


def fails(conn, sql, exc_type=psycopg.Error):
    conn.execute("SELECT 1")  # ensure an outer transaction exists
    with pytest.raises(exc_type):
        with conn.transaction():  # nested => savepoint
            conn.execute(sql)


def test_migrations_idempotent(migrated):
    assert migrated["second"] == []
    assert migrated["first"] in ([], ["001_core_graph.sql"])


def test_graph_alias_and_retired_rules(conn):
    conn.execute("INSERT INTO concepts (id, title, kind) VALUES ('stub', 'Stub', 'custom_domain_node')")
    fails(
        conn,
        "INSERT INTO concepts (id, title, kind) VALUES ('blank-kind', 'Blank', '   ')",
        psycopg.errors.CheckViolation,
    )
    conn.execute("INSERT INTO concepts (id, title, is_external) VALUES ('ext', 'Ext', TRUE)")
    assert conn.execute("SELECT count(*) FROM concept_rungs").fetchone()[0] == 0
    conn.execute(
        "INSERT INTO edges (from_concept_id, from_rung, to_concept_id, to_rung, kind) "
        "VALUES ('stub', 0, 'ext', 2, 'requires')"
    )
    fails(
        conn,
        "INSERT INTO edges (from_concept_id, to_concept_id, kind) VALUES ('stub', 'stub', 'related')",
        psycopg.errors.CheckViolation,
    )
    conn.execute("UPDATE concepts SET status = 'retired' WHERE id = 'stub'")
    conn.execute("INSERT INTO concept_rungs (concept_id, rung, summary, status) VALUES ('stub', 0, 'gist', 'retired')")
    conn.execute("INSERT INTO edges (from_concept_id, to_concept_id, kind, status) VALUES ('ext', 'stub', 'related', 'retired')")
    assert conn.execute("SELECT status FROM concept_rungs WHERE concept_id = 'stub' AND rung = 0").fetchone()[0] == "retired"
    conn.execute("INSERT INTO concept_aliases (alias, concept_id) VALUES ('stub alias', 'stub')")
    fails(
        conn,
        "INSERT INTO concept_aliases (alias, concept_id) VALUES ('Stub Alias', 'stub')",
        psycopg.errors.CheckViolation,
    )
    fails(
        conn,
        "INSERT INTO concept_aliases (alias, concept_id) VALUES (' stub alias ', 'stub')",
        psycopg.errors.CheckViolation,
    )


def test_updated_at_triggers(conn):
    conn.execute("INSERT INTO concepts (id, title, updated_at) VALUES ('trig', 'Trig', TIMESTAMPTZ '2000-01-01 00:00:00+00')")
    conn.execute("UPDATE concepts SET title = 'Trig 2' WHERE id = 'trig'")
    assert conn.execute("SELECT updated_at FROM concepts WHERE id = 'trig'").fetchone()[0].year > 2000
    conn.execute("INSERT INTO concept_rungs (concept_id, rung, summary, updated_at) VALUES ('trig', 0, 'old', TIMESTAMPTZ '2000-01-01 00:00:00+00')")
    conn.execute("UPDATE concept_rungs SET summary = 'new' WHERE concept_id = 'trig' AND rung = 0")
    assert conn.execute("SELECT updated_at FROM concept_rungs WHERE concept_id = 'trig' AND rung = 0").fetchone()[0].year > 2000


def test_evidence_target_rung_invariant(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('ev', 'Ev')")
    conn.execute("INSERT INTO evidence (target_type, target_id, source_kind, source_ref) VALUES ('concept', 'ev', 'model', 'm')")
    conn.execute("INSERT INTO evidence (target_type, target_id, target_rung, source_kind, source_ref) VALUES ('concept_rung', 'ev', 0, 'model', 'm')")
    fails(
        conn,
        "INSERT INTO evidence (target_type, target_id, target_rung, source_kind, source_ref) VALUES ('concept', 'ev', 0, 'model', 'm')",
        psycopg.errors.CheckViolation,
    )
    fails(
        conn,
        "INSERT INTO evidence (target_type, target_id, source_kind, source_ref) VALUES ('concept_rung', 'ev', 'model', 'm')",
        psycopg.errors.CheckViolation,
    )


def test_item_constraints(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('it', 'It')")
    fails(
        conn,
        "INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, anki_sync_eligible) VALUES ('bad', 'it', 0, 'non_atomic', 'check', 'p', TRUE)",
        psycopg.errors.CheckViolation,
    )
    conn.execute("INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, anki_sync_eligible) VALUES ('good', 'it', 0, 'atomic', 'check', 'p', TRUE)")
    conn.execute("INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('flex', 'it', 1, 'atomic', 'custom_kind_v2', 'p')")
    fails(
        conn,
        "INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('blank', 'it', 1, 'atomic', '   ', 'p')",
        psycopg.errors.CheckViolation,
    )


def test_role_study_writer(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('w', 'W')")
    conn.execute("INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('wi', 'w', 0, 'atomic', 'check', 'p')")
    conn.execute("SET LOCAL ROLE study_writer")
    conn.execute("SELECT id FROM concepts")
    conn.execute("SELECT id FROM evidence")
    conn.execute("INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('wi2', 'w', 0, 'atomic', 'check', 'p')")
    conn.execute("INSERT INTO item_keys (item_id, verifier_kind, key_md) VALUES ('wi', 'exact', 'k')")
    conn.execute("UPDATE item_keys SET key_md = 'k2' WHERE item_id = 'wi'")
    fails(
        conn,
        "INSERT INTO evidence (target_type, target_id, source_kind, source_ref) VALUES ('concept', 'w', 'model', 'm')",
        psycopg.errors.InsufficientPrivilege,
    )
    fails(conn, "INSERT INTO study_events (event_type) VALUES ('attempt')", psycopg.errors.InsufficientPrivilege)
    fails(conn, "UPDATE concepts SET title = 'x' WHERE id = 'w'", psycopg.errors.InsufficientPrivilege)
    fails(conn, "DELETE FROM items WHERE id = 'wi'", psycopg.errors.InsufficientPrivilege)


def test_role_study_agent(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('a', 'A')")
    conn.execute("INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('ai', 'a', 0, 'atomic', 'check', 'p')")
    conn.execute("INSERT INTO item_keys (item_id, verifier_kind, key_md) VALUES ('ai', 'exact', 'k')")
    conn.execute("SET LOCAL ROLE study_agent")
    conn.execute("INSERT INTO concepts (id, title) VALUES ('a2', 'A2')")
    conn.execute("UPDATE concepts SET title = 'A3' WHERE id = 'a2'")
    conn.execute("INSERT INTO concept_rungs (concept_id, rung, summary) VALUES ('a', 0, 's')")
    conn.execute("INSERT INTO edges (from_concept_id, to_concept_id, kind) VALUES ('a', 'a2', 'related')")
    conn.execute("INSERT INTO evidence (target_type, target_id, source_kind, source_ref) VALUES ('concept', 'a', 'model', 'm')")
    conn.execute("INSERT INTO concept_aliases (alias, concept_id) VALUES ('alias-a', 'a')")
    conn.execute("DELETE FROM concept_aliases WHERE alias = 'alias-a'")
    conn.execute("SELECT id FROM items")
    conn.execute("INSERT INTO study_events (event_type, concept_id, item_id) VALUES ('attempt', 'a', 'ai')")
    fails(conn, "SELECT * FROM item_keys", psycopg.errors.InsufficientPrivilege)
    fails(
        conn,
        "INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('ai3', 'a', 0, 'atomic', 'check', 'p')",
        psycopg.errors.InsufficientPrivilege,
    )
    fails(conn, "DELETE FROM concepts WHERE id = 'a2'", psycopg.errors.InsufficientPrivilege)
    fails(conn, "UPDATE study_events SET score = 0.5", psycopg.errors.InsufficientPrivilege)
    fails(conn, "DELETE FROM study_events", psycopg.errors.InsufficientPrivilege)


def test_role_study_grader(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('g', 'G')")
    conn.execute("INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md) VALUES ('gi', 'g', 0, 'atomic', 'check', 'p')")
    conn.execute("INSERT INTO item_keys (item_id, verifier_kind, key_md) VALUES ('gi', 'exact', 'k')")
    conn.execute("INSERT INTO evidence (target_type, target_id, source_kind, source_ref) VALUES ('concept', 'g', 'model', 'm')")
    conn.execute("INSERT INTO concept_aliases (alias, concept_id) VALUES ('g-alias', 'g')")
    conn.execute("INSERT INTO concept_rungs (concept_id, rung, summary) VALUES ('g', 0, 's')")
    conn.execute("SET LOCAL ROLE study_grader")
    for table in ("concepts", "concept_aliases", "concept_rungs", "edges", "evidence", "items", "item_keys"):
        conn.execute(f"SELECT 1 FROM {table} LIMIT 1")
    conn.execute("INSERT INTO study_events (event_type, concept_id, item_id, verdict) VALUES ('grade', 'g', 'gi', 'correct')")
    fails(conn, "UPDATE items SET prompt_md = 'x' WHERE id = 'gi'", psycopg.errors.InsufficientPrivilege)
    fails(conn, "INSERT INTO concepts (id, title) VALUES ('g2', 'G2')", psycopg.errors.InsufficientPrivilege)
    fails(conn, "UPDATE item_keys SET key_md = 'x' WHERE item_id = 'gi'", psycopg.errors.InsufficientPrivilege)
    fails(conn, "DELETE FROM evidence", psycopg.errors.InsufficientPrivilege)
    fails(conn, "UPDATE study_events SET score = 0.5", psycopg.errors.InsufficientPrivilege)
    fails(conn, "DELETE FROM study_events", psycopg.errors.InsufficientPrivilege)


def item_sql(item_id, concept_id, status="active"):
    return (
        "INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, status) "
        f"VALUES ('{item_id}', '{concept_id}', 0, 'atomic', 'check', 'p', '{status}')"
    )


def test_rls_blocks_forged_grades_and_actor_spoofing(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('rls', 'Rls')")
    conn.execute(item_sql("rls-i", "rls"))
    conn.execute("SET LOCAL ROLE study_agent")
    row = conn.execute("INSERT INTO study_events (event_type, item_id) VALUES ('attempt', 'rls-i') RETURNING actor")
    assert row.fetchone()[0] == "study_agent"
    denied = psycopg.errors.InsufficientPrivilege
    fails(conn, "INSERT INTO study_events (event_type, item_id, verdict) VALUES ('grade', 'rls-i', 'correct')", denied)
    fails(conn, "INSERT INTO study_events (event_type, actor) VALUES ('attempt', 'study_grader')", denied)
    fails(conn, "INSERT INTO study_events (event_type, verdict) VALUES ('attempt', 'correct')", psycopg.errors.CheckViolation)
    conn.execute("RESET ROLE")
    conn.execute("SET LOCAL ROLE study_grader")
    row = conn.execute("INSERT INTO study_events (event_type, item_id, verdict) VALUES ('grade', 'rls-i', 'correct') RETURNING actor")
    assert row.fetchone()[0] == "study_grader"
    fails(conn, "INSERT INTO study_events (event_type) VALUES ('attempt')", denied)
    fails(conn, "INSERT INTO study_events (event_type, actor) VALUES ('grade', 'study_agent')", denied)


def test_evidence_append_only_for_agent(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('evd', 'Evd')")
    conn.execute("SET LOCAL ROLE study_agent")
    conn.execute("INSERT INTO evidence (target_type, target_id, source_kind, source_ref) VALUES ('concept', 'evd', 'model', 'm')")
    assert conn.execute("SELECT source_kind FROM evidence WHERE target_id = 'evd'").fetchone()[0] == "model"
    denied = psycopg.errors.InsufficientPrivilege
    fails(conn, "UPDATE evidence SET source_kind = 'textbook', alignment = 'exact' WHERE target_id = 'evd'", denied)
    fails(conn, "DELETE FROM evidence WHERE target_id = 'evd'", denied)


def test_published_item_content_is_frozen(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('frz', 'Frz')")
    conn.execute("SET LOCAL ROLE study_writer")
    conn.execute(item_sql("frz-i", "frz", status="draft"))
    conn.execute("UPDATE items SET prompt_md = 'draft edit' WHERE id = 'frz-i'")
    conn.execute("UPDATE items SET status = 'active' WHERE id = 'frz-i'")
    frozen = psycopg.errors.CheckViolation
    fails(conn, "UPDATE items SET prompt_md = 'sneaky edit' WHERE id = 'frz-i'", frozen)
    fails(conn, "UPDATE items SET rung = 1 WHERE id = 'frz-i'", frozen)
    fails(conn, "UPDATE items SET status = 'draft' WHERE id = 'frz-i'", frozen)
    conn.execute("UPDATE items SET anki_synced_at = now() WHERE id = 'frz-i'")
    conn.execute("UPDATE items SET status = 'superseded' WHERE id = 'frz-i'")
    row = conn.execute("SELECT prompt_md, status FROM items WHERE id = 'frz-i'").fetchone()
    assert row == ("draft edit", "superseded")


def test_restrict_protects_items_and_telemetry(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('del-items', 'D1'), ('del-events', 'D2'), ('del-free', 'D3')")
    conn.execute(item_sql("del-i", "del-items"))
    conn.execute("INSERT INTO study_events (event_type, concept_id) VALUES ('self_report', 'del-events')")
    conn.execute("INSERT INTO study_events (event_type, item_id) VALUES ('attempt', 'del-i')")
    restrict = psycopg.errors.RestrictViolation
    fails(conn, "DELETE FROM concepts WHERE id = 'del-items'", restrict)
    fails(conn, "DELETE FROM concepts WHERE id = 'del-events'", restrict)
    fails(conn, "DELETE FROM items WHERE id = 'del-i'", restrict)
    conn.execute("INSERT INTO concept_rungs (concept_id, rung, summary) VALUES ('del-free', 0, 's')")
    conn.execute("DELETE FROM concepts WHERE id = 'del-free'")
    assert conn.execute("SELECT count(*) FROM concept_rungs WHERE concept_id = 'del-free'").fetchone()[0] == 0


def test_requires_edge_needs_both_rungs(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('req-a', 'A'), ('req-b', 'B')")
    fails(
        conn,
        "INSERT INTO edges (from_concept_id, from_rung, to_concept_id, kind) VALUES ('req-a', 2, 'req-b', 'requires')",
        psycopg.errors.CheckViolation,
    )
    fails(
        conn,
        "INSERT INTO edges (from_concept_id, to_concept_id, to_rung, kind) VALUES ('req-a', 'req-b', 1, 'requires')",
        psycopg.errors.CheckViolation,
    )
    conn.execute(
        "INSERT INTO edges (from_concept_id, from_rung, to_concept_id, to_rung, kind) "
        "VALUES ('req-a', 0, 'req-b', 1, 'requires')"
    )
    conn.execute("INSERT INTO edges (from_concept_id, to_concept_id, kind) VALUES ('req-a', 'req-b', 'related')")


def test_evidence_supersedes_id(conn):
    conn.execute("INSERT INTO concepts (id, title) VALUES ('sup', 'Sup')")
    first_id = conn.execute(
        "INSERT INTO evidence (target_type, target_id, source_kind, source_ref) "
        "VALUES ('concept', 'sup', 'model', 'bad-ref') RETURNING id"
    ).fetchone()[0]
    conn.execute("SET LOCAL ROLE study_agent")
    second_id = conn.execute(
        "INSERT INTO evidence (target_type, target_id, supersedes_id, source_kind, source_ref) "
        "VALUES ('concept', 'sup', %s, 'local_source', 'good-ref') RETURNING id",
        (first_id,),
    ).fetchone()[0]
    assert second_id != first_id
    conn.execute("RESET ROLE")
    fails(
        conn,
        "INSERT INTO evidence (id, target_type, target_id, supersedes_id, source_kind, source_ref) "
        "OVERRIDING SYSTEM VALUE VALUES (999999, 'concept', 'sup', 999999, 'model', 'self')",
        psycopg.errors.CheckViolation,
    )
    fails(conn, f"DELETE FROM evidence WHERE id = {first_id}", psycopg.errors.RestrictViolation)


def test_bootstrap_rejects_modified_migration_checksum(migrated, tmp_path):
    (tmp_path / "001_core_graph.sql").write_text("-- tampered\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        apply_migrations(migrated["dsn"], migrations_dir=tmp_path)


def test_idempotency_key_dedupes_backfills(conn):
    insert = "INSERT INTO study_events (event_type, idempotency_key) VALUES ('attempt', %s)"
    conn.execute(insert, ("revlog:42",))
    conn.execute(insert + " ON CONFLICT (idempotency_key) DO NOTHING", ("revlog:42",))
    count = "SELECT count(*) FROM study_events WHERE idempotency_key = 'revlog:42'"
    assert conn.execute(count).fetchone()[0] == 1
    fails(conn, "INSERT INTO study_events (event_type, idempotency_key) VALUES ('attempt', 'revlog:42')", psycopg.errors.UniqueViolation)
    conn.execute("INSERT INTO study_events (event_type) VALUES ('attempt'), ('attempt')")

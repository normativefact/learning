"""Integration tests for migration 003 (FSRS review_state) and scripts/fsrs_scheduler.py."""

from __future__ import annotations

import getpass
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import fsrs
import pytest

psycopg = pytest.importorskip("psycopg")
from psycopg.conninfo import make_conninfo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
FSRS_CLI = SCRIPTS / "fsrs_scheduler.py"
STUDY_DB = SCRIPTS / "study_db.py"

sys.path.insert(0, str(SCRIPTS))
from db_bootstrap import apply_migrations  # noqa: E402
from fsrs_scheduler import grade_to_rating  # noqa: E402

TEST_DSN = os.environ.get(
    "STUDY_TEST_DATABASE_URL",
    f"postgresql://{getpass.getuser()}@127.0.0.1:5432/study_test",
)

TRUNCATE_SQL = (
    "TRUNCATE TABLE review_state, study_events, item_keys, items, evidence, edges, "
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


def _run_cli(script: Path, *args: str) -> tuple[int, Any]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    out = proc.stdout.strip() or proc.stderr.strip()
    return proc.returncode, json.loads(out) if out else None


def test_grade_to_rating_mapping():
    assert grade_to_rating(score=0.2) == fsrs.Rating.Again
    assert grade_to_rating(score=0.75) == fsrs.Rating.Hard
    assert grade_to_rating(score=0.90) == fsrs.Rating.Good
    assert grade_to_rating(score=1.00) == fsrs.Rating.Easy
    assert grade_to_rating(status_band="red") == fsrs.Rating.Again
    assert grade_to_rating(status_band="orange") == fsrs.Rating.Hard
    assert grade_to_rating(status_band="green") == fsrs.Rating.Good


def test_study_scheduler_role_isolation(owner):
    """study_scheduler cannot read item_keys or insert study_events."""
    conninfo = make_conninfo(TEST_DSN, user="study_scheduler")
    with psycopg.connect(conninfo) as sched_conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sched_conn.execute("SELECT * FROM item_keys")
        sched_conn.rollback()

        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            sched_conn.execute(
                "INSERT INTO study_events (event_type) VALUES ('grade')"
            )
        sched_conn.rollback()

    # study_agent can SELECT review_state but cannot write to it
    agent_conninfo = make_conninfo(TEST_DSN, user="study_agent")
    with psycopg.connect(agent_conninfo) as agent_conn:
        assert agent_conn.execute("SELECT COUNT(*) FROM review_state").fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            agent_conn.execute(
                "INSERT INTO review_state (concept_id, rung, due_at, state) "
                "VALUES ('x', 0, now(), 'learning')"
            )
        agent_conn.rollback()


def test_fsrs_sync_filters_atomic_is_idempotent_and_orders_prereqs_first(owner):
    # Seed two concepts: prereq <- advanced
    owner.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, status) VALUES
            ('demo:prereq', 'Prereq Concept', 'concept', 'demo', 1, 'source_grounded'),
            ('demo:advanced', 'Advanced Concept', 'concept', 'demo', 1, 'source_grounded')
        """
    )
    owner.execute(
        """
        INSERT INTO edges (from_concept_id, kind, from_rung, to_concept_id, to_rung, status)
        VALUES ('demo:advanced', 'requires', 1, 'demo:prereq', 1, 'source_grounded')
        """
    )
    owner.execute(
        """
        INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, status) VALUES
            ('item-non-atomic', 'demo:prereq', 1, 'non_atomic', 'check', 'Explain prereq', 'active'),
            ('item-atomic', 'demo:prereq', 0, 'atomic', 'check', 'Define prereq', 'active'),
            ('item-adv', 'demo:advanced', 1, 'non_atomic', 'check', 'Apply advanced', 'active')
        """
    )
    t0 = datetime.now(timezone.utc) - timedelta(days=5)
    t1 = datetime.now(timezone.utc) - timedelta(days=3)
    owner.execute(
        """
        INSERT INTO study_events
            (occurred_at, event_type, actor, concept_id, rung, item_id, score, verdict, status_band)
        VALUES
            (%s, 'grade', 'study_grader', 'demo:prereq', 1, 'item-non-atomic', 0.80, 'partial', 'orange'),
            (%s, 'grade', 'study_grader', 'demo:prereq', 0, 'item-atomic', 1.00, 'correct', 'green'),
            (%s, 'grade', 'study_grader', 'demo:advanced', 1, 'item-adv', 0.40, 'incorrect', 'red')
        """,
        (t0, t0, t1),
    )
    owner.commit()

    # Dry-run should report 2 non-atomic events and leave review_state empty
    code, dry = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--dry-run")
    assert code == 0
    assert dry["processed_events"] == 2
    assert dry["dry_run"] is True
    assert owner.execute("SELECT COUNT(*) FROM review_state").fetchone()[0] == 0

    # Real sync: atomic item (rung 0) must be excluded
    code, res = _run_cli(FSRS_CLI, "--db", "study_test", "sync")
    assert code == 0
    assert res["processed_events"] == 2
    assert res["updated_rungs"] == 2

    # Second sync is a no-op (idempotent via last_event_id)
    code, res2 = _run_cli(FSRS_CLI, "--db", "study_test", "sync")
    assert code == 0
    assert res2["processed_events"] == 0

    # study_db.py --role agent due-reviews surfaces prereq first (dependents_count=1 > 0)
    code, due = _run_cli(
        STUDY_DB, "--role", "agent", "--db", "study_test", "due-reviews", "--domain", "demo"
    )
    assert code == 0
    assert len(due) == 2
    assert due[0]["concept_id"] == "demo:prereq"
    assert due[0]["dependents_count"] == 1
    assert due[1]["concept_id"] == "demo:advanced"
    assert due[1]["dependents_count"] == 0

    # fsrs_scheduler.py status returns retrievability
    code, status_rows = _run_cli(FSRS_CLI, "--db", "study_test", "status", "--domain", "demo")
    assert code == 0
    assert len(status_rows) == 2
    assert all(0.0 <= r["retrievability"] <= 1.0 for r in status_rows)

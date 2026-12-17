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
from fsrs_scheduler import (  # noqa: E402
    DEFAULT_RELATIONAL_RETENTION,
    apply_fire_credit,
    grade_to_rating,
    make_relational_scheduler,
)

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


def test_fsrs_sync_filters_atomic_is_idempotent_and_orders_top_down(owner):
    # Seed two concepts: advanced --requires--> prereq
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
    assert res["desired_retention"] == pytest.approx(DEFAULT_RELATIONAL_RETENTION)

    # Second sync is a no-op (idempotent via last_event_id)
    code, res2 = _run_cli(FSRS_CLI, "--db", "study_test", "sync")
    assert code == 0
    assert res2["processed_events"] == 0

    # study_db.py --role agent due-reviews orders top-down (advanced encompasses due prereq)
    code, due = _run_cli(
        STUDY_DB, "--role", "agent", "--db", "study_test", "due-reviews", "--domain", "demo"
    )
    assert code == 0
    assert len(due) == 2
    assert due[0]["concept_id"] == "demo:advanced"
    assert due[0]["encompassed_due_count"] == 1
    assert due[1]["concept_id"] == "demo:prereq"
    assert due[1]["encompassed_due_count"] == 0

    # fsrs_scheduler.py status returns retrievability and lifecycle_state
    code, status_rows = _run_cli(FSRS_CLI, "--db", "study_test", "status", "--domain", "demo")
    assert code == 0
    assert len(status_rows) == 2
    assert all(r["lifecycle_state"] == "active" for r in status_rows)
    assert all(0.0 <= r["retrievability"] <= 1.0 for r in status_rows)


def test_relational_scheduler_has_lower_retention_and_higher_initial_stability():
    rel = make_relational_scheduler()
    std = fsrs.Scheduler(desired_retention=0.90, enable_fuzzing=False)
    assert 0.70 <= rel.desired_retention <= 0.80
    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    rel_card, _ = rel.review_card(fsrs.Card(), fsrs.Rating.Good, now)
    std_card, _ = std.review_card(fsrs.Card(), fsrs.Rating.Good, now)
    assert rel_card.stability > std_card.stability


def test_fire_credit_formula_and_retrievability_guardrail():
    sched = make_relational_scheduler()
    t0 = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    card, _ = sched.review_card(fsrs.Card(), fsrs.Rating.Good, t0)
    # Move card into Review state via a second Good review 2 days later
    t1 = t0 + timedelta(days=2)
    card, _ = sched.review_card(card, fsrs.Rating.Good, t1)
    assert card.state == fsrs.State.Review

    # 1. Guardrail: 1 hour after review, R_C >= 0.92 -> NO bump
    same_day = t1 + timedelta(hours=1)
    assert apply_fire_credit(card, weight=0.6, review_dt=same_day, scheduler=sched) is None

    # 2. After decay (e.g. 10 days later, R_C < 0.92) -> fractional stability bump
    later = t1 + timedelta(days=10)
    r_c = sched.get_card_retrievability(card, current_datetime=later)
    assert r_c < 0.92
    res = apply_fire_credit(card, weight=0.6, review_dt=later, scheduler=sched)
    assert res is not None
    updated, meta = res
    expected_s = meta["s_old"] + 0.6 * (meta["s_full"] - meta["s_old"])
    assert updated.stability == pytest.approx(expected_s, rel=1e-3)
    assert meta["s_old"] < updated.stability < meta["s_full"]
    assert updated.due > later


def test_fire_credit_subsumption_and_failure_knockback(owner):
    owner.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, status) VALUES
            ('fire:child', 'Child Concept', 'concept', 'fire', 1, 'source_grounded'),
            ('fire:parent1', 'Parent 1', 'concept', 'fire', 1, 'source_grounded'),
            ('fire:parent2', 'Parent 2', 'concept', 'fire', 1, 'source_grounded')
        """
    )
    # Two parents encompass child with w=0.6 each -> sum(w) = 1.2 >= 1.0 once both mastered
    owner.execute(
        """
        INSERT INTO edges (from_concept_id, kind, from_rung, to_concept_id, to_rung, weight, status)
        VALUES
            ('fire:parent1', 'encompasses', 2, 'fire:child', 2, 0.6, 'source_grounded'),
            ('fire:parent2', 'encompasses', 2, 'fire:child', 2, 0.6, 'source_grounded')
        """
    )
    t0 = datetime.now(timezone.utc) - timedelta(days=30)
    t1 = t0 + timedelta(days=2)
    t2 = t1 + timedelta(days=14)
    t3 = t2 + timedelta(days=1)
    # Master child first, then let it decay for 14 days, then master parent1 and parent2
    owner.execute(
        """
        INSERT INTO study_events
            (occurred_at, event_type, actor, concept_id, rung, score, verdict, status_band)
        VALUES
            (%s, 'grade', 'study_grader', 'fire:child', 2, 0.95, 'correct', 'green'),
            (%s, 'grade', 'study_grader', 'fire:child', 2, 0.95, 'correct', 'green'),
            (%s, 'grade', 'study_grader', 'fire:parent1', 2, 0.95, 'correct', 'green'),
            (%s, 'grade', 'study_grader', 'fire:parent1', 2, 0.95, 'correct', 'green'),
            (%s, 'grade', 'study_grader', 'fire:parent2', 2, 0.95, 'correct', 'green'),
            (%s, 'grade', 'study_grader', 'fire:parent2', 2, 0.95, 'correct', 'green')
        """,
        (t0, t1, t0, t2, t0, t3),
    )
    owner.commit()

    code, res = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--domain", "fire")
    assert code == 0
    assert len(res["fire_credits"]) >= 1
    assert any(
        c["child_concept_id"] == "fire:child" for c in res["fire_credits"]
    )
    assert any(
        s["concept_id"] == "fire:child" and s["lifecycle_state"] == "subsumed"
        for s in res["subsumed_transitions"]
    )

    # Child is now subsumed -> hidden from explicit due queue even far in the future
    far_future = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()
    code, due_rows = _run_cli(
        FSRS_CLI, "--db", "study_test", "due", "--domain", "fire", "--as-of", far_future
    )
    assert code == 0
    assert all(r["concept_id"] != "fire:child" for r in due_rows)

    # Now fail parent1 -> knockback must reopen child from subsumed -> active!
    t_fail = datetime.now(timezone.utc) - timedelta(hours=1)
    owner.execute(
        """
        INSERT INTO study_events
            (occurred_at, event_type, actor, concept_id, rung, score, verdict, status_band)
        VALUES (%s, 'grade', 'study_grader', 'fire:parent1', 2, 0.20, 'incorrect', 'red')
        """,
        (t_fail,),
    )
    owner.commit()

    code, res_fail = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--domain", "fire")
    assert code == 0
    assert any(
        kb["reopened_concept_id"] == "fire:child" for kb in res_fail["knockbacks"]
    )

    code, status_after = _run_cli(FSRS_CLI, "--db", "study_test", "status", "--domain", "fire")
    child_row = next(r for r in status_after if r["concept_id"] == "fire:child")
    assert child_row["lifecycle_state"] == "active"


def test_dormant_lifecycle_excludes_from_due_and_tracks_passive_retrievability(owner):
    owner.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, status) VALUES
            ('done:c1', 'Finished Goal Concept', 'concept', 'done', 1, 'validated')
        """
    )
    t0 = datetime.now(timezone.utc) - timedelta(days=20)
    owner.execute(
        """
        INSERT INTO study_events
            (occurred_at, event_type, actor, concept_id, rung, score, verdict, status_band)
        VALUES (%s, 'grade', 'study_grader', 'done:c1', 1, 0.95, 'correct', 'green')
        """,
        (t0,),
    )
    owner.commit()

    code, _ = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--domain", "done")
    assert code == 0

    # Freeze domain as dormant
    code, set_res = _run_cli(
        FSRS_CLI, "--db", "study_test", "set-lifecycle", "--domain", "done", "--state", "dormant"
    )
    assert code == 0
    assert set_res["updated"] == 1

    # Excluded from due even far in the future
    far_future = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()
    code, due_rows = _run_cli(
        FSRS_CLI, "--db", "study_test", "due", "--domain", "done", "--as-of", far_future
    )
    assert code == 0
    assert due_rows == []

    # Status still passively tracks retrievability
    code, status_rows = _run_cli(
        FSRS_CLI, "--db", "study_test", "status", "--domain", "done", "--as-of", far_future
    )
    assert code == 0
    assert len(status_rows) == 1
    assert status_rows[0]["lifecycle_state"] == "dormant"
    assert 0.0 < status_rows[0]["retrievability"] < 0.90


def test_attempt_presented_at_caps_latency_and_anchors_fsrs_review_time(owner):
    owner.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, status)
        VALUES ('time:c1', 'Timing Concept', 'concept', 'time', 1, 'source_grounded')
        """
    )
    owner.execute(
        """
        INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, status) VALUES
            ('item-fast', 'time:c1', 1, 'non_atomic', 'check', 'Predict X', 'active'),
            ('item-async', 'time:c1', 2, 'non_atomic', 'check', 'Contrast Y', 'active')
        """
    )
    owner.commit()

    # 1. Active session latency (5 min ago) -> latency_ms populated, no async_gap
    five_min_ago = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    code, ev_fast = _run_cli(
        STUDY_DB, "--role", "agent", "--db", "study_test", "event-add", "attempt",
        "--concept", "time:c1", "--rung", "1", "--item", "item-fast",
        "--presented-at", five_min_ago,
    )
    assert code == 0
    assert ev_fast["latency_ms"] is not None
    assert 250_000 <= ev_fast["latency_ms"] <= 360_000
    assert "async_gap" not in ev_fast["payload"]

    # 2. Async gap (3 hours ago) -> latency_ms is None, async_gap=True
    three_hours_ago = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    code, ev_async = _run_cli(
        STUDY_DB, "--role", "agent", "--db", "study_test", "event-add", "attempt",
        "--concept", "time:c1", "--rung", "2", "--item", "item-async",
        "--presented-at", three_hours_ago,
    )
    assert code == 0
    assert ev_async["latency_ms"] is None
    assert ev_async["payload"]["async_gap"] is True

    # 3. Delayed grade: attempt happened 4 days ago, grade logged today -> FSRS anchors to attempt_at
    attempt_dt = datetime.now(timezone.utc) - timedelta(days=4)
    grade_dt = datetime.now(timezone.utc) - timedelta(minutes=1)
    owner.execute(
        "INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, status) "
        "VALUES ('item-delayed', 'time:c1', 3, 'non_atomic', 'check', 'Edge case Z', 'active')"
    )
    owner.execute(
        """
        INSERT INTO study_events (occurred_at, event_type, actor, concept_id, rung, item_id)
        VALUES (%s, 'attempt', 'study_agent', 'time:c1', 3, 'item-delayed')
        """,
        (attempt_dt,),
    )
    owner.execute(
        """
        INSERT INTO study_events
            (occurred_at, event_type, actor, concept_id, rung, item_id, score, verdict, status_band)
        VALUES (%s, 'grade', 'study_grader', 'time:c1', 3, 'item-delayed', 0.95, 'correct', 'green')
        """,
        (grade_dt,),
    )
    owner.commit()

    code, _ = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--domain", "time")
    assert code == 0
    row = owner.execute(
        "SELECT last_review_at FROM review_state WHERE concept_id = 'time:c1' AND rung = 3"
    ).fetchone()
    assert abs((row[0] - attempt_dt).total_seconds()) < 1.0


def test_pre_check_grades_do_not_penalize_fsrs_review_state(owner):
    owner.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, status)
        VALUES ('math:a1', 'Pinhole Projection', 'concept', 'math', 2, 'source_grounded')
        """
    )
    owner.execute(
        """
        INSERT INTO items (id, concept_id, rung, atomicity, kind, prompt_md, status) VALUES
            ('pre-0001', 'math:a1', 2, 'non_atomic', 'pre-check', 'Cold placement prompt', 'active'),
            ('q-0001',   'math:a1', 2, 'non_atomic', 'check',     'Post transfer prompt',  'active')
        """
    )
    owner.execute(
        """
        INSERT INTO study_events
            (event_type, actor, concept_id, rung, item_id, score, verdict, status_band)
        VALUES
            ('grade', 'study_grader', 'math:a1', 2, 'pre-0001', 0.0, 'empty', 'red')
        """
    )
    owner.commit()

    code, res = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--domain", "math")
    assert code == 0
    assert res["processed_events"] == 0
    assert owner.execute("SELECT COUNT(*) FROM review_state").fetchone()[0] == 0

    owner.execute(
        """
        INSERT INTO study_events
            (event_type, actor, concept_id, rung, item_id, score, verdict, status_band)
        VALUES
            ('grade', 'study_grader', 'math:a1', 2, 'q-0001', 0.85, 'partial', 'orange')
        """
    )
    owner.commit()

    code, res = _run_cli(FSRS_CLI, "--db", "study_test", "sync", "--domain", "math")
    assert code == 0
    assert res["processed_events"] == 1
    row = owner.execute(
        "SELECT reps, lapses FROM review_state WHERE concept_id = 'math:a1' AND rung = 2"
    ).fetchone()
    assert row == (1, 0)

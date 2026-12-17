"""Tests for Layer 2 domain_specs/ & methods/ registry and scripts/eval_telemetry.py."""

from __future__ import annotations

import getpass
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

psycopg = pytest.importorskip("psycopg")

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SPEC_CLI = SCRIPTS / "spec_registry.py"
TELEMETRY_CLI = SCRIPTS / "eval_telemetry.py"
FSRS_CLI = SCRIPTS / "fsrs_scheduler.py"

sys.path.insert(0, str(SCRIPTS))
from db_bootstrap import apply_migrations  # noqa: E402
from spec_registry import SpecValidationError, load_registry, resolve_domain  # noqa: E402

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


def _run_cli(script: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, (proc.stdout.strip() or proc.stderr.strip())


def test_repo_domain_specs_and_methods_validate():
    domains, methods = load_registry()
    assert "coarse-first" in methods
    assert "math-atom-triad" in methods
    assert "meta-ethics" in domains
    assert "ml-systems" in domains
    assert "roof-measurement" in domains

    resolved = resolve_domain("meta-ethics")
    assert resolved["domain_spec_id"] == "meta-ethics"
    assert resolved["method_id"] == "coarse-first"
    assert resolved["domain_spec"]["anki_opt_in"] is False

    roof = resolve_domain("roof-measurement")
    assert roof["domain_spec_id"] == "roof-measurement"
    assert roof["method_id"] == "math-atom-triad"
    assert roof["domain_spec"]["anki_opt_in"] is True
    assert roof["effective_defaults"]["atom_pass_threshold"] == 0.75
    assert roof["effective_defaults"]["anki_mandatory"] is True

    code, out = _run_cli(SPEC_CLI, "validate")
    assert code == 0
    assert json.loads(out)["valid"] is True


def test_spec_registry_rejects_unknown_default_method(tmp_path: Path):
    methods_dir = tmp_path / "methods"
    domains_dir = tmp_path / "domain_specs"
    methods_dir.mkdir()
    domains_dir.mkdir()
    (domains_dir / "bad.yaml").write_text(
        "id: bad\ndomain: bad\ntitle: Bad\ndefault_method: missing\n"
        "anki_opt_in: false\ntarget_rungs: [0]\nverifier_preference: [rubric]\n",
        encoding="utf-8",
    )
    with pytest.raises(SpecValidationError, match="not found in methods/"):
        load_registry(domains_dir=domains_dir, methods_dir=methods_dir)


def test_eval_telemetry_aggregates_grades_anki_and_fsrs(owner):
    owner.execute(
        """
        INSERT INTO concepts (id, title, kind, domain, zoom, status) VALUES
            ('meta-ethics:c1', 'Concept 1', 'concept', 'meta-ethics', 1, 'source_grounded'),
            ('meta-ethics:c2', 'Concept 2', 'concept', 'meta-ethics', 1, 'source_grounded'),
            ('unreg:c1', 'Unregistered Concept', 'concept', 'unregistered-domain', 1, 'source_grounded')
        """
    )
    owner.execute(
        """
        INSERT INTO study_events
            (event_type, actor, concept_id, rung, domain_spec_id, method_id, score, verdict, status_band, payload)
        VALUES
            ('grade', 'study_grader', 'meta-ethics:c1', 1, 'meta-ethics', 'coarse-first', 0.95, 'correct', 'green', '{}'::jsonb),
            ('grade', 'study_grader', 'meta-ethics:c2', 1, 'meta-ethics', 'coarse-first', 0.60, 'partial', 'orange', '{}'::jsonb),
            ('grade', 'study_grader', 'meta-ethics:c2', 2, 'meta-ethics', 'coarse-first', 0.40, 'incorrect', 'red', '{}'::jsonb),
            ('anki_sync', 'study_sync', 'meta-ethics:c1', 0, 'meta-ethics', 'coarse-first', NULL, NULL, NULL, '{"ease": 2500, "lapses": 1}'::jsonb)
        """
    )
    owner.commit()

    # Sync FSRS so review_state is populated for meta-ethics
    code, _ = _run_cli(FSRS_CLI, "--db", "study_test", "sync")
    assert code == 0

    code, out = _run_cli(TELEMETRY_CLI, "--db", "study_test", "report", "--domain", "meta-ethics")
    assert code == 0
    report = json.loads(out)
    assert len(report["rows"]) == 1
    row = report["rows"][0]
    assert row["domain_spec_id"] == "meta-ethics"
    assert row["method_id"] == "coarse-first"
    assert row["grade_count"] == 3
    assert row["green_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert row["anki_event_count"] == 1
    assert row["anki_lapses"] == 1
    assert row["fsrs_tracked_rungs"] == 3

    # Markdown format renders a table
    code, md = _run_cli(
        TELEMETRY_CLI, "--db", "study_test", "report", "--domain", "meta-ethics", "--format", "markdown"
    )
    assert code == 0
    assert "| meta-ethics | coarse-first |" in md

    # check-drift flags unregistered-domain and low-retention meta-ethics (green_rate 0.33 < 0.70)
    code, drift_out = _run_cli(TELEMETRY_CLI, "--db", "study_test", "check-drift")
    assert code == 0
    drift = json.loads(drift_out)
    assert "unregistered-domain" in drift["unregistered_db_domains"]
    assert len(drift["low_retention_candidates"]) == 1
    assert drift["low_retention_candidates"][0]["domain_spec_id"] == "meta-ethics"

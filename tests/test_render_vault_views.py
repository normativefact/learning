"""Integration tests for scripts/render_vault_views.py against study_test."""

from __future__ import annotations

import getpass
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

psycopg = pytest.importorskip("psycopg")

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
RENDERER = SCRIPTS / "render_vault_views.py"
STUDY_DB = SCRIPTS / "study_db.py"
IMPORTER = SCRIPTS / "import_vault_map.py"
META_MAP = ROOT / "LearningVault" / "study" / "map.yaml"
ML_MAP = ROOT / "LearningVault" / "study" / "archive" / "2026-12-15-ml-systems" / "map.yaml"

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


def run_script(script: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
    )


def test_render_views_filters_retired_superseded_and_never_leaks_keys(owner, tmp_path):
    # Populate graph via study_agent, items+keys via study_writer, grades via study_grader.
    def db_ok(role: str, *args: str, stdin: str | None = None) -> dict:
        res = run_script(STUDY_DB, "--role", role, "--url", TEST_DSN, *args, stdin=stdin)
        assert res.returncode == 0, f"stderr={res.stderr}"
        return json.loads(res.stdout)

    db_ok("agent", "concept-upsert", "demo:goal", "--title", "Demo Goal", "--domain", "demo", "--zoom", "0", "--kind", "goal")
    db_ok("agent", "concept-upsert", "demo:t1", "--title", "Territory (One)", "--domain", "demo", "--zoom", "1", "--status", "source_grounded")
    db_ok("agent", "concept-upsert", "demo:t2", "--title", "Territory Two", "--domain", "demo", "--zoom", "1")
    db_ok("agent", "concept-upsert", "demo:old", "--title", "Retired Node", "--domain", "demo", "--zoom", "1", "--status", "retired")
    db_ok("agent", "concept-upsert", "ext:linalg", "--title", "Linear Algebra", "--domain", "math", "--zoom", "1", "--external")

    db_ok("agent", "rung-upsert", "demo:t1", "0", "--summary", "Plain gist for T1")
    db_ok("agent", "edge-upsert", "demo:t2", "requires", "demo:t1", "--from-rung", "0", "--to-rung", "1")
    db_ok("agent", "edge-upsert", "demo:t2", "requires", "ext:linalg", "--from-rung", "1", "--to-rung", "2")
    db_ok("agent", "edge-upsert", "demo:t1", "related", "demo:old")

    # Create a real .md source file under tmp_path/sources/ to verify heading-link resolution.
    src_file = tmp_path / "sources" / "book.md"
    src_file.parent.mkdir(parents=True, exist_ok=True)
    src_file.write_text("# Book\n\n## 1. Core Idea\nLine 4.\n\n## 2. Deep Dive\nLine 7.\n", encoding="utf-8")

    old_ev = db_ok("agent", "evidence-add", "concept", "demo:t1", "--source-kind", "model", "--source-ref", "draft#1", "--note", "SUPERSEDED_NOTE")
    db_ok(
        "agent", "evidence-add", "concept", "demo:t1",
        "--source-kind", "local_source", "--source-ref", "sources/book.md §2 L7",
        "--supersedes-id", str(old_ev["id"]), "--note", "CURRENT_NOTE",
    )
    db_ok("agent", "evidence-add", "concept", "demo:goal", "--source-kind", "local_source", "--source-ref", "sources/book.md L4", "--verdict", "gap", "--note", "Missing proof")

    # Author item + secret key using stdin (@-).
    db_ok(
        "writer", "item-upsert", "q-demo0001",
        "--concept", "demo:t1", "--rung", "0",
        "--atomicity", "non_atomic", "--kind", "check",
        "--prompt", "@-",
        stdin="Explain T1 in two lines.\n1:\n2:\n",
    )
    db_ok(
        "writer", "key-upsert", "q-demo0001",
        "--verifier", "rubric", "--key", "@-",
        stdin="SECRET_KEY_TOKEN_DO_NOT_LEAK\nRubric line 2.\n",
    )
    db_ok(
        "grader", "event-add", "grade",
        "--concept", "demo:t1", "--rung", "0", "--item", "q-demo0001",
        "--score", "0.95", "--verdict", "correct", "--status-band", "green",
        "--payload", '{"feedback": "Clear explanation"}',
    )

    out_dir = tmp_path / "views"
    res = run_script(RENDERER, "--out", str(out_dir), "--url", TEST_DSN)
    assert res.returncode == 0, f"stderr={res.stderr}"
    summary = json.loads(res.stdout)
    assert summary["database"] == "study_test"
    assert set(summary["domains"]) == {"demo", "math"}

    index_md = (out_dir / "index.md").read_text(encoding="utf-8")
    map_md = (out_dir / "demo" / "map.md").read_text(encoding="utf-8")
    prog_md = (out_dir / "demo" / "progress.md").read_text(encoding="utf-8")

    for text in (index_md, map_md, prog_md):
        assert "GENERATED FROM POSTGRES (study_test)" in text
        assert "SECRET_KEY_TOKEN_DO_NOT_LEAK" not in text

    assert "**demo**" in index_md
    assert "ext:linalg" in index_md
    assert "🟢 0.95" in index_md

    assert '["Territory (One)"]' in map_md
    assert "requires R0→R1" in map_md
    assert "CURRENT_NOTE" in map_md
    assert "[[sources/book#2. Deep Dive|book §2 L7]]" in map_md
    assert "[[sources/book#1. Core Idea|book L4]]" in map_md
    assert "SUPERSEDED_NOTE" not in map_md
    assert "Retired Node" not in map_md
    assert "Missing proof" in map_md

    assert "🟢" in prog_md
    assert "0.95" in prog_md
    assert "Clear explanation" in prog_md

    # Domain filter renders only requested domain plus index.
    single_out = tmp_path / "single"
    res2 = run_script(RENDERER, "--out", str(single_out), "--domain", "demo", "--url", TEST_DSN)
    assert res2.returncode == 0, f"stderr={res2.stderr}"
    assert (single_out / "index.md").exists()
    assert (single_out / "demo" / "map.md").exists()
    assert not (single_out / "math").exists()

    # Unknown domain fails cleanly.
    bad = run_script(RENDERER, "--out", str(single_out), "--domain", "no-such", "--url", TEST_DSN)
    assert bad.returncode != 0
    assert json.loads(bad.stderr)["code"] == "LookupError"


def test_render_real_imported_vault_maps(owner, tmp_path):
    if not (META_MAP.exists() and ML_MAP.exists()):
        pytest.skip("LearningVault maps not present")
    for domain, path in (("ml-systems", ML_MAP), ("meta-ethics", META_MAP)):
        res = run_script(IMPORTER, str(path), "--domain", domain, "--url", TEST_DSN)
        assert res.returncode == 0, f"stderr={res.stderr}"

    out_dir = tmp_path / "vault_views"
    res = run_script(RENDERER, "--out", str(out_dir), "--url", TEST_DSN)
    assert res.returncode == 0, f"stderr={res.stderr}"
    summary = json.loads(res.stdout)
    assert set(summary["domains"]) == {"meta-ethics", "ml-systems"}
    assert (out_dir / "meta-ethics" / "map.md").exists()
    assert (out_dir / "ml-systems" / "map.md").exists()
    assert "meta-ethics:t4-arguments-evidence" in (out_dir / "meta-ethics" / "map.md").read_text(encoding="utf-8")
    assert "ml-systems:capstone" in (out_dir / "ml-systems" / "map.md").read_text(encoding="utf-8")

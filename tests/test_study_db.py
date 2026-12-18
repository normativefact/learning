"""Integration tests for scripts/study_db.py and scripts/import_vault_map.py.

Every test runs strictly against study_test (never study_dev) using real,
separate Postgres role connections via subprocesses.
"""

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


@pytest.fixture(scope="module")
def migrated():
    try:
        with psycopg.connect(TEST_DSN) as conn:
            assert conn.execute("SELECT current_database()").fetchone()[0] == "study_test"
    except psycopg.Error as exc:
        pytest.skip(f"study_test unreachable: {exc}")
    apply_migrations(TEST_DSN)
    return TEST_DSN


@pytest.fixture
def owner(migrated):
    conn = psycopg.connect(TEST_DSN, autocommit=True)
    try:
        assert conn.execute("SELECT current_database()").fetchone()[0] == "study_test"
        conn.execute(TRUNCATE_SQL)
        yield conn
        assert conn.execute("SELECT current_database()").fetchone()[0] == "study_test"
        conn.execute(TRUNCATE_SQL)
    finally:
        conn.close()


def _run(script: Path, args: list[str], *, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args], input=stdin, text=True, capture_output=True, check=False
    )


def run_cli(role: str, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return _run(STUDY_DB, ["--url", TEST_DSN, "--role", role, *args], stdin=stdin)


def run_import(*args: str) -> subprocess.CompletedProcess:
    return _run(IMPORTER, ["--url", TEST_DSN, *args])


def ok_json(res: subprocess.CompletedProcess):
    assert res.returncode == 0, f"rc={res.returncode}\nstdout={res.stdout}\nstderr={res.stderr}"
    return json.loads(res.stdout)


def err_json(res: subprocess.CompletedProcess):
    assert res.returncode == 1, f"rc={res.returncode}\nstdout={res.stdout}\nstderr={res.stderr}"
    return json.loads(res.stderr)


def assert_denied(res: subprocess.CompletedProcess):
    payload = err_json(res)
    assert payload["code"] == "42501", payload
    return payload


def _concept(owner, cid: str, *, title: str | None = None, status: str = "model_only", is_external: bool = False):
    owner.execute(
        "INSERT INTO concepts (id, title, status, is_external) VALUES (%s, %s, %s, %s)",
        (cid, title or cid, status, is_external),
    )


def _requires(owner, src: str, dst: str, *, from_rung: int = 0, to_rung: int = 0, status: str = "model_only"):
    owner.execute(
        "INSERT INTO edges (from_concept_id, from_rung, to_concept_id, to_rung, kind, status) "
        "VALUES (%s, %s, %s, %s, 'requires', %s)",
        (src, from_rung, dst, to_rung, status),
    )


def test_whoami_direct_roles_and_superuser_url_override(owner):
    for role, expected in [("agent", "study_agent"), ("writer", "study_writer"), ("grader", "study_grader"), ("study_agent", "study_agent")]:
        assert ok_json(run_cli(role, "whoami")) == {"role": expected, "database": "study_test"}

    bad = err_json(run_cli("superuser", "whoami"))
    assert bad["code"] == "ValueError"

    override_url = f"postgresql://{getpass.getuser()}@127.0.0.1:5432/study_test"
    payload = ok_json(_run(STUDY_DB, ["--url", override_url, "--role", "agent", "whoami"]))
    assert payload == {"role": "study_agent", "database": "study_test"}
    assert payload["role"] != getpass.getuser()


def test_role_boundaries_over_real_cli(owner):
    assert ok_json(run_cli("agent", "concept-upsert", "c1", "--title", "C1", "--domain", "d1", "--status", "source_grounded"))["id"] == "c1"
    ok_json(run_cli("agent", "concept-upsert", "c2", "--title", "C2", "--domain", "d1"))
    assert ok_json(run_cli("agent", "rung-upsert", "c1", "0", "--summary", "gist"))["rung"] == 0
    assert ok_json(run_cli("agent", "edge-upsert", "c1", "related", "c2"))["kind"] == "related"
    assert ok_json(run_cli("agent", "evidence-add", "concept", "c1", "--source-kind", "model", "--source-ref", "s#c1"))["target_id"] == "c1"

    got = ok_json(run_cli("agent", "concept-get", "c1"))
    assert got["concept"]["id"] == "c1" and len(got["rungs"]) == 1 and len(got["edges"]) == 1 and len(got["evidence"]) == 1
    assert [c["id"] for c in ok_json(run_cli("agent", "concept-list", "--domain", "d1"))] == ["c1", "c2"]

    # study_writer authors items and keys (including multi-line @- stdin); cannot mutate graph or events.
    assert ok_json(run_cli("writer", "item-upsert", "i1", "--concept", "c1", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "@-", stdin="Q1 line 1\n1:\n"))["prompt_md"] == "Q1 line 1\n1:\n"
    assert ok_json(run_cli("writer", "key-upsert", "i1", "--verifier", "exact", "--key", "@-", "--spec", '{"value":"A1"}', stdin="A1\nRubric"))["key_md"] == "A1\nRubric"
    assert ok_json(run_cli("writer", "item-get", "i1", "--with-key"))["key"]["key_md"] == "A1\nRubric"
    assert_denied(run_cli("writer", "concept-upsert", "w1", "--title", "No"))
    assert_denied(run_cli("writer", "event-add", "attempt", "--concept", "c1"))

    # study_agent reads items without key and logs non-grade events; blocked on keys/items/grades.
    agent_item = ok_json(run_cli("agent", "item-get", "i1"))
    assert agent_item["id"] == "i1" and "key" not in agent_item
    assert_denied(run_cli("agent", "item-get", "i1", "--with-key"))
    assert_denied(run_cli("agent", "item-upsert", "i2", "--concept", "c1", "--rung", "0", "--atomicity", "atomic", "--kind", "check", "--prompt", "No"))
    attempt = ok_json(run_cli("agent", "event-add", "attempt", "--concept", "c1", "--item", "i1", "--domain-spec", "spec-1", "--method", "m1", "--score", "0.6", "--payload", '{"ans":"x"}'))
    assert attempt["actor"] == "study_agent" and attempt["domain_spec_id"] == "spec-1" and attempt["method_id"] == "m1"
    assert_denied(run_cli("agent", "event-add", "grade", "--item", "i1", "--verdict", "correct"))

    # study_grader reads keys and logs grade events; blocked on attempts and graph writes.
    assert ok_json(run_cli("grader", "item-get", "i1", "--with-key"))["key"]["key_md"] == "A1\nRubric"
    grade = ok_json(run_cli("grader", "event-add", "grade", "--concept", "c1", "--item", "i1", "--verdict", "correct", "--score", "1.0", "--status-band", "green"))
    assert grade["actor"] == "study_grader" and grade["verdict"] == "correct"
    assert_denied(run_cli("grader", "event-add", "attempt", "--concept", "c1"))
    assert_denied(run_cli("grader", "concept-upsert", "g1", "--title", "No"))
    assert len(ok_json(run_cli("agent", "event-list", "--concept", "c1"))) == 2


def test_prereq_floor_diamond_gating_stub_cycles_and_filters(owner):
    # Diamond with multi-rung dominance (start->a@1, start->b@1, b->a@3 => a needs min_rung=3, min_depth=1).
    for cid in ("start", "a", "b", "later", "ext-stub"):
        _concept(owner, cid, is_external=(cid == "ext-stub"))
    _requires(owner, "start", "a", from_rung=0, to_rung=1)
    _requires(owner, "start", "b", from_rung=0, to_rung=1)
    _requires(owner, "b", "a", from_rung=0, to_rung=3)
    _requires(owner, "start", "later", from_rung=2, to_rung=1)
    _requires(owner, "start", "ext-stub", from_rung=0, to_rung=2)

    r1 = ok_json(run_cli("agent", "prereq-floor", "start", "--rung", "1"))
    assert r1["has_cycle"] is False
    f1 = {f["concept_id"]: f for f in r1["floors"]}
    assert set(f1) == {"a", "b", "ext-stub"}
    assert (f1["a"]["min_rung"], f1["a"]["min_depth"]) == (3, 1)
    assert f1["ext-stub"]["is_external"] is True and f1["ext-stub"]["min_rung"] == 2

    r2 = ok_json(run_cli("agent", "prereq-floor", "start", "--rung", "2"))
    assert "later" in {f["concept_id"] for f in r2["floors"]}

    # 2-node and 3-node cycles terminate cleanly with has_cycle=True and no self in floors.
    for cid in ("c2a", "c2b", "c3x", "c3y", "c3z"):
        _concept(owner, cid)
    _requires(owner, "c2a", "c2b")
    _requires(owner, "c2b", "c2a")
    cyc2 = ok_json(run_cli("agent", "prereq-floor", "c2a", "--rung", "0"))
    assert cyc2["has_cycle"] is True and {f["concept_id"] for f in cyc2["floors"]} == {"c2b"}

    _requires(owner, "c3x", "c3y")
    _requires(owner, "c3y", "c3z")
    _requires(owner, "c3z", "c3x")
    cyc3 = ok_json(run_cli("agent", "prereq-floor", "c3x", "--rung", "0"))
    assert cyc3["has_cycle"] is True and {f["concept_id"] for f in cyc3["floors"]} == {"c3y", "c3z"}

    # Retired filtering, missing concept, and invalid rung.
    _concept(owner, "ret-c", status="retired")
    _concept(owner, "ret-e-target")
    _requires(owner, "start", "ret-c")
    _requires(owner, "start", "ret-e-target", status="retired")
    assert "ret-c" not in {f["concept_id"] for f in ok_json(run_cli("agent", "prereq-floor", "start", "--rung", "1"))["floors"]}
    with_ret = {f["concept_id"] for f in ok_json(run_cli("agent", "prereq-floor", "start", "--rung", "1", "--include-retired"))["floors"]}
    assert {"ret-c", "ret-e-target"} <= with_ret
    assert err_json(run_cli("agent", "prereq-floor", "no-such", "--rung", "0"))["code"] == "LookupError"
    assert err_json(run_cli("agent", "prereq-floor", "start", "--rung", "5"))["code"] == "ValueError"


def test_prereq_floor_provisional_and_learner_state(owner):
    _concept(owner, "atom-a", status="source_grounded")
    _concept(owner, "math:trig", status="model_only", is_external=True)
    _concept(owner, "math:triangles", status="validated", is_external=True)
    _requires(owner, "atom-a", "math:trig", from_rung=1, to_rung=2, status="model_only")
    _requires(owner, "atom-a", "math:triangles", from_rung=1, to_rung=1, status="validated")

    r0 = {f["concept_id"]: f for f in ok_json(run_cli("agent", "prereq-floor", "atom-a", "--rung", "2"))["floors"]}
    assert r0["math:trig"]["is_provisional"] is True
    assert r0["math:trig"]["learner_state"] == "unverified"
    assert r0["math:triangles"]["is_provisional"] is False
    assert r0["math:triangles"]["learner_state"] == "unverified"

    # Floor flag at rung 1 marks min_rung=2 floor as needs_refresher.
    ok_json(run_cli("agent", "event-add", "floor_flag", "--concept", "math:trig", "--rung", "1"))
    r1 = {f["concept_id"]: f for f in ok_json(run_cli("agent", "prereq-floor", "atom-a", "--rung", "2"))["floors"]}
    assert r1["math:trig"]["learner_state"] == "needs_refresher"
    assert r1["math:trig"]["latest_event_type"] == "floor_flag"

    # A green self-report at rung 1 does NOT clear a min_rung=2 requirement,
    # whereas a green self-report at rung 2 DOES clear it.
    ok_json(run_cli("agent", "event-add", "self_report", "--concept", "math:trig", "--rung", "1", "--status-band", "green"))
    r2 = {f["concept_id"]: f for f in ok_json(run_cli("agent", "prereq-floor", "atom-a", "--rung", "2"))["floors"]}
    assert r2["math:trig"]["learner_state"] == "needs_refresher"

    ok_json(run_cli("agent", "event-add", "self_report", "--concept", "math:trig", "--rung", "2", "--status-band", "green"))
    r3 = {f["concept_id"]: f for f in ok_json(run_cli("agent", "prereq-floor", "atom-a", "--rung", "2"))["floors"]}
    assert r3["math:trig"]["learner_state"] == "demonstrated"
    assert r3["math:trig"]["latest_status_band"] == "green"


def test_import_synthetic_map_and_idempotency(owner, tmp_path):
    map_file = tmp_path / "map.yaml"
    map_file.write_text(
        """
concepts:
  - id: goal
    label: Synthetic goal
    zoom: 0
    rung: R0
    gist: Goal gist.
    status: source_grounded
    evidence: ["sources/goal.md"]
  - id: alpha
    label: Alpha
    zoom: 1
    parent: goal
    rung: R1
    gist_r0: Alpha gist.
    intuition: Alpha intuition.
    status: source_grounded
    zoom_in_later: [detail_one, detail-two]
    evidence:
      - kind: inferred
        note: Alpha is inferred.
  - id: beta
    label: Beta
    zoom: 1
    parent: goal
    rung: R1
    gist: Beta gist.
    status: model_only
  - id: gamma
    label: Gamma
    zoom: 1
    rung: R1
    status: model_only
edges:
  - from: alpha
    to: beta
    kind: requires
    status: source_grounded
    note: orig
    evidence:
      - kind: source
        ref: sources/alpha.md
      - "model/inferred: alpha needs beta"
  - from: gamma
    to: goal
    kind: part_of
    status: source_grounded
""",
        encoding="utf-8",
    )

    counts = lambda: {t: owner.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("concepts", "concept_rungs", "edges", "evidence")}

    dry = ok_json(run_import(str(map_file), "--domain", "synth", "--flip-requires", "alpha:beta", "--dry-run"))
    assert dry["dry_run"] is True and dry["flipped_requires"] == ["alpha->beta"]
    assert counts() == {"concepts": 0, "concept_rungs": 0, "edges": 0, "evidence": 0}

    first = ok_json(run_import(str(map_file), "--domain", "synth", "--flip-requires", "alpha:beta"))
    assert first["concepts"] == 6 and first["rungs"] == 4 and first["evidence_inserted"] == 4

    edge_row = owner.execute(
        "SELECT id, from_rung, to_rung, note FROM edges "
        "WHERE from_concept_id = 'synth:beta' AND to_concept_id = 'synth:alpha' AND kind = 'requires'"
    ).fetchone()
    assert edge_row is not None and edge_row[1:3] == (0, 1) and "[normalized: reversed requires direction on import]" in edge_row[3]
    edge_ev = owner.execute(
        "SELECT source_kind, source_ref, alignment, note FROM evidence WHERE target_type = 'edge' AND target_id = %s ORDER BY id",
        (str(edge_row[0]),),
    ).fetchall()
    assert edge_ev == [
        ("local_source", "sources/alpha.md", "exact", None),
        ("inferred", "synth/map.yaml#synth:beta->synth:alpha", "inferred", "alpha needs beta"),
    ]

    snap = counts()
    second = ok_json(run_import(str(map_file), "--domain", "synth", "--flip-requires", "alpha:beta"))
    assert second["evidence_inserted"] == 0 and second["evidence_skipped"] == first["evidence_inserted"]
    assert counts() == snap


def test_real_vault_maps_import_idempotently_and_prereq_floor(owner):
    if not META_MAP.exists() or not ML_MAP.exists():
        pytest.skip("untracked LearningVault maps not present")

    for map_path, domain in [(ML_MAP, "ml-systems"), (META_MAP, "meta-ethics")]:
        first = ok_json(run_import(str(map_path), "--domain", domain))
        second = ok_json(run_import(str(map_path), "--domain", domain))
        assert second["evidence_inserted"] == 0
        assert second["evidence_skipped"] == first["evidence_inserted"] + first["evidence_skipped"]
        assert owner.execute(
            "SELECT count(*) FROM evidence e JOIN edges ed ON e.target_id = ed.id::text "
            "WHERE e.target_type = 'edge' AND ed.from_concept_id LIKE %s",
            (f"{domain}:%",),
        ).fetchone()[0] > 0

    meta = ok_json(run_cli("agent", "prereq-floor", "meta-ethics:t4-arguments-evidence", "--rung", "1"))
    assert meta["has_cycle"] is False
    mf = {f["concept_id"]: f["min_depth"] for f in meta["floors"]}
    assert mf == {"meta-ethics:t2-realism-axis": 1, "meta-ethics:t3-cognitivism-axis": 1, "meta-ethics:t1-field-frame": 2}

    ml = ok_json(run_cli("agent", "prereq-floor", "ml-systems:capstone", "--rung", "2"))
    assert ml["has_cycle"] is False
    assert {f["concept_id"] for f in ml["floors"]} == {
        "ml-systems:build_and_measure", "ml-systems:fewer_bits_per_weight", "ml-systems:two_ceilings",
    }

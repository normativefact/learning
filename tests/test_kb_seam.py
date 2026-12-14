"""The kb -> harness seam: views, lookup order, layering, and tier field roundtrip."""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

from kb import view as kb_view
from kb.load import load_map
from learnharness.model.activities import ActivityKind, AnswerKey, CheckSpec, Item
from learnharness.model.learner import TopicRecord
from learnharness.store import kb as store_kb
from learnharness.store.courses import load_course

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "src" / "kb" / "samples" / "conditional-probability.yaml"
V0_SAMPLE = ROOT / "src" / "kb" / "samples" / "conditional-probability-v0.yaml"


def test_writer_view_differs_by_tier_and_hides_other_tier_answers():
    m = load_map(LEGACY)
    v0 = kb_view.writer_view(m, "conditional-probability", 0)
    v1 = kb_view.writer_view(m, "conditional-probability", 1)
    v2 = kb_view.writer_view(m, "conditional-probability", 2)
    assert v0 != v1 and v1 != v2 and v0 != v2
    assert [p["id"] for p in v0["tier"]["preserves"]] == ["cond"]
    assert [p["id"] for p in v1["tier"]["preserves"]] == ["cond", "of_b", "joint"]
    assert [p["id"] for p in v2["tier"]["preserves"]] == ["cond", "of_b", "joint", "rev"]
    # omits are questions only, with no answers
    omits0 = v0["tier"]["omits"]
    assert [p["id"] for p in omits0] == ["of_b", "joint", "rev"]
    assert all("values" not in p and p["question"] for p in omits0)
    assert "3/4" not in json.dumps(v0)  # P(B) values are not exposed at tier 0
    # bridge has witness descriptions and the two differing values only
    bridge = v0["tier"]["bridge"]
    assert bridge["property_id"] == "joint"
    assert [w["id"] for w in bridge["witness"]] == ["c1", "c3"]
    assert bridge["witness_values"] == ["1/4", "1/8"]
    assert [w["description"] for w in bridge["witness"]] == [
        "P(B)=1/2, P(A∩B)=1/4, P(A)=1/2", "P(B)=1/4, P(A∩B)=1/8, P(A)=1/2"]
    assert v2["tier"]["bridge"] is None
    # legacy free-text probe handled as seed with no id/properties
    seed = v0["tier"]["probes"][0]
    assert seed["id"] is None and "In words" in seed["prompt"] and seed["properties"] == []


def test_v0_writer_view_has_no_verifier_or_other_tier_leaks_and_check_view_has_verifier():
    m = load_map(V0_SAMPLE)
    w0 = kb_view.writer_view(m, "conditional-probability", 0)
    blob = json.dumps(w0, ensure_ascii=False)
    for forbidden in ("verifier", "criteria", "Restricts the sample space", "Renormalises",
                      "answer_symbol", "tolerance", "options", '"expr"'):
        assert forbidden not in blob
    tier0 = w0["tier"]
    assert [p["id"] for p in tier0["preserves"]] == ["cond"]
    assert [p["id"] for p in tier0["omits"]] == ["joint"]
    assert "values" not in tier0["omits"][0]  # omitted property answer table stays hidden
    assert tier0["bridge"]["property_id"] == "joint"
    assert tier0["bridge"]["witness_values"] == ["1/4", "1/8"]
    probes = {p["id"]: p for p in tier0["probes"]}
    assert set(probes) == {"t0-meaning", "t0-value"}
    assert probes["t0-value"]["properties"] == ["cond"]
    assert all("verifier" not in p for p in probes.values())
    # full verifier is available only through check_view
    rubric = kb_view.check_view(m, "conditional-probability", "t0-meaning")
    assert rubric.verifier.kind == "rubric"
    assert "Restricts the sample space to B" in rubric.verifier.criteria
    sympy_probe = kb_view.check_view(m, "conditional-probability", "t0-value")
    assert sympy_probe.verifier.kind == "sympy" and sympy_probe.verifier.expr == "1/2"
    # concept/course views work with and without a tier
    bare = kb_view.concept_view(m, "conditional-probability")
    assert bare.tier is None and bare.notation[0].type == "event pair -> [0,1]"
    assert [c.id for c in kb_view.course_view(m)] == ["conditional-probability"]
    assert bare.question_types[0].id == "conditional-from-table"


def test_load_course_prefers_vault_knowledge_then_courses(tmp_path):
    vault = tmp_path / "vault"
    (vault / "knowledge").mkdir(parents=True)
    (vault / "courses").mkdir()
    shutil.copy(LEGACY, vault / "knowledge" / "conditional-probability-slice.yaml")
    (vault / "courses" / "conditional-probability-slice.yaml").write_text(
        "id: conditional-probability-slice\ntitle: From courses\ntopics:\n"
        "  - {id: a, title: A, kind: fact}\n", encoding="utf-8")
    course = load_course("conditional-probability-slice", vault)
    assert course.title == "Conditional probability and independence (compiled slice)"
    assert list(course.topics) == ["conditional-probability", "independence"]
    m = store_kb.find_kb_map("conditional-probability-slice", vault)
    assert m is not None and m.id == "conditional-probability-slice"
    assert store_kb.writer_view_for(m, "conditional-probability", 0)["tier"]["level"] == 0
    assert store_kb.writer_view_for(m, "missing", 0) is None
    assert store_kb.check_view_for(m, "conditional-probability", "missing") is None
    assert store_kb.probe_properties_for(m, "conditional-probability", "missing") == ()
    # without knowledge/, plain course YAML is not a kb map and still loads
    (vault / "knowledge" / "conditional-probability-slice.yaml").unlink()
    assert store_kb.find_kb_map("conditional-probability-slice", vault) is None
    fallback = load_course("conditional-probability-slice", vault)
    assert fallback.title == "From courses" and list(fallback.topics) == ["a"]


def test_only_store_kb_imports_kb():
    pkg = ROOT / "src" / "learnharness"
    allowed = (pkg / "store" / "kb.py").resolve()
    offenders = []
    for path in pkg.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            if any(n == "kb" or n.startswith("kb.") for n in names) and path.resolve() != allowed:
                offenders.append(str(path.relative_to(ROOT)))
    assert offenders == []


def test_topic_record_tier_roundtrip_and_old_dict_default():
    old = {"topic_id": "t", "stage": "explore", "mode": "beginner", "mastery": 0.5,
           "fade_level": 1, "attempts": 2, "graded_attempts": 1, "last_seen": None}
    record = TopicRecord.from_dict(old)
    assert record.tier == 0
    record.tier = 2
    assert TopicRecord.from_dict(record.to_dict()) == record


def test_item_and_key_probe_id_roundtrip_and_old_default():
    item = Item(id="a", kind=ActivityKind.PRACTICE, topic_id="t", fade_level=0, content_md="q",
                note_path="n.md", created_at="x", probe_id="t0-value")
    assert Item.from_dict(item.to_dict()) == item
    key = AnswerKey("a", "ref", "rubric", CheckSpec(), probe_id="t0-value")
    assert AnswerKey.from_dict(key.to_dict()) == key
    old_item = Item.from_dict({"id": "a", "kind": "practice", "topic_id": "t", "fade_level": 0,
                               "content_md": "q", "note_path": "n.md", "created_at": "x", "hints": []})
    old_key = AnswerKey.from_dict({"item_id": "a", "reference_solution": "r", "rubric": ""})
    assert old_item.probe_id is None and old_key.probe_id is None

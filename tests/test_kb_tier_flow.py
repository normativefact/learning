"""Tier-aware writer prompt, probe_id linkage, and the pilot tier-advance rule."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import yaml
from conftest import FakeClock, set_generation, write_answer

from learnharness.engine.factory import build_service
from learnharness.grading.mock import CANNED_ITEM, MockRunner
from learnharness.model.learner import TopicRecord
from learnharness.pedagogy.tiers import advance_tier
from learnharness.vaultinit.init import init_vault

ROOT = Path(__file__).resolve().parents[1]
V0_SAMPLE = ROOT / "src" / "kb" / "samples" / "conditional-probability-v0.yaml"


class Scripted:
    """Replay one writer reply and record prompts."""

    def __init__(self, reply: str, name: str = "scripted"):
        self.name, self.reply, self.prompts = name, reply, []

    def run(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


def _raw_bridge() -> dict:
    raw = yaml.safe_load(V0_SAMPLE.read_text(encoding="utf-8"))
    tier0 = raw["concepts"][0]["tiers"][0]
    tier0["probes"].append({
        "id": "t0-bridge",
        "prompt": "For case c1, what is P(A ∩ B)?",
        "case": "c1",
        "properties": ["joint"],
        "verifier": {"kind": "exact", "value": "1/4"},
    })
    return raw


def _vault(tmp_path, monkeypatch, raw: dict | None = None, course_id: str = "conditional-probability-v0") -> Path:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    vault = tmp_path / "vault"
    init_vault(vault, course_id, ["mock"])
    set_generation(vault, "oneshot")
    (vault / "knowledge").mkdir(exist_ok=True)
    path = vault / "knowledge" / f"{course_id}.yaml"
    if raw is None:
        shutil.copy(V0_SAMPLE, path)
    else:
        path.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return vault


def test_writer_prompt_contains_tier_view_and_differs_across_tiers(tmp_path, monkeypatch):
    vault = _vault(tmp_path, monkeypatch)
    svc = build_service(vault, runners=[MockRunner()], writer=MockRunner(), checker=MockRunner())
    svc.clock = FakeClock()
    svc.next()
    p0 = svc.writer.calls[-1]
    assert "Tier context" in p0 and '"level": 0' in p0
    assert "Chance inside B" in p0 and "t0-value" in p0 and "probe_id" in p0
    assert "Renormalises by P(B)" not in p0  # rubric criteria never reach the writer
    svc.skip("advance the tier for the test")
    learner = svc.repo.load_learner(svc.course.id)
    learner.record("conditional-probability").tier = 1
    svc.repo.save_learner(learner)
    svc.next()
    p1 = svc.writer.calls[-1]
    assert "Tier context" in p1 and '"level": 1' in p1
    assert "Joint and pair" in p1 and "Joint and pair" not in p0
    assert p1 != p0


def test_plain_course_writer_prompt_has_no_tier_block(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    vault = tmp_path / "vault"
    init_vault(vault, "intro-probability", ["mock"])
    set_generation(vault, "oneshot")
    svc = build_service(vault, runners=[MockRunner()], writer=MockRunner(), checker=MockRunner())
    svc.clock = FakeClock()
    svc.next()
    assert "Tier context" not in svc.writer.calls[-1]


def test_bridge_targeted_passing_grade_advances_tier(tmp_path, monkeypatch):
    vault = _vault(tmp_path, monkeypatch, raw=_raw_bridge())
    writer = Scripted(json.dumps({**CANNED_ITEM, "probe_id": "t0-bridge"}))
    svc = build_service(vault, runners=[MockRunner()], writer=writer, checker=MockRunner())
    svc.clock = FakeClock()
    svc.next()
    assert "t0-bridge" in writer.prompts[0]
    s = svc.load_session()
    item, key = svc.repo.load_item(s.item_id), svc.repo.load_key(s.item_id)
    assert item.probe_id == "t0-bridge" and key.probe_id == "t0-bridge"
    write_answer(svc, "Final answer: 1/6")
    res = svc.submit()
    assert res["score"] == 1.0 and res["topic_tier"] == 1
    assert svc.repo.load_learner(svc.course.id).record("conditional-probability").tier == 1


def test_non_bridge_probe_does_not_advance_and_unknown_probe_is_cleared(tmp_path, monkeypatch):
    vault = _vault(tmp_path, monkeypatch, raw=_raw_bridge())
    writer = Scripted(json.dumps({**CANNED_ITEM, "probe_id": "t0-value"}))
    svc = build_service(vault, runners=[MockRunner()], writer=writer, checker=MockRunner())
    svc.clock = FakeClock()
    svc.next()
    assert svc.repo.load_item(svc.load_session().item_id).probe_id == "t0-value"
    write_answer(svc, "Final answer: 1/6")
    res = svc.submit()
    assert res["score"] == 1.0 and res["topic_tier"] == 0

    vault2 = tmp_path / "v2"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data2"))
    init_vault(vault2, "conditional-probability-v0", ["mock"])
    set_generation(vault2, "oneshot")
    (vault2 / "knowledge").mkdir()
    shutil.copy(V0_SAMPLE, vault2 / "knowledge" / "conditional-probability-v0.yaml")
    bad = Scripted(json.dumps({**CANNED_ITEM, "probe_id": "not-a-probe"}))
    svc2 = build_service(vault2, runners=[MockRunner()], writer=bad, checker=MockRunner())
    svc2.clock = FakeClock()
    svc2.next()
    item = svc2.repo.load_item(svc2.load_session().item_id)
    assert item.probe_id is None
    assert any("not one of this tier's probes" in x for x in svc2.repo.load_key(item.id).generation_log)


def test_advance_rule_only_on_bridge_targeting_pass_and_capped():
    record = TopicRecord("c")
    assert advance_tier(record, bridge_property="joint", probe_properties=("joint",),
                        score=0.6, max_tier=2) is True
    assert record.tier == 1
    assert advance_tier(record, bridge_property="joint", probe_properties=("cond",),
                        score=1.0, max_tier=2) is False
    assert record.tier == 1
    assert advance_tier(record, bridge_property="joint", probe_properties=("joint",),
                        score=0.59, max_tier=2) is False
    assert record.tier == 1
    assert advance_tier(record, bridge_property=None, probe_properties=("joint",),
                        score=1.0, max_tier=2) is False
    record.tier = 2
    assert advance_tier(record, bridge_property="joint", probe_properties=("joint",),
                        score=1.0, max_tier=2) is False
    assert record.tier == 2

"""The kb package: sample map validity, projection seam, and validator teeth."""

from __future__ import annotations

import ast
from pathlib import Path

import yaml

from kb import cli
from kb.load import load_map, parse_map
from kb.project import to_course_yaml
from kb.semantics import descending
from kb.validate import validate_map
from learnharness.store.courses import parse_course

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "src" / "kb" / "samples" / "conditional-probability.yaml"


def _raw() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def _concept(raw: dict, cid: str) -> dict:
    return next(c for c in raw["concepts"] if c["id"] == cid)


def _problems(raw: dict) -> list[str]:
    return validate_map(parse_map(raw))


def test_sample_map_is_valid():
    m = load_map(SAMPLE)
    assert validate_map(m) == []
    assert list(m.concepts) == ["conditional-probability", "independence"]


def test_descending_is_computed_from_blocks():
    m = load_map(SAMPLE)
    cp = m.concepts["conditional-probability"]
    assert [sorted(descending(cp, t)) for t in cp.tiers] == [
        ["cond"],
        ["cond", "joint", "of_b"],
        ["cond", "joint", "of_b", "rev"],
    ]
    ind = m.concepts["independence"]
    assert [sorted(descending(ind, t)) for t in ind.tiers] == [
        ["disjoint"],
        ["disjoint", "independent"],
    ]


def test_projection_roundtrips_through_harness_course_parser():
    m = load_map(SAMPLE)
    course = parse_course(to_course_yaml(m))
    assert course.id == m.id
    assert list(course.topics) == ["conditional-probability", "independence"]
    ind = course.topics["independence"]
    assert ind.prereqs == ("conditional-probability",)
    assert ind.kind.value == "concept"
    assert course.topics["conditional-probability"].sources == ("Blitzstein & Hwang, Introduction to Probability",)


def test_kb_does_not_import_the_harness():
    for path in (ROOT / "src" / "kb").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not any(n.startswith("learnharness") for n in names), f"{path.name} imports {names}"


def test_preserves_lie_is_caught():
    raw = _raw()
    t0 = _concept(raw, "conditional-probability")["tiers"][0]
    t0["preserves"].append("joint")
    t0["omits"].remove("joint")
    assert any("preserves 'joint' but it varies on block" in p for p in _problems(raw))


def test_false_omission_is_caught():
    raw = _raw()
    t1 = _concept(raw, "conditional-probability")["tiers"][1]
    t1["preserves"].remove("cond")
    t1["omits"].append("cond")
    assert any("omits 'cond' but it is constant" in p for p in _problems(raw))


def test_bridge_witness_must_be_identified_and_separate_the_property():
    raw = _raw()
    t0 = _concept(raw, "conditional-probability")["tiers"][0]
    t0["bridge"]["witness"] = ["c1", "c4"]  # different blocks
    assert any("is not identified at this tier" in p for p in _problems(raw))

    raw = _raw()
    t0 = _concept(raw, "conditional-probability")["tiers"][0]
    t0["bridge"]["witness"] = ["c1", "c2"]  # same block, same joint value
    assert any("does not separate 'joint'" in p for p in _problems(raw))


def test_bridge_required_except_on_finest_tier():
    raw = _raw()
    _concept(raw, "independence")["tiers"][0].pop("bridge")
    assert any("missing bridge" in p for p in _problems(raw))

    raw = _raw()
    tiers = _concept(raw, "independence")["tiers"]
    tiers[-1]["bridge"] = {"property": "disjoint", "witness": ["i1", "i2"]}
    assert any("finest tier must not have a bridge" in p for p in _problems(raw))


def test_partition_errors():
    raw = _raw()
    t0 = _concept(raw, "independence")["tiers"][0]
    t0["blocks"][1].append("i1")
    assert any("appears in blocks 0 and 1" in p for p in _problems(raw))

    raw = _raw()
    t0 = _concept(raw, "independence")["tiers"][0]
    t0["blocks"][1].remove("i4")
    assert any("cases not in any block" in p for p in _problems(raw))


def test_refinement_must_split_blocks():
    raw = _raw()
    _concept(raw, "independence")["tiers"][1]["blocks"] = [["i1", "i2"], ["i3"], ["i4"]]
    assert any("does not refine tier 0" in p for p in _problems(raw))


def test_finest_tier_must_omit_nothing():
    raw = _raw()
    _concept(raw, "conditional-probability")["tiers"].pop()
    assert any("finest tier 1 still omits" in p for p in _problems(raw))


def test_notation_and_graph_errors():
    raw = _raw()
    _concept(raw, "independence")["notation"][0]["meaning"] = "something else"
    assert any("notation 'P(A | B)'" in p for p in _problems(raw))

    raw = _raw()
    _concept(raw, "independence")["prereqs"] = ["independence"]
    assert any("prereqs cycle" in p for p in _problems(raw))

    raw = _raw()
    _concept(raw, "independence")["prereqs"] = ["nope"]
    assert any("unknown prereqs target 'nope'" in p for p in _problems(raw))


def test_cli_validate_and_project(tmp_path, capsys):
    assert cli.main(["validate", str(SAMPLE)]) == 0
    assert "ok: conditional-probability-slice" in capsys.readouterr().out

    out = tmp_path / "course.yaml"
    assert cli.main(["project", str(SAMPLE), "-o", str(out)]) == 0
    course = parse_course(out.read_text(encoding="utf-8"))
    assert len(course.topics) == 2

    bad = tmp_path / "bad.yaml"
    raw = _raw()
    _concept(raw, "independence")["tiers"][0]["preserves"] = ["independent", "disjoint"]
    _concept(raw, "independence")["tiers"][0]["omits"] = []
    bad.write_text(yaml.safe_dump(raw), encoding="utf-8")
    assert cli.main(["validate", str(bad)]) == 1
    assert "problem(s)" in capsys.readouterr().err
    assert cli.main(["project", str(bad)]) == 1

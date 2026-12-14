"""Schema v0 subset: versioning, sources, notation types, probes/verifiers, provenance/gamma."""

from __future__ import annotations

from pathlib import Path

import yaml

from kb import cli
from kb.load import load_map, parse_map
from kb.model import Probe
from kb.project import to_course_yaml
from kb.provenance import gamma
from kb.report import warnings_for_map
from kb.validate import validate_map
from learnharness.store.courses import parse_course

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "src" / "kb" / "samples" / "conditional-probability.yaml"
V0_SAMPLE = ROOT / "src" / "kb" / "samples" / "conditional-probability-v0.yaml"


def _raw_v0() -> dict:
    return yaml.safe_load(V0_SAMPLE.read_text(encoding="utf-8"))


def _raw_legacy() -> dict:
    return yaml.safe_load(SAMPLE.read_text(encoding="utf-8"))


def _concept(raw: dict, cid: str = "conditional-probability") -> dict:
    return next(c for c in raw["concepts"] if c["id"] == cid)


def _problems(raw: dict) -> list[str]:
    return validate_map(parse_map(raw))


def _warnings(raw: dict) -> list[str]:
    return warnings_for_map(parse_map(raw))


def _has(problems: list[str], *needles: str) -> bool:
    return any(all(n in p for n in needles) for p in problems)


def test_v0_sample_is_strict_clean():
    m = load_map(V0_SAMPLE)
    assert validate_map(m) == []
    assert warnings_for_map(m) == []
    assert m.schema_version == 0
    assert m.sources[0].edition == "2nd"
    concept = m.concepts["conditional-probability"]
    assert concept.question_types[0].id == "conditional-from-table"
    assert concept.notation[0].type == "event pair -> [0,1]"
    assert [p.id for p in concept.tiers[0].probes] == ["t0-meaning", "t0-value"]
    assert cli.main(["validate", str(V0_SAMPLE), "--strict"]) == 0


def test_bare_string_probes_load_as_probe_objects():
    m = load_map(SAMPLE)
    probe = m.concepts["conditional-probability"].tiers[0].probes[0]
    assert probe == Probe(prompt="In words, what does P(A | B) measure?", verifier=None)
    structured = load_map(V0_SAMPLE).concepts["conditional-probability"].tiers[0].probes[0]
    assert structured.verifier.kind == "rubric"


def test_schema_version_missing_warns_and_bad_versions_fail():
    legacy = load_map(SAMPLE)
    assert legacy.schema_version == 0
    assert _has(warnings_for_map(legacy), "missing schema_version")

    raw = _raw_v0()
    raw["schema_version"] = 1
    assert _has(_problems(raw), "schema_version 1", "newer than supported", "upgrade kb")

    for version in ("0", True, -1):
        raw = _raw_v0()
        raw["schema_version"] = version
        assert _has(_problems(raw), "schema_version")


def test_kind_enum_is_checked():
    raw = _raw_v0()
    _concept(raw)["kind"] = "theorem"
    assert _has(_problems(raw), "unknown kind 'theorem'")
    for kind in ("fact", "procedure"):
        raw = _raw_v0()
        _concept(raw)["kind"] = kind
        assert _problems(raw) == []


def test_kebab_case_ids_are_checked():
    raw = _raw_v0()
    raw["id"] = "Bad Map"
    assert _has(_problems(raw), "not lowercase kebab-case")

    raw = _raw_v0()
    _concept(raw)["id"] = "Bad_Concept"
    assert _has(_problems(raw), "not lowercase kebab-case")

    raw = _raw_v0()
    raw["sources"][0]["id"] = "Bad_Source"
    assert _has(_problems(raw), "not lowercase kebab-case")

    raw = _raw_v0()
    _concept(raw)["question_types"][0]["id"] = "Bad_QT"
    assert _has(_problems(raw), "not lowercase kebab-case")

    raw = _raw_v0()
    _concept(raw)["tiers"][0]["probes"][0]["id"] = "Bad_Probe"
    assert _has(_problems(raw), "not lowercase kebab-case")

    raw = _raw_v0()
    _concept(raw)["properties"][0]["id"] = "Bad Prop"
    assert _has(_problems(raw), "not lowercase kebab-case")


def test_sources_registry_and_legacy_inline_sources():
    raw = _raw_v0()
    raw["sources"].append({"id": "bh", "citation": "Duplicate"})
    assert _has(_problems(raw), "duplicate source id 'bh'")

    raw = _raw_v0()
    raw["sources"][0]["citation"] = ""
    assert _has(_problems(raw), "missing citation")

    raw = _raw_v0()
    raw["sources"][0]["bogus"] = "x"
    assert _has(_problems(raw), "unknown field", "bogus")

    raw = _raw_v0()
    raw["sources"][0]["url"] = 42
    assert _has(_problems(raw), "url must be a string")

    raw = _raw_v0()
    concept = _concept(raw)
    concept["sources"] = ["Blitzstein & Hwang, Introduction to Probability"]
    for claim in concept["provenance"]:
        claim["source"] = "Blitzstein & Hwang, Introduction to Probability"
    assert _problems(raw) == []


def test_question_types_validated_and_projected():
    raw = _raw_v0()
    _concept(raw)["question_types"].append(
        {"id": "conditional-from-table", "description": "Dup"}
    )
    assert _has(_problems(raw), "duplicate question_type id")

    raw = _raw_v0()
    _concept(raw)["question_types"][0]["description"] = 7
    assert _has(_problems(raw), "description must be a string")

    m = load_map(V0_SAMPLE)
    course = parse_course(to_course_yaml(m))
    topic = course.topics["conditional-probability"]
    assert topic.question_types[0].id == "conditional-from-table"
    assert topic.sources == ("Blitzstein & Hwang, Introduction to Probability",)


def test_notation_type_must_agree_across_concepts():
    raw = _raw_legacy()
    for cid in ("conditional-probability", "independence"):
        for n in _concept(raw, cid)["notation"]:
            if n["symbol"] == "P(A | B)":
                n["type"] = "event pair -> [0,1]"
    assert _problems(raw) == []

    raw = _raw_legacy()
    for n in _concept(raw, "independence")["notation"]:
        if n["symbol"] == "P(A | B)":
            n["type"] = "different type"
    assert _has(_problems(raw), "notation 'P(A | B)'", "different type")

    raw = _raw_v0()
    _concept(raw)["notation"][0]["type"] = 5
    assert _has(_problems(raw), "type must be a non-empty string")


def test_warnings_and_strict_mode(tmp_path, capsys):
    raw = _raw_v0()
    del raw["schema_version"]
    assert _has(_warnings(raw), "missing schema_version")

    raw = _raw_v0()
    concept = _concept(raw)
    concept["notation"] = []
    concept["provenance"][2]["claim"] = "summary"
    assert _problems(raw) == []
    assert _has(_warnings(raw), "no notation")

    raw = _raw_v0()
    _concept(raw)["tiers"][0]["probes"] = []
    assert _problems(raw) == []
    assert _has(_warnings(raw), "no probes")

    raw = _raw_v0()
    for claim in _concept(raw)["provenance"]:
        claim["alignment"] = "inferred"
        claim.pop("quote", None)
    assert _has(_warnings(raw), "gamma", "below threshold")
    assert validate_map(parse_map(raw), strict=True)

    path = tmp_path / "legacy.yaml"
    raw = _raw_v0()
    del raw["schema_version"]
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    capsys.readouterr()
    assert cli.main(["validate", str(path)]) == 0
    err = capsys.readouterr().err
    assert "warning:" in err and "schema_version" in err
    assert cli.main(["validate", str(path), "--strict"]) == 1
    assert "warning" in capsys.readouterr().err


def test_exact_and_sympy_verifier_shapes():
    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][0]
    probe["verifier"] = {"kind": "exact"}
    assert _has(_problems(raw), "exact verifier requires a value")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][0]
    probe["verifier"] = {"kind": "exact", "value": "1/4", "script": "return True"}
    assert _has(_problems(raw), "unknown verifier field", "script")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][0]["probes"][1]
    probe["verifier"] = {"kind": "sympy", "expr": "1/(", "answer_symbol": "ans"}
    assert _has(_problems(raw), "sympy expr", "does not parse")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][0]
    probe["verifier"] = {"kind": "script", "script": "return True"}
    assert _has(_problems(raw), "unsupported verifier kind 'script'")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][0]["probes"][1]
    probe["verifier"] = {"kind": "sympy", "expr": "1/2"}
    assert _has(_problems(raw), "answer_symbol")


def test_numeric_choice_and_rubric_verifier_shapes():
    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][1]
    probe["verifier"] = {"kind": "numeric", "value": "1/4"}
    assert _has(_problems(raw), "numeric verifier requires a tolerance")

    for tol in (0, -0.1, "0.01", True):
        raw = _raw_v0()
        probe = _concept(raw)["tiers"][1]["probes"][1]
        probe["verifier"] = {"kind": "numeric", "value": "1/4", "tolerance": tol}
        assert _has(_problems(raw), "tolerance")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][2]
    probe["verifier"] = {"kind": "choice", "options": ["c1", "c2"], "answer": "c3"}
    assert _has(_problems(raw), "choice answer", "not in options")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][2]
    probe["verifier"] = {"kind": "choice", "options": [], "answer": "c1"}
    assert _has(_problems(raw), "non-empty options")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][0]["probes"][0]
    probe["verifier"] = {"kind": "rubric", "criteria": []}
    assert _has(_problems(raw), "non-empty criteria")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][0]["probes"][0]
    probe["verifier"] = {"kind": "rubric", "criteria": ["ok", "  "]}
    assert _has(_problems(raw), "criteria must be non-empty strings")


def test_probe_references_ids_and_verifier_required():
    raw = _raw_v0()
    _concept(raw)["tiers"][0]["probes"][0]["case"] = "nope"
    assert _has(_problems(raw), "unknown case 'nope'")

    raw = _raw_v0()
    _concept(raw)["tiers"][0]["probes"][0]["properties"] = ["nope"]
    assert _has(_problems(raw), "unknown property 'nope'")

    raw = _raw_v0()
    probes = _concept(raw)["tiers"][0]["probes"]
    probes[1]["id"] = probes[0]["id"]
    assert _has(_problems(raw), "duplicate probe id")

    raw = _raw_v0()
    del _concept(raw)["tiers"][0]["probes"][0]["id"]
    assert _has(_problems(raw), "missing id")

    raw = _raw_v0()
    del _concept(raw)["tiers"][0]["probes"][0]["verifier"]
    assert _has(_problems(raw), "missing verifier")

    raw = _raw_v0()
    _concept(raw)["tiers"][0]["probes"][0]["extra"] = 1
    assert _has(_problems(raw), "unknown field", "extra")


def test_case_pinned_exact_and_numeric_verifier_agreement():
    raw = _raw_v0()
    _concept(raw)["tiers"][1]["probes"][0]["verifier"]["value"] = "1/2"
    assert _has(_problems(raw), "does not agree", "case 'c1'")

    raw = _raw_v0()
    _concept(raw)["tiers"][1]["probes"][1]["verifier"]["value"] = "3/4"
    assert _has(_problems(raw), "does not agree", "case 'c2'")

    raw = _raw_v0()
    probe = _concept(raw)["tiers"][1]["probes"][1]
    probe["verifier"]["value"] = 0.5  # numerically equal to 1/2 on c1 below
    probe["case"] = "c1"
    probe["properties"] = ["cond"]
    assert _problems(raw) == []


def test_provenance_paths_sources_alignments_intervals_and_quotes():
    raw = _raw_v0()
    _concept(raw)["provenance"][0]["claim"] = "summary.nope"
    assert _has(_problems(raw), "claim path", "does not resolve")

    raw = _raw_v0()
    _concept(raw)["provenance"][0]["source"] = "missing-source"
    assert _has(_problems(raw), "source 'missing-source'", "not in map sources")

    raw = _raw_v0()
    _concept(raw)["provenance"][0]["alignment"] = "vibes"
    assert _has(_problems(raw), "invalid alignment 'vibes'")

    raw = _raw_v0()
    _concept(raw)["provenance"][0]["quote"] = "   "
    assert _has(_problems(raw), "exact alignment requires a non-empty quote")

    raw = _raw_v0()
    _concept(raw)["provenance"][1]["quote"] = ""
    assert _has(_problems(raw), "fuzzy alignment requires a non-empty quote")

    for interval in ([-1, 5], [5, 5], [9, 3], [1], ["0", 2], [-2, -1]):
        raw = _raw_v0()
        _concept(raw)["provenance"][0]["char_interval"] = interval
        assert _has(_problems(raw), "char_interval"), interval

    raw = _raw_v0()
    del _concept(raw)["provenance"][0]["alignment"]
    assert _problems(raw) == []
    assert gamma(parse_map(raw).concepts["conditional-probability"]) == 1 / 3


def test_gamma_counts_exact_fuzzy_as_grounded_and_zero_claims():
    raw = _raw_v0()
    _concept(raw)["provenance"] = [
        {"claim": "summary", "source": "bh", "quote": "q", "alignment": "exact"},
        {"claim": "summary", "source": "bh", "quote": "q", "alignment": "fuzzy"},
        {"claim": "summary", "source": "bh", "alignment": "inferred"},
        {"claim": "summary", "source": "bh", "alignment": "ungrounded"},
    ]
    m = parse_map(raw)
    assert _problems(raw) == []
    assert gamma(m.concepts["conditional-probability"]) == 0.5

    raw = _raw_v0()
    _concept(raw)["provenance"] = []
    c = parse_map(raw).concepts["conditional-probability"]
    assert gamma(c) == 0.0
    assert _has(_warnings(raw), "gamma 0.00")


def test_cli_report_and_report_subcommand(capsys):
    assert cli.main(["validate", str(V0_SAMPLE), "--report"]) == 0
    out = capsys.readouterr().out
    assert "gamma=0.667" in out
    assert "conditional-probability" in out
    assert "warnings: none" in out

    assert cli.main(["report", str(SAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "gamma=0.000" in out
    assert "missing schema_version" in out

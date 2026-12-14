"""Tolerant parsers for schema v0 structures: sources, question types, probes, claims.

Shape problems are recorded on the parsed objects (`issues` / `unknown`) rather
than raised here, so validate_map can report all of them together.
cf. load.py (map assembly), schema.py, probes.py, provenance.py.
"""

from __future__ import annotations

from kb.model import Claim, Probe, QuestionType, Source, Verifier

SOURCE_FIELDS = ("id", "citation", "url", "edition", "isbn", "checksum")
PROBE_FIELDS = ("id", "prompt", "case", "properties", "verifier")
VERIFIER_FIELDS = {
    "exact": ("kind", "value"),
    "sympy": ("kind", "expr", "answer_symbol"),
    "numeric": ("kind", "value", "tolerance"),
    "choice": ("kind", "options", "answer"),
    "rubric": ("kind", "criteria"),
}


def _text(value: object) -> str:
    return "" if value is None else str(value)


def _str_tuple(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        return (str(value),)
    return tuple(str(v) for v in value)


def parse_source(raw: object) -> Source:
    if not isinstance(raw, dict):
        return Source(id="", citation="", issues=("source must be a mapping",))
    unknown = tuple(str(k) for k in raw if k not in SOURCE_FIELDS)
    return Source(
        id=_text(raw.get("id")),
        citation=_text(raw.get("citation")),
        url=raw.get("url"),
        edition=raw.get("edition"),
        isbn=raw.get("isbn"),
        checksum=raw.get("checksum"),
        unknown=unknown,
    )


def parse_question_type(raw: object) -> QuestionType:
    if not isinstance(raw, dict):
        return QuestionType(id="", description="")
    return QuestionType(
        id=_text(raw.get("id")),
        description=raw.get("description", ""),
    )


def parse_claim(raw: object) -> Claim:
    if not isinstance(raw, dict):
        return Claim(claim="", source="", issues=("claim must be a mapping",))
    ci = raw.get("char_interval")
    if isinstance(ci, list):
        ci = tuple(ci)
    alignment = raw["alignment"] if "alignment" in raw else "ungrounded"
    return Claim(
        claim=_text(raw.get("claim")),
        source=_text(raw.get("source")),
        quote=raw.get("quote"),
        char_interval=ci,
        alignment=alignment,
    )


def parse_probe(raw: object) -> Probe:
    if isinstance(raw, str):
        return Probe(prompt=raw)
    if not isinstance(raw, dict):
        return Probe(prompt="", issues=("probe must be a string or mapping",))
    unknown = tuple(str(k) for k in raw if k not in PROBE_FIELDS)
    issues: list[str] = []
    props_raw = raw.get("properties", [])
    if props_raw is not None and not isinstance(props_raw, (list, tuple)):
        issues.append("probe properties must be a list")
    probe_id = raw.get("id")
    case = raw.get("case")
    verifier = None
    if "verifier" in raw and raw.get("verifier") is not None:
        verifier = parse_verifier(raw["verifier"])
    return Probe(
        prompt=_text(raw.get("prompt")),
        id=None if probe_id is None else str(probe_id),
        case=None if case is None else str(case),
        properties=_str_tuple(props_raw),
        verifier=verifier,
        unknown=unknown,
        issues=tuple(issues),
    )


def parse_verifier(raw: object) -> Verifier:
    if not isinstance(raw, dict):
        return Verifier(kind="", issues=("verifier must be a mapping",))
    kind = _text(raw.get("kind"))
    allowed = set(VERIFIER_FIELDS.get(kind, ("kind",)))
    unknown = tuple(str(k) for k in raw if k not in allowed)
    options = raw.get("options", ())
    if isinstance(options, list):
        options = tuple(options)
    criteria = raw.get("criteria", ())
    if isinstance(criteria, list):
        criteria = tuple(criteria)
    return Verifier(
        kind=kind,
        value=raw.get("value"),
        expr=raw.get("expr"),
        answer_symbol=raw.get("answer_symbol"),
        tolerance=raw.get("tolerance"),
        options=options,
        answer=raw.get("answer"),
        criteria=criteria,
        unknown=unknown,
    )
